"""How well each agent did each kind of task, in the runs that are saved.

It only shows numbers to the user. Nothing here changes who does a task.
"""

import json
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from workflows.engine import state
from workflows.engine.roster import LEVELS, TASKS

REPLIES = ("done", "stuck", "off_script")
"""The other outcomes are errors, such as a used-up subscription, and say nothing of the agent."""


@dataclass
class Work:
    """One piece of work of an agent, with its corrections."""

    task: str
    level: str | None
    agent: str
    model: str
    right: bool
    """It said that it finished, and no check asked for a correction."""
    cost_usd: float
    seconds: float


@dataclass(frozen=True)
class Row:
    task: str
    level: str | None
    agent: str
    model: str
    times: int
    right: int
    cost_usd: float
    """The average, with the corrections, also the ones that a stronger agent made."""
    minutes: float


def benchmarks_dir() -> Path:
    return state.runs_dir().parent / "benchmarks"


def of_projects() -> list[dict[str, Any]]:
    return [run.data for run in state.list_runs()]


def of_benchmarks() -> list[dict[str, Any]]:
    paths = sorted(benchmarks_dir().glob("*/*/state.json"))
    return [json.loads(path.read_text(encoding="utf-8")) for path in paths]


def rows(runs: Iterable[dict[str, Any]]) -> list[Row]:
    """Only runs that ended count, because the others may still need a correction."""
    groups: dict[tuple[str, str | None, str, str], list[Work]] = {}
    for run in runs:
        if run["status"] in state.FINISHED:
            for work in _works(run["calls"]):
                key = (work.task, work.level, work.agent, work.model)
                groups.setdefault(key, []).append(work)
    found = [
        Row(
            *key,
            times=len(works),
            right=sum(work.right for work in works),
            cost_usd=sum(work.cost_usd for work in works) / len(works),
            minutes=sum(work.seconds for work in works) / len(works) / 60,
        )
        for key, works in groups.items()
    ]
    return sorted(found, key=_order)


def without_tasks(runs: Iterable[dict[str, Any]]) -> int:
    """How many runs are from before the table of agents, and did not save the task."""
    return sum(any("task" not in call for call in run["calls"]) for run in runs)


def _works(calls: list[dict[str, Any]]) -> list[Work]:
    found: list[Work] = []
    last: dict[str, Work] = {}
    for call in calls:
        if "task" not in call or call["outcome"] not in REPLIES:
            continue
        cost, seconds = call["cost_usd"], call.get("seconds", 0)
        work = last.get(call["step"])
        if call["correction"] and work:
            work.right = False
            work.cost_usd += cost
            work.seconds += seconds
            continue
        work = Work(
            call["task"],
            call["level"],
            call["agent"],
            call["model"],
            call["outcome"] == "done",
            cost,
            seconds,
        )
        last[call["step"]] = work
        found.append(work)
    return found


def _order(row: Row) -> tuple[int, int, str, str]:
    task = TASKS.index(row.task) if row.task in TASKS else len(TASKS)
    level = LEVELS.index(row.level) if row.level in LEVELS else -1
    return task, level, row.agent, row.model
