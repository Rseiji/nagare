"""The check before each action, with a fake service and temporary settings."""

import ast
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from adapters import claude_code, manifests
from adapters.claude_hooks import Choice, HooksError, render
from workflows.engine import config, flow, gate, github, linear, state
from workflows.engine.flow import Done, FlowError, Step, Workflow
from workflows.engine.gate import AccessError, Gate, NeedsApproval

ROOT = Path(__file__).parent.parent
ALLOW = {"read": "allow", "write": "allow", "delete": "deny"}


class Service:
    def __init__(self):
        self.done = []

    def call(self, action, arguments):
        self.done.append(action)
        return {}


@pytest.fixture
def service():
    return Service()


@pytest.fixture
def rules(tmp_path):
    """Write the choices for Linear in the two files, and return the one of Claude Code."""
    path = tmp_path / "claude" / "settings.json"
    path.parent.mkdir()

    def write(enabled=True, github_groups=None, **groups):
        choice = Choice(enabled, {**ALLOW, **groups})
        choices = {"linear": choice, "github": Choice(True, github_groups or ALLOW)}
        path.write_text(json.dumps(render({}, manifests.load(), choices)))
        config.save(config.with_choices(config.load(), choices))
        return path

    return write


def test_only_what_is_allowed_reaches_the_service(service, rules):
    linear_gate = Gate("linear", service, rules(write="ask"))
    linear_gate.call("ListIssues", {})
    for action in ("UpdateIssue", "SomethingNew"):
        with pytest.raises(NeedsApproval):
            linear_gate.call(action, {})
    with pytest.raises(AccessError, match="blocked"):
        linear_gate.call("DeleteIssue", {})
    assert service.done == ["ListIssues"]


def test_an_approval_is_for_one_action_and_never_goes_over_a_block(service, rules):
    linear_gate = Gate("linear", service, rules(write="ask"))
    with gate.approve(["linear:UpdateIssue", "linear:DeleteIssue"]):
        linear_gate.call("UpdateIssue", {})
        with pytest.raises(NeedsApproval):
            linear_gate.call("CreateIssue", {})
        with pytest.raises(AccessError, match="blocked"):
            linear_gate.call("DeleteIssue", {})
    with pytest.raises(NeedsApproval):
        linear_gate.call("UpdateIssue", {})
    assert service.done == ["UpdateIssue"]


def test_without_a_rule_nothing_happens(service, tmp_path):
    with pytest.raises(AccessError, match="nagare configure"):
        Gate("linear", service, tmp_path / "missing.json").call("ListIssues", {})
    (tmp_path / "broken.json").write_text("{")
    with pytest.raises(HooksError):
        Gate("linear", service, tmp_path / "broken.json").call("ListIssues", {})
    assert service.done == []


def test_a_change_is_valid_at_once(service, rules):
    linear_gate = Gate("linear", service, rules())
    linear_gate.call("UpdateIssue", {})
    rules(enabled=False)
    with pytest.raises(AccessError, match="off"):
        linear_gate.call("UpdateIssue", {})


def test_the_two_files_have_to_say_the_same(service, rules):
    path = rules()
    linear_gate = Gate("linear", service, path)
    data, hooks = config.load(), path.read_text()
    data["access"]["linear"]["delete"] = "allow"
    config.save(data)
    with pytest.raises(AccessError, match="are not the ones in"):
        linear_gate.call("DeleteIssue", {})
    rules()
    path.write_text(hooks.replace('\\"deny\\"', '\\"allow\\"'))
    assert path.read_text() != hooks
    with pytest.raises(AccessError, match="are not the ones in"):
        linear_gate.call("DeleteIssue", {})
    path.write_text(hooks)
    config.user_file().unlink()
    with pytest.raises(AccessError, match="nagare configure"):
        linear_gate.call("ListIssues", {})
    assert service.done == []


def test_every_action_of_the_script_is_known(rules):
    known = {item.name: item.actions for item in manifests.load()}
    for service, action in (*linear.NEEDS, *github.NEEDS, *github.CREATES):
        assert action in known[service]["read"] + known[service]["write"]
    gate.refuse_blocked(linear.NEEDS, rules(write="ask"))
    with pytest.raises(AccessError, match="CreateIssue"):
        gate.refuse_blocked(linear.NEEDS, rules(write="deny"))


def test_the_script_says_everything_it_needs():
    tree = ast.parse((ROOT / "workflows" / "engine" / "linear.py").read_text())
    called = {
        node.args[0].value
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "call"
    }
    # Only the board command searches.
    assert {("linear", action) for action in called - {"SearchEntities"}} == set(linear.NEEDS)


def test_the_installed_copy_uses_the_settings_beside_it(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "other"))
    assert claude_code.settings_file() == tmp_path / "other" / "settings.json"
    program = tmp_path / "mine" / "nagare"
    (program / "adapters").mkdir(parents=True)
    (program / "installed.json").write_text("{}")
    monkeypatch.setattr(claude_code, "ROOT", program)
    assert claude_code.settings_file() == tmp_path / "mine" / "settings.json"


# No code may reach a service without the check.


def modules():
    for folder in ("adapters", "scripts", "workflows"):
        for path in (ROOT / folder).rglob("*.py"):
            yield path.relative_to(ROOT).as_posix(), ast.parse(path.read_text())


def test_only_the_connection_uses_the_network():
    network = {"urllib", "http", "socket", "ssl", "requests", "httpx", "ftplib", "smtplib"}
    found = set()
    for name, tree in modules():
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            if any(item.split(".")[0] in network for item in names):
                found.add(name)
    assert found == {"workflows/engine/mcp.py"}


