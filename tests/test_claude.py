"""The call to Claude Code, with a small program in its place. No tokens are spent."""

import contextlib
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from workflows.engine.agent import (
    AgentError,
    AgentPaused,
    AgentRequest,
    BudgetReached,
)
from workflows.engine.claude import ClaudeAgent, command


@pytest.fixture
def workspace(tmp_path):
    path = tmp_path / "copy"
    path.mkdir()
    return path


def request_for(workspace, **options):
    return AgentRequest("work", "Do it.", "haiku", workspace=workspace, **options)


def start_event(workspace, **changes):
    event = {"type": "system", "subtype": "init", "cwd": str(workspace)}
    return {**event, "tools": ["Read", "StructuredOutput"], "mcp_servers": [], **changes}


def result_event(**changes):
    return {
        "type": "result",
        "subtype": "success",
        "is_error": False,
        "structured_output": {"status": "done", "summary": "ok"},
        "usage": {
            "input_tokens": 1,
            "cache_creation_input_tokens": 2,
            "cache_read_input_tokens": 30,
            "output_tokens": 4,
        },
        "total_cost_usd": 0.5,
        **changes,
    }


def limit_event(status):
    return {"type": "rate_limit_event", "rate_limit_info": {"status": status}}


def program(tmp_path, body):
    path = tmp_path / "claude"
    path.write_text(f"#!{sys.executable}\nimport json, os, subprocess, sys, time\n{body}\n")
    path.chmod(0o755)
    return str(path)


def answering(tmp_path, *events, code=0):
    """A program that prints the events and ends."""
    lines = "\n".join(json.dumps(event) for event in events)
    return program(tmp_path, f"sys.stdin.read()\nprint({lines!r})\nsys.exit({code})")


def test_a_good_reply_brings_usage_and_denials(tmp_path, workspace):
    denial = {"tool_name": "Write", "tool_input": {"file_path": "/etc/x"}}
    agent = ClaudeAgent(
        answering(tmp_path, start_event(workspace), result_event(permission_denials=[denial]))
    )
    reply = agent.run(request_for(workspace))
    assert (reply.status, reply.summary, reply.denied) == ("done", "ok", ["Write /etc/x"])
    usage = reply.usage
    assert (usage.input_tokens, usage.cached_tokens, usage.output_tokens) == (3, 30, 4)
    assert usage.cost_usd == 0.5


def test_the_program_gets_the_prompt_and_no_secrets(tmp_path, workspace, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "secret")
    monkeypatch.setenv("GH_TOKEN", "secret")
    events = [start_event(workspace), result_event()]
    fake = program(
        tmp_path,
        "open('seen.json', 'w').write(json.dumps([sys.stdin.read(), dict(os.environ)]))\n"
        f"[print(json.dumps(event)) for event in {events!r}]",
    )
    ClaudeAgent(fake).run(request_for(workspace, check_command="make check", feedback="red"))
    prompt, environment = json.loads((workspace / "seen.json").read_text())
    assert prompt.startswith("Do it.")
    assert "`make check`" in prompt
    assert prompt.endswith("red")
    assert "secret" not in environment.values()


def options_of(arguments):
    settings = json.loads(arguments[arguments.index("--settings") + 1])
    return arguments[arguments.index("--tools") + 1], settings


def test_an_agent_that_only_reads_gets_no_other_tool(workspace):
    tools, settings = options_of(command("claude", request_for(workspace)))
    assert tools == "Read,Glob,Grep"
    assert settings["permissions"]["allow"] == ["Read(./**)"]


def test_an_agent_that_edits_is_kept_in_the_copy(workspace):
    tools, settings = options_of(
        command("claude", request_for(workspace, can_edit=True, check_command="make check"))
    )
    assert tools == "Read,Glob,Grep,Edit,Write,Bash"
    assert settings["permissions"]["allow"] == ["Read(./**)", "Edit(./**)", "Bash(make check)"]
    assert "Edit(./.git/**)" in settings["permissions"]["deny"]
    sandbox = settings["sandbox"]
    assert sandbox["enabled"] and sandbox["failIfUnavailable"]
    assert not sandbox["allowUnsandboxedCommands"]
    assert sandbox["filesystem"]["denyRead"] == ["~/", "/mnt"]


@pytest.mark.parametrize("check", ["make check && rm x", "cat x > y", "echo $HOME", "a\nb"])
def test_a_check_command_cannot_hide_another(workspace, check):
    with pytest.raises(AgentError, match="single plain command"):
        ClaudeAgent("never-called").run(request_for(workspace, check_command=check))


def failure(tmp_path, workspace, *events, code=0, **options):
    with pytest.raises(AgentError) as caught:
        ClaudeAgent(answering(tmp_path, *events, code=code)).run(request_for(workspace, **options))
    return caught.value


