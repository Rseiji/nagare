"""The table that says which agent does each task."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from workflows.engine import config
from workflows.engine.agent import AgentReply, FakeAgent
from workflows.engine.config import SettingsError, user_file
from workflows.engine.flow import Done, Failed, Step, Workflow, advance, first_step
from workflows.engine.roster import LEVELS, load
from workflows.engine.state import create_run, load_run

SCRIPT = Path(__file__).parent.parent / "scripts" / "nagare.py"


@pytest.fixture
def mine():
    """Write the file of the user, in the temporary folder of the test."""

    def write(text=None, **data):
        path = user_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text if text is not None else json.dumps({"schemaVersion": 1, **data}))
        return load(config.load())

    return write


def models(table, task, level="medium"):
    return [table.choose(task, level, correction).model for correction in range(3)]


def test_the_defaults_are_the_models_used_before_the_table():
    table = load()
    assert models(table, "build", "simple") == ["haiku", "haiku", "sonnet"]
    assert models(table, "build", "medium") == ["sonnet", "sonnet", "opus"]
    assert models(table, "build", "complex") == ["opus", "opus", "opus"]
    for task in ("design", "split"):
        assert models(table, task) == ["opus"] * 3
    for task in ("base", "tests", "reproduce", "fix"):
        assert models(table, task) == ["sonnet", "sonnet", "opus"]
    assert not any(row.changed for row in table.rows())


def test_the_user_writes_only_what_changes(mine):
    table = mine(tasks={"fix": "strong", "build": {"medium": "strong"}})
    assert models(table, "fix") == ["opus"] * 3
    assert [table.choose("build", level).model for level in LEVELS] == ["haiku", "opus", "opus"]
    assert models(table, "base") == ["sonnet", "sonnet", "opus"]
    changed = [(row.task, row.level) for row in table.rows() if row.changed]
    assert changed == [("build", "medium"), ("fix", None)]


def test_one_name_changes_every_level(mine):
    table = mine(tasks={"build": "light"})
    assert {table.choose("build", level).name for level in LEVELS} == {"light"}


def test_a_new_or_changed_agent_is_used(mine):
    agents = {
        "careful": {"model": "claude-opus-5[1m]", "stronger": None},
        "strong": {"model": "fable", "stronger": "careful"},
    }
    table = mine(agents=agents, tasks={"fix": "careful"})
    assert table.choose("fix").model == "claude-opus-5[1m]"
    assert models(table, "design") == ["fable", "fable", "claude-opus-5[1m]"]
    assert {row.task for row in table.rows() if row.changed} == {"design", "split", "build", "fix"}


AGENT = {"model": "opus", "stronger": None}


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ({"text": "{"}, "cannot be read as JSON"),
        ({"text": "[]"}, "schemaVersion"),
        ({"text": '{"schemaVersion": 2}'}, "schemaVersion"),
        ({"text": '{"schemaVersion": 1, "tasks": {"fix": "light", "fix": "strong"}}'}, "twice"),
        ({"models": {}}, "'models' does not exist"),
        ({"tasks": []}, "'tasks' must be an object"),
        ({"tasks": {"docs": "light"}}, "no task 'docs'. The tasks are: design"),
        ({"tasks": {"build": {"huge": "light"}}}, "no level 'huge'. The levels are: simple"),
        ({"tasks": {"build": {"simple": 1}}}, "'build.simple' needs"),
        ({"tasks": {"fix": {"simple": "light"}}}, "'fix' has no levels"),
        ({"tasks": {"fix": None}}, "'fix' needs the name"),
        ({"tasks": {"fix": "nobody"}}, "'nobody', which does not exist. The agents are: light"),
        ({"agents": {"x": {"model": "opus"}}}, "'x' needs 'model' and 'stronger'"),
        ({"agents": {"x": {**AGENT, "tools": "all"}}}, "nothing else"),
        ({"agents": {"x": {**AGENT, "model": "--allowed-tools"}}}, "not a valid name"),
        ({"agents": {"x": {**AGENT, "stronger": "y"}}}, "'y' as the stronger"),
        ({"agents": {"strong": {**AGENT, "stronger": "light"}}}, "stronger than itself"),
        ({"agents": {"strong": "opus"}}, "'strong' needs 'model'"),
    ],
)
def test_a_wrong_file_is_refused_with_its_name(mine, data, message):
    with pytest.raises(SettingsError, match=r"nagare/settings\.json") as error:
        mine(**data)
    assert message in str(error.value)


def test_an_incomplete_table_is_refused():
    data = config.load()
    del data["tasks"]["fix"]
    with pytest.raises(SettingsError, match="no agent for fix"):
        load(data)


def test_an_unknown_task_has_no_agent():
    with pytest.raises(SettingsError, match="'cook'"):
        load().choose("cook")


def test_each_call_records_who_did_it(mine):
    table = mine(agents={"strong": {"model": "fable", "stronger": None}})

    def work(context):
        context.ask_agent("x", "fix")
        context.ask_agent("x", "build", "complex")
        return Done()

    steps = [
        Step("work", "Work", "", work),
        Step("check", "Check", "", lambda context: Failed("red"), corrected_by="work"),
    ]
    workflow = Workflow("test", lambda results: steps)
    run = create_run("test", "RSE-1", "x", first_step(workflow))
    agent = FakeAgent(lambda request: AgentReply("done", "ok"))
    while run.data["status"] == "ready":
        advance(run, workflow, agent, table)
    calls = load_run(run.id).data["calls"]
    kept = [(call["task"], call["level"], call["agent"], call["model"]) for call in calls]
    assert kept[:2] == [
        ("fix", None, "standard", "sonnet"),
        ("build", "complex", "strong", "fable"),
    ]
    assert kept[4][2:] == ("strong", "fable")
    assert all(call["seconds"] >= 0 for call in calls)


@pytest.fixture
def nagare(tmp_path):
    (tmp_path / "spec.md").write_text("Say hello.")

    def call(*arguments):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *arguments],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            check=False,
        )

    return call


START = ("start", "RSE-1", "--spec", "spec.md", "--workflow", "example")


def test_the_command_shows_the_table(nagare, mine):
    shown = nagare("agents").stdout
    assert "yours" not in shown
    assert f"{user_file()} (it does not exist)" in shown
    mine(tasks={"fix": "strong"})
    (line,) = [line for line in nagare("agents").stdout.splitlines() if line.startswith("fix")]
    assert line.split() == ["fix", "-", "strong", "opus", "opus", "yours"]


def test_a_wrong_file_stops_before_anything_happens(nagare):
    path = user_file()
    path.parent.mkdir(parents=True)
    path.write_text("{")
    done = nagare(*START)
    assert (done.returncode, "Traceback" in done.stderr) == (1, False)
    assert str(path) in done.stderr
    assert "no runs" in nagare("status").stdout

    path.unlink()
    nagare(*START)
    nagare("run")
    nagare("answer", "rse-1-1", "approve")
    before = load_run("rse-1-1").data
    path.write_text("{")
    for command in ("next", "run"):
        assert nagare(command).returncode == 1
    assert load_run("rse-1-1").data == before
    path.unlink()
    assert "rse-1-1: done" in nagare("run").stdout


def test_the_command_shows_every_setting(nagare, mine):
    mine(tasks={"fix": "strong"}, agents={"careful": AGENT}, limits={"budgetUsd": 5})
    done = nagare("settings")
    found = {line.split()[0]: line.split()[1:] for line in done.stdout.splitlines() if line}
    assert found["tasks.fix"] == ["yours", '"strong"']
    assert found["agents.careful.model"] == ["yours", '"opus"']
    assert found["limits.budgetUsd"] == ["yours", "5"]
    assert found["board.service"] == ["Nagare", '"linear"']
    assert str(user_file()) in done.stdout
    assert "GitHub, Linear are not in use" in done.stdout
    with pytest.raises(SettingsError):
        mine(tasks={"fix": "nobody"})
    assert "'nobody', which does not exist" in nagare("settings").stderr