def test_a_connection_is_only_created_behind_the_gate():
    connections = []
    for name, tree in modules():
        behind = {
            id(argument)
            for node in ast.walk(tree)
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "Gate"
            for argument in node.args
        }
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                called = getattr(node.func, "id", getattr(node.func, "attr", ""))
                if called == "Mcp":
                    connections.append((name, id(node) in behind))
    assert connections == [("workflows/engine/linear.py", True)]


def test_only_known_modules_open_programs():
    """A new one could call a service by itself, so look at it before adding it here."""
    found = {
        name
        for name, tree in modules()
        for node in ast.walk(tree)
        if isinstance(node, ast.Import) and any(item.name == "subprocess" for item in node.names)
    }
    assert found == {
        "adapters/claude_hooks.py",
        "adapters/configure.py",
        "adapters/setup.py",
        "workflows/engine/claude.py",
        "workflows/engine/git.py",
        "workflows/engine/github.py",
        "workflows/engine/mcp.py",
        "workflows/engine/sandbox.py",
        "workflows/new_feature/python_project.py",
    }


# In a run.


@pytest.fixture
def asking(service, rules):
    """A workflow with two steps that change a card."""
    linear_gate = Gate("linear", service, rules(write="ask"))

    def change(context):
        linear_gate.call("UpdateIssue", {})
        return Done()

    steps = [Step("one", "One", "", change), Step("two", "Two", "", change)]
    return Workflow("test", lambda results: steps)


def test_a_run_asks_for_each_step(asking, service):
    run = state.create_run("test", "RSE-1", "spec", "one")
    flow.advance(run, asking, None)
    assert run.data["status"] == "waiting"
    assert "linear:UpdateIssue" in run.data["question"]["text"]
    assert service.done == []
    with pytest.raises(FlowError):
        flow.answer(run, asking, "yes")
    flow.answer(run, asking, "allow")
    flow.advance(run, asking, None)
    assert (run.data["step"], run.data["status"]) == ("two", "ready")
    flow.advance(run, asking, None)
    assert (run.data["step"], run.data["status"]) == ("two", "waiting")
    assert service.done == ["UpdateIssue"]
    flow.answer(run, asking, "stop")
    assert run.data["status"] == "stopped"


def test_an_earlier_answer_is_not_lost(service, rules):
    linear_gate = Gate("linear", service, rules(write="ask"))

    def step(context):
        if not context.answer:
            return flow.Ask("Which?", {"1": "one"})
        linear_gate.call("UpdateIssue", {})
        return Done({"chosen": context.answer.choice})

    workflow = Workflow("test", lambda results: [Step("one", "One", "", step)])
    run = state.create_run("test", "RSE-1", "spec", "one")
    for choice in ("1", "allow"):
        flow.advance(run, workflow, None)
        flow.answer(run, workflow, choice)
    flow.advance(run, workflow, None)
    assert run.data["status"] == "done"
    assert run.data["results"]["one"] == {"chosen": "1"}


# The command.


def nagare(path, tmp_path, *arguments):
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "nagare.py"), *arguments],
        env={**os.environ, "CLAUDE_CONFIG_DIR": str(path.parent)},
        cwd=tmp_path,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=False,
    )


def test_a_blocked_run_does_not_start(rules, tmp_path):
    spec = ROOT / "benchmarks" / "calculadora" / "spec.md"
    (tmp_path / "spec.md").write_text(spec.read_text())
    start = ("start", "RSE-1", "--spec", "spec.md", "--workflow", "new-feature")
    done = nagare(rules(write="deny"), tmp_path, *start, "--repository", "my-tool")
    assert done.returncode == 1
    assert "blocked" in done.stderr
    closed = rules(github_groups={**ALLOW, "write": "deny"})
    done = nagare(closed, tmp_path, *start, "--repository", "my-tool")
    assert "github: create_pull_request is blocked" in done.stderr
    assert "no runs" in nagare(rules(), tmp_path, "status").stdout


def test_the_board_command_has_the_check(rules, tmp_path):
    move = ("board", "move", "RSE-1", "In Review")
    assert "blocked" in nagare(rules(enabled=False), tmp_path, *move).stderr
    asked = nagare(rules(read="ask"), tmp_path, *move)
    assert "--approved" in asked.stderr
    # With the approval it goes on, and stops because there is no login here.
    done = nagare(rules(read="ask"), tmp_path, *move, "--approved")
    assert "nagare login" in done.stderr
    assert "Traceback" not in done.stderr


def test_the_code_command_has_the_check(rules, tmp_path):
    def git(*arguments):
        subprocess.run(["git", *arguments], cwd=tmp_path, check=True, capture_output=True)

    def push(path, *more):
        return nagare(path, tmp_path, "code", "push", *more).stderr

    git("init", "-q", "-b", "main")
    git("remote", "add", "origin", "https://github.com/team/app.git")
    assert "never writes to 'main'" in push(rules())
    git("switch", "-q", "-c", "feat/x")
    assert "git_push is blocked" in push(rules(github_groups={**ALLOW, "write": "deny"}))
    assert "--approved" in push(rules(github_groups={**ALLOW, "write": "ask"}))
    (tmp_path / "text.md").write_text("Text")
    closed = rules(github_groups={**ALLOW, "read": "deny"})
    line = ("code", "open-pr", "Title", "--text-file", "text.md")
    assert "search_repositories is blocked" in nagare(closed, tmp_path, *line).stderr
    shown = nagare(closed, tmp_path, "code", "show-pr", "1", "--folder", str(tmp_path))
    assert "pull_request_read is blocked" in shown.stderr
