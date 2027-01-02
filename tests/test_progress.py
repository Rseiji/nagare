import io
import os
import subprocess
import sys
from pathlib import Path

import pytest

from workflows import example
from workflows.add_feature import workflow as add_feature
from workflows.bugfix import workflow as bugfix
from workflows.engine import progress
from workflows.engine.agent import FakeAgent
from workflows.engine.flow import Ask, Done, Failed, Redo, Step, Workflow, advance, answer
from workflows.engine.state import create_run
from workflows.new_feature import workflow as new_feature

SCRIPT = Path(__file__).parent.parent / "scripts" / "nagare.py"
WORKFLOWS = [example.WORKFLOW, new_feature.WORKFLOW, add_feature.WORKFLOW, bugfix.WORKFLOW]
PARTS = {"split": {"parts": [{"title": "One"}, {"title": "Two"}]}}


def a_run(step, results=None):
    run = create_run("any", "RSE-1", "Say hello.", step)
    run.data["results"] = results or {}
    return run


def test_the_bar_has_no_end_until_the_feature_is_split():
    shown = progress.started(a_run("design"), new_feature.WORKFLOW)
    assert shown == ("\n🤖 Design: an agent proposes two designs\n   ████░…  step 5 of at least 18")


@pytest.mark.parametrize("workflow", [new_feature.WORKFLOW, add_feature.WORKFLOW])
def test_after_the_split_the_total_is_right(workflow):
    run = a_run("part-1-tests")
    assert "at least" in progress.started(a_run_at(run, "split", {}), workflow)
    run = a_run_at(run, "part-1-tests", PARTS)
    total = len(workflow.steps(PARTS))
    shown = progress.started(run, workflow)
    assert shown.endswith(f" of {total}")
    assert len(shown.splitlines()[-1].split()[0]) == progress.WIDTH


def a_run_at(run, step, results):
    run.data.update(step=step, results=results)
    return run


def test_a_workflow_with_a_fixed_number_of_steps_has_a_total():
    assert "at least" not in progress.started(a_run("read-card"), bugfix.WORKFLOW)


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda workflow: workflow.name)
def test_every_step_says_who_acts(workflow):
    for step in workflow.steps(PARTS):
        assert any(word in step.description.split() for word in progress.ACTORS), step.name


def test_the_first_one_named_is_who_acts():
    assert progress.actor("an agent writes a test, and the script sees that it fails") == "agent"
    assert progress.actor("the script writes your choice in the card") == "script"
    assert progress.actor("you review and merge the pull request") == "you"


def test_the_bar_is_only_full_when_the_run_is_done():
    for total in range(1, 60):
        assert progress._bar(total - 1, total).endswith("░")
        assert progress._bar(total, total) == "█" * progress.WIDTH


@pytest.mark.parametrize(
    ("state", "emoji"),
    [
        ("waiting", "🙋"),
        ("paused", "⏸️"),
        ("error", "❌"),
        ("interrupted", "⚠️"),
        ("ready", "👤"),
        ("running", "👤"),
    ],
)
def test_each_state_has_an_emoji(state, emoji):
    shown = progress.status(a_run("approve-spec"), example.WORKFLOW, state)
    assert shown.splitlines() == [
        f"{emoji} rse-1-1: {state}",
        f"   {'░' * 20}  step 1 of 4",
        "   Approve the spec: you decide whether the work starts",
    ]


def test_a_run_that_ended_does_not_need_its_workflow():
    run = a_run(None, {"a": {}, "b": {}})
    assert progress.status(run, None, "done") == (f"✅ rse-1-1: done\n   {'█' * 20}  2 of 2 steps")
    assert progress.status(run, None, "stopped") == "🛑 rse-1-1: stopped"


def test_what_happened_in_a_step():
    def review(context):
        if context.answer is None:
            return Ask("Is it good?", {"changes": "Ask for something else"})
        return Redo("Another one", "work")

    workflow = Workflow(
        "any",
        lambda results: [
            Step("work", "Work", "an agent works", lambda context: Done(summary="It works.")),
            Step("review", "Review", "you review", review, corrected_by="work"),
        ],
    )
    run, agent = a_run("work"), FakeAgent(lambda request: None)

    def ended(title):
        before = len(run.data["history"])
        advance(run, workflow, agent)
        return progress.ended(run, workflow, title, before)

    run.data["running"] = True
    interrupted, finished = ended("Work")
    assert interrupted.startswith("⚠️ Work: it was interrupted before")
    assert finished == "✅ Work: It works."
    assert ended("Review") == []  # The status shows the question.
    answer(run, workflow, "changes")
    assert ended("Review") == ["🔁 Review: back to 'Work', as you asked"]


def test_a_long_failure_is_short():
    failing = Step("check", "Check", "the script checks", lambda context: Failed("a\nb\nc\nd"))
    run, workflow = a_run("check"), Workflow("any", lambda results: [failing])
    advance(run, workflow, FakeAgent(lambda request: None))
    assert progress.ended(run, workflow, "Check", 0) == [
        "❌ Check did not pass: a\n   b\n   … and 2 more lines"
    ]
    assert run.data["question"]["error"] == "a\nb\nc\nd"


def test_an_output_without_these_characters_gets_plain_ones():
    output = io.TextIOWrapper(io.BytesIO(), encoding="ascii")
    progress.never_crash(output)
    output.write("⏸️ ██░… é")
    output.flush()
    assert output.buffer.getvalue() == b"* ##-... ?"
    progress.never_crash(io.StringIO())


def test_the_command_works_in_an_old_terminal(tmp_path):
    (tmp_path / "spec.md").write_text("Diga olá.", encoding="utf-8")

    def nagare(*arguments):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *arguments],
            cwd=tmp_path,
            env={**os.environ, "PYTHONIOENCODING": "ascii"},
            capture_output=True,
            text=True,
            check=False,
        )

    nagare("start", "RSE-1", "--spec", "spec.md", "--workflow", "example")
    shown = nagare("run")
    assert shown.returncode == 0, shown.stderr
    assert f"{'-' * 20}  step 1 of 4" in shown.stdout
