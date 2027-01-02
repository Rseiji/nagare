"""What the saved runs say about each agent."""

import json

import pytest

from workflows.engine import results
from workflows.engine.results import rows
from workflows.engine.state import create_run


def call(step="work", task="build", correction=0, **other):
    return {
        "task": task,
        "level": "simple" if task == "build" else None,
        "agent": "light",
        "model": "haiku",
        "step": step,
        "correction": correction,
        "outcome": "done",
        "cost_usd": 1.0,
        "seconds": 60,
        **other,
    }


def run(*calls, status="done"):
    return {"status": status, "calls": list(calls)}


def test_a_correction_belongs_to_who_started_the_work():
    corrected = [call(), call(correction=1), call(correction=2, agent="strong", model="opus")]
    (row,) = rows([run(*corrected), run(call())])
    assert (row.agent, row.times, row.right) == ("light", 2, 1)
    assert (row.cost_usd, row.minutes) == (2.0, 2.0)


def test_each_part_and_each_new_round_counts():
    (row,) = rows([run(call("part-1"), call("part-2"), call("part-2"), call("part-1"))])
    assert (row.times, row.right) == (4, 4)


def test_an_agent_that_did_not_finish_was_not_right():
    (row,) = rows([run(call(outcome="stuck"), call())])
    assert (row.times, row.right) == (2, 1)


@pytest.mark.parametrize(
    "ignored",
    [
        run(call(), status="waiting"),
        run(call(outcome="AgentPaused")),
        run({"step": "work", "correction": 0, "model": "opus", "outcome": "done", "cost_usd": 1}),
    ],
)
def test_what_says_nothing_of_the_agent_is_left_out(ignored):
    assert rows([ignored]) == []


def test_the_older_runs_are_counted():
    old = {"step": "work", "correction": 0, "outcome": "done"}
    assert results.without_tasks([run(old, old), run(call()), run()]) == 1


def test_the_order_is_the_one_of_the_table():
    calls = [
        call(level="complex"),
        call(level="simple"),
        call(task="design"),
        call(task="old-task"),
    ]
    assert [(row.task, row.level) for row in rows([run(*calls)])] == [
        ("design", None),
        ("build", "simple"),
        ("build", "complex"),
        ("old-task", None),
    ]


def test_the_command_keeps_the_projects_and_the_benchmark_apart(nagare):
    assert nagare("agents", "--results").stdout.count("nothing to show yet") == 2
    saved = create_run("example", "RSE-1", "a spec", "write")
    saved.data.update(run(call()))
    saved.save()
    folder = results.benchmarks_dir() / "20270101" / "calculadora-1"
    folder.mkdir(parents=True)
    (folder / "state.json").write_text(json.dumps(run(call(model="opus"), call(correction=1))))
    shown = nagare("agents", "--results").stdout
    mine, benchmark = shown.split("Benchmark:")
    assert "left out" not in shown
    assert "haiku" in mine and "1 (100%)" in mine and "US$ 1.00" in mine
    assert "opus" in benchmark and "0 (0%)" in benchmark and "2.0 min" in benchmark