def test_the_spending_limit_keeps_what_was_used(tmp_path, workspace):
    stopped = result_event(subtype="error_max_budget_usd", is_error=True, structured_output=None)
    error = failure(tmp_path, workspace, start_event(workspace), stopped, code=1)
    assert isinstance(error, BudgetReached)
    assert error.usage.cost_usd == 0.5


def test_a_used_up_subscription_is_a_pause(tmp_path, workspace):
    refused = result_event(is_error=True, structured_output=None)
    events = [start_event(workspace), limit_event("allowed"), limit_event("rejected")]
    assert isinstance(failure(tmp_path, workspace, *events, refused, code=1), AgentPaused)
    assert isinstance(failure(tmp_path, workspace, *events, code=1), AgentPaused)


def test_a_reply_that_arrived_counts_even_at_the_limit(tmp_path, workspace):
    events = [start_event(workspace), limit_event("rejected"), result_event()]
    assert ClaudeAgent(answering(tmp_path, *events)).run(request_for(workspace)).status == "done"


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"tools": ["Read", "WebFetch"]}, "more tools"),
        ({"mcp_servers": [{"name": "linear"}]}, "more tools"),
        ({"cwd": "/"}, "did not work in the copy"),
    ],
)
def test_work_done_without_isolation_is_refused(tmp_path, workspace, changes, message):
    error = failure(tmp_path, workspace, start_event(workspace, **changes), result_event())
    assert message in str(error)


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"structured_output": None, "result": "hi"}, "no usable reply: hi"),
        ({"is_error": True, "result": "boom"}, "no usable reply: boom"),
        ({"structured_output": {"status": "great"}}, "unknown status"),
    ],
)
def test_a_reply_out_of_format_is_an_error(tmp_path, workspace, changes, message):
    error = failure(tmp_path, workspace, start_event(workspace), result_event(**changes))
    assert message in str(error)


def test_missing_data_is_an_error(tmp_path, workspace):
    schema = {"type": "object"}
    events = [start_event(workspace), result_event()]
    assert "left out the data" in str(failure(tmp_path, workspace, *events, data_schema=schema))


def test_a_program_that_breaks_is_reported(tmp_path, workspace):
    broken = program(tmp_path, "sys.exit('unknown option --tools')")
    with pytest.raises(AgentError, match="unknown option"):
        ClaudeAgent(broken).run(request_for(workspace))


def test_a_missing_copy_is_reported(tmp_path):
    with pytest.raises(AgentError, match="copy of the project"):
        ClaudeAgent("never-called").run(request_for(tmp_path / "nothing"))


def is_running(pid):
    """A killed process may stay listed for a moment as a zombie."""
    try:
        stat = Path(f"/proc/{pid}/stat").read_text()
    except FileNotFoundError:
        return False
    return stat.rsplit(")", 1)[1].split()[0] != "Z"


def wait_for(condition, seconds=5):
    limit = time.monotonic() + seconds
    while time.monotonic() < limit:
        if condition():
            return True
        time.sleep(0.05)
    return False


SLOW = """
child = subprocess.Popen(["sleep", "60"])
open("pids", "w").write(f"{os.getpid()} {child.pid}")
os.rename("pids", "ready")
time.sleep(60)
"""


def test_an_agent_that_takes_too_long_is_ended_with_its_children(tmp_path, workspace):
    slow = ClaudeAgent(program(tmp_path, SLOW))
    with pytest.raises(AgentError, match="passed the limit"):
        slow.run(request_for(workspace, timeout_seconds=2))
    pids = (workspace / "ready").read_text().split()
    assert wait_for(lambda: not any(is_running(pid) for pid in pids))


def test_the_agent_dies_if_the_script_is_killed(tmp_path, workspace):
    """Otherwise it would keep editing while a resumed run opens another one."""
    root = Path(__file__).parent.parent
    code = f"""
import sys
from pathlib import Path
sys.path.insert(0, {str(root)!r})
from workflows.engine.agent import AgentRequest
from workflows.engine.claude import ClaudeAgent
request = AgentRequest("work", "x", "haiku", workspace=Path({str(workspace)!r}))
ClaudeAgent({program(tmp_path, SLOW)!r}).run(request)
"""
    script = subprocess.Popen([sys.executable, "-c", code])
    assert wait_for((workspace / "ready").exists)
    agent, child = (workspace / "ready").read_text().split()
    os.kill(script.pid, signal.SIGKILL)
    script.wait()
    try:
        assert wait_for(lambda: not is_running(agent))
    finally:
        # It may have ended by itself.
        with contextlib.suppress(ProcessLookupError):
            os.kill(int(child), signal.SIGKILL)
