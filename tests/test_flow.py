import subprocess
import sys
from pathlib import Path

import crash_flow
import pytest

from workflows import example
from workflows.engine.agent import AgentReply, FakeAgent, Usage
from workflows.engine.flow import (
    Ask,
    Done,
    Failed,
    FlowError,
    Pause,
    Step,
    Workflow,
    advance,
    answer,
    first_step,
)
from workflows.engine.state import create_run, load_run

AGENT = FakeAgent(
    lambda request: AgentReply("done", "ok", usage=Usage("fake", 100, 20, 0.5)),
)


def flow_of(*steps):
    return Workflow("test", lambda results: list(steps))


def step(name, action, corrected_by=None):
    return Step(name, name.title(), name, action, corrected_by)


def start(workflow):
    return create_run(workflow.name, "RSE-1", "a spec", first_step(workflow))


def drive(run, workflow, agent=AGENT):
    while run.data["status"] == "ready":
        advance(run, workflow, agent)
    return run.data


def test_steps_run_in_order_and_see_earlier_results():
    workflow = flow_of(
        step("one", lambda context: Done({"value": 1})),
        step("two", lambda context: Done({"value": context.result("one")["value"] + 1})),
    )
    run = start(workflow)
    advance(run, workflow, AGENT)
    assert run.data["step"] == "two"
    advance(run, workflow, AGENT)
    assert run.data["status"] == "done"
    assert run.data["results"] == {"one": {"value": 1}, "two": {"value": 2}}
    with pytest.raises(FlowError, match="already done"):
        advance(run, workflow, AGENT)


def test_a_step_can_define_the_ones_after_it():
    def steps(results):
        parts = results.get("split", {}).get("parts", [])
        return [
            step("split", lambda context: Done({"parts": ["a", "b"]})),
            *(step(f"part-{part}", lambda context: Done()) for part in parts),
        ]

    workflow = Workflow("test", steps)
    data = drive(start(workflow), workflow)
    assert list(data["results"]) == ["split", "part-a", "part-b"]


def test_nothing_moves_without_the_answer():
    def choose(context):
        if context.answer is None:
            return Ask("Which?", {"a": "first", "b": "second"})
        return Done({"chosen": context.answer.choice, "note": context.answer.note})

    workflow = flow_of(step("choose", choose))
    run = start(workflow)
    assert drive(run, workflow)["status"] == "waiting"
    with pytest.raises(FlowError, match="waiting for an answer"):
        advance(run, workflow, AGENT)
    with pytest.raises(FlowError, match="not an option"):
        answer(run, workflow, "c")

    answer(run, workflow, "b", "because")
    with pytest.raises(FlowError, match="not waiting"):
        answer(run, workflow, "a")
    assert drive(run, workflow)["results"] == {"choose": {"chosen": "b", "note": "because"}}


def failing_flow(seen):
    def write(context):
        seen.append((context.correction, context.feedback))
        return Done()

    return flow_of(
        step("write", write),
        step("check", lambda context: Failed("red"), corrected_by="write"),
    )


def test_a_failed_check_gets_two_corrections_and_then_calls_the_user():
    seen = []
    workflow = failing_flow(seen)
    run = start(workflow)
    data = drive(run, workflow)
    assert seen == [(0, None), (1, "red"), (2, "red")]
    assert data["status"] == "waiting"
    assert list(data["question"]["options"]) == ["retry", "stop"]


def test_the_user_can_give_another_round_with_a_note():
    seen = []
    workflow = failing_flow(seen)
    run = start(workflow)
    drive(run, workflow)
    answer(run, workflow, "retry", "use the other file")
    drive(run, workflow)
    assert seen[3] == (0, "red\n\nFrom the user: use the other file")
    assert len(seen) == 6


def test_the_user_can_stop_after_a_failure():
    workflow = failing_flow([])
    run = start(workflow)
    drive(run, workflow)
    answer(run, workflow, "stop")
    assert run.data["status"] == "stopped"


def test_two_checks_share_the_limit_of_the_step_that_corrects_them():
    tries = []

    def write(context):
        tries.append(context.correction)
        return Done()

    def second(context):
        return Failed("still red")

    def first(context):
        return Failed("red") if len(tries) == 1 else Done()

    workflow = flow_of(
        step("write", write),
        step("first", first, corrected_by="write"),
        step("second", second, corrected_by="write"),
    )
    assert drive(start(workflow), workflow)["status"] == "waiting"
    assert tries == [0, 1, 2]


def test_a_check_nobody_corrects_calls_the_user_at_once():
    workflow = flow_of(step("check", lambda context: Failed("red")))
    assert drive(start(workflow), workflow)["status"] == "waiting"


def test_a_pause_does_not_use_a_correction():
    outcomes = [Pause("usage limit"), Done()]
    workflow = flow_of(step("work", lambda context: outcomes.pop(0)))
    run = start(workflow)
    data = drive(run, workflow)
    assert (data["status"], data["message"]) == ("paused", "usage limit")
    advance(run, workflow, AGENT)
    assert data["status"] == "done"
    assert data["corrections"] == {}


@pytest.mark.parametrize("bad", [None, Done({"x": object()}), Ask("?", {})])
def test_a_broken_step_is_reported_and_can_be_repeated(bad):
    outcomes = [bad, Done()]
    workflow = flow_of(step("work", lambda context: outcomes.pop(0)))
    run = start(workflow)
    drive(run, workflow)
    assert load_run(run.id).data["status"] == "error"
    advance(run, workflow, AGENT)
    assert run.data["status"] == "done"


def test_usage_is_recorded_even_if_the_step_breaks():
    def work(context):
        context.ask_agent("do it")
        raise RuntimeError("after the call")

    workflow = flow_of(step("work", work))
    run = start(workflow)
    drive(run, workflow)
    (call,) = load_run(run.id).data["calls"]
    assert (call["step"], call["input_tokens"], call["cost_usd"]) == ("work", 100, 0.5)


def test_a_step_removed_from_the_workflow_is_reported():
    run = start(flow_of(step("old", lambda context: Done())))
    with pytest.raises(FlowError, match="no longer exists"):
        advance(run, flow_of(step("new", lambda context: Done())), AGENT)


class Crash(BaseException):
    """Stands for the process dying: nothing in the engine may catch it."""


def finish_example(run_id):
    """Resume from what is on disk, as a new process would."""
    while True:
        run = load_run(run_id)
        if run.data["status"] == "waiting":
            answer(run, example.WORKFLOW, "approve")
        elif run.data["status"] == "ready":
            advance(run, example.WORKFLOW, example.AGENT)
        else:
            return run.data


def outcome_of(data):
    return {key: data[key] for key in ("status", "step", "results", "corrections")}


def test_the_example_resumes_from_a_crash_at_any_save(monkeypatch):
    from workflows.engine.state import Run

    real_save = Run.save
    expected = outcome_of(finish_example(start(example.WORKFLOW).id))
    assert expected["status"] == "done"
    assert expected["corrections"]["implement"]["count"] == 1

    crashes = 0
    for moment in ("before", "after"):
        for crash_at in range(1, 100):
            run_id = start(example.WORKFLOW).id
            saves = 0

            def save(self, moment=moment, crash_at=crash_at):
                nonlocal saves
                saves += 1
                if saves == crash_at and moment == "before":
                    raise Crash
                real_save(self)
                if saves == crash_at:
                    raise Crash

            with monkeypatch.context() as patch:
                patch.setattr(Run, "save", save)
                try:
                    finish_example(run_id)
                    crashed = False
                except Crash:
                    crashed = True
            assert outcome_of(finish_example(run_id)) == expected, (moment, crash_at)
            if not crashed:
                break
            crashes += 1
    assert crashes > 20


@pytest.mark.parametrize("die_in", crash_flow.NAMES)
def test_a_killed_process_resumes_at_the_step_it_was_in(die_in):
    run = start(crash_flow.build())
    script = str(Path(crash_flow.__file__))

    killed = subprocess.run([sys.executable, script, run.id, die_in], check=False)
    assert killed.returncode == -9
    data = load_run(run.id).data
    assert (data["step"], data["running"]) == (die_in, True)
    finished = crash_flow.NAMES[: crash_flow.NAMES.index(die_in)]
    assert list(data["results"]) == finished

    subprocess.run([sys.executable, script, run.id, "none"], check=True)
    data = load_run(run.id).data
    assert data["status"] == "done"
    started = [entry["step"] for entry in data["history"] if entry["event"] == "started"]
    assert [started.count(name) for name in crash_flow.NAMES] == [
        2 if name == die_in else 1 for name in crash_flow.NAMES
    ]
