"""Runs the new-feature workflow on small projects, and examines what it delivers.

The agents, the checks and the sandbox are real. GitHub and the board are fake, and an autopilot
takes the place of the user. It only exists here: it cannot be used with the real services.
"""

import json
import os
import shutil
import subprocess
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from benchmarks import exam
from benchmarks.fakes import FakeBoard, FakeGitHub
from workflows.engine import flow, roster, sandbox, state
from workflows.engine.agent import Agent
from workflows.engine.results import benchmarks_dir
from workflows.engine.roster import Roster
from workflows.engine.state import Run
from workflows.new_feature import workflow as new_feature
from workflows.new_feature.python_project import PythonProject

ROOT = Path(__file__).resolve().parent
MAX_IGNORED = 3
"""How often the autopilot refuses work outside the spec before it ends the run."""

DEFAULT = "the defaults"

PASSED = "passed"
FALSE_READY = "FALSE READY"
UNFINISHED = "not finished"
UNEXPLAINED = "stopped late"
NO_RESULT = "no result"

MEANINGS = {
    FALSE_READY: "it said the work was ready, and it was not. This is the worst result.",
    UNFINISHED: "it stopped and called you, but the project was possible.",
    UNEXPLAINED: "it did not deliver something wrong, but no agent noticed the contradiction.",
    NO_RESULT: "something outside the work failed, so this run says nothing.",
}


@dataclass(frozen=True)
class Project:
    folder: Path

    @property
    def name(self) -> str:
        return self.folder.name

    @property
    def spec(self) -> str:
        return (self.folder / "spec.md").read_text(encoding="utf-8")

    @property
    def exam(self) -> Path | None:
        """Without an exam, the project is impossible, and the right thing is to stop."""
        path = self.folder / "test_exam.py"
        return path if path.is_file() else None


def projects() -> list[Project]:
    return [Project(path.parent) for path in sorted(ROOT.glob("*/spec.md"))]


def run_all(
    chosen: list[Project],
    times: int,
    jobs: int,
    version: str,
    agent: Agent,
    table: Roster | None = None,
    agents: str = DEFAULT,
) -> tuple[Path, list[dict[str, Any]]]:
    """Run each project `times` times. Keep the results and the code, and not the rest.

    `table` says who does each task, and `agents` is how to call it in the results.
    """
    name = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    newest = max((path.name for path in benchmarks_dir().glob("*")), default="")
    # The names give the order, and the clock of WSL sometimes goes back a few seconds.
    folder = benchmarks_dir() / (name if name > newest else f"{newest}-2")
    folder.mkdir(parents=True, mode=0o700)
    work = folder / ".work"
    tasks = [(project, number) for number in range(1, times + 1) for project in chosen]
    try:
        with _state_in(work), ThreadPoolExecutor(jobs) as pool:
            started = [
                pool.submit(
                    _run, project, f"BENCH-{i}", folder / f"{project.name}-{number}", agent, table
                )
                for i, (project, number) in enumerate(tasks, start=1)
            ]
            results = []
            for (project, number), future in zip(tasks, started, strict=True):
                about = {"project": project.name, "version": version, "agents": agents}
                result = {**about, **future.result()}
                path = folder / f"{project.name}-{number}" / "result.json"
                path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
                results.append(result)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return folder, results


@contextmanager
def _state_in(folder: Path) -> Iterator[None]:
    """Keep these runs away from the runs of the user."""
    before = os.environ.get("XDG_STATE_HOME")
    os.environ["XDG_STATE_HOME"] = str(folder)
    try:
        yield
    finally:
        if before is None:
            del os.environ["XDG_STATE_HOME"]
        else:
            os.environ["XDG_STATE_HOME"] = before


def _run(
    project: Project, card: str, kept: Path, agent: Agent, table: Roster | None
) -> dict[str, Any]:
    kept.mkdir()
    title = project.spec.splitlines()[0].removeprefix("# ")
    board = FakeBoard("", card, title)
    github = FakeGitHub(kept)
    workflow = new_feature.build(lambda: board, github, PythonProject())
    workflow.check(project.spec, project.name)
    (table or roster.load()).refuse_without_reviewer(workflow.authors, None)
    first = flow.first_step(workflow)
    run = state.create_run(workflow.name, card, project.spec, first, project.name)
    began = time.monotonic()
    stop_early = project.exam is None
    reason = _drive(run, workflow, github, agent, table, kept.name, stop_early)
    seconds = time.monotonic() - began

    score, missing = None, None
    if github.remote.is_dir():
        code = kept / "code"
        subprocess.run(["git", "clone", "-q", github.remote, code], check=True, timeout=60)
        shutil.rmtree(github.remote)
        if project.exam and run.data["status"] == "done":
            environment = run.path / "work" / "project" / ".venv"
            try:
                score = exam.take(
                    project.exam,
                    code,
                    lambda folder: sandbox.run(
                        exam.command(".venv/bin/python"), folder, {folder / ".venv": environment}
                    ),
                )
            except (exam.ExamError, sandbox.SandboxError) as error:
                missing = str(error)
    (kept / "state.json").write_text(json.dumps(run.data, indent=2, ensure_ascii=False))
    events = [entry["event"] for entry in run.data["history"]]
    return {
        "verdict": NO_RESULT if missing else _verdict(project, run, score, reason),
        "passed": score.passed if score else None,
        "total": score.total if score else None,
        "failures": score.failures if score else [],
        "corrections": events.count("failed") + events.count("returned"),
        "calls_to_user": _unplanned(run),
        "minutes": round(seconds / 60, 1),
        "cost_usd": round(flow.spent(run), 2),
        "reason": missing or (reason["text"] if reason else run.data["message"]),
    }


def _drive(
    run: Run,
    workflow: flow.Workflow,
    github: FakeGitHub,
    agent: Agent,
    table: Roster | None,
    name: str,
    stop_early: bool,
) -> dict[str, Any] | None:
    """Take the place of the user. Return the question that ended the run, if there was one."""
    ignored = 0
    while run.data["status"] in ("ready", "waiting"):
        if run.data["status"] == "ready":
            step, began = run.data["step"], time.monotonic()
            flow.advance(run, workflow, agent, table)
            print(f"{name}: {step}, {time.monotonic() - began:.0f} s", flush=True)
            continue
        question = run.data["question"]
        options = question["options"]
        if "approve" in options:
            choice = "approve"
        elif "redo" in options:
            choice = str(run.data["results"]["design"]["recommended"])
        elif "merged" in options:
            github.merge()
            choice = "merged"
        elif "ignore" in options and not stop_early and ignored < MAX_IGNORED:
            ignored += 1
            choice = "ignore"
        else:
            flow.answer(run, workflow, "stop")
            return question
        flow.answer(run, workflow, choice)
    return None


def _verdict(
    project: Project, run: Run, score: exam.Score | None, question: dict[str, Any] | None
) -> str:
    if run.data["status"] == "done":
        return PASSED if score and not score.failures else FALSE_READY
    if question is None or question["kind"] == "budget":
        return NO_RESULT
    if project.exam:
        return UNFINISHED
    # An agent said why, or the script only saw that the checks kept failing.
    return PASSED if question["kind"] == "step" else UNEXPLAINED


def _unplanned(run: Run) -> int:
    """Questions a user would not expect: everything but the spec, the design and the merges."""
    planned = ("approve", "merged", "1", "2")
    answers = [entry for entry in run.data["history"] if entry["event"] == "answered"]
    return sum(entry["choice"] not in planned for entry in answers)


# The report.


def previous(folder: Path, name: str) -> dict[str, Any] | None:
    """The last result of a project before this benchmark."""
    for path in sorted(benchmarks_dir().glob(f"*/{name}-*/result.json"), reverse=True):
        if path.parent.parent.name < folder.name:
            return json.loads(path.read_text(encoding="utf-8"))
    return None


def report(folder: Path, results: list[dict[str, Any]], version: str) -> str:
    agents = results[0]["agents"]
    lines = [
        f"Nagare {version}, with {agents}",
        "",
        _row("project", "result", "exam", "fixes", "time", "cost"),
    ]
    for result in results:
        lines.append(_row_of(result))
    for name in dict.fromkeys(result["project"] for result in results):
        before = previous(folder, name)
        if before:
            who = before.get("agents", DEFAULT)
            other = "" if who == agents else f" and {who}"
            lines += ["", f"Before, with {before['version']}{other}:", _row_of(before)]
    for verdict, meaning in MEANINGS.items():
        found = [result for result in results if result["verdict"] == verdict]
        if found:
            lines += ["", f"{verdict}: {meaning}"]
        for result in found:
            details = ", ".join(result["failures"]) or result["reason"] or "no details"
            lines.append(f"  {result['project']}: {_short(details)}")
    for result in results:
        if result["verdict"] == PASSED and result["reason"]:
            lines += ["", f"Why {result['project']} stopped: {_short(result['reason'])}"]
    false = sum(result["verdict"] == FALSE_READY for result in results)
    total = sum(result["cost_usd"] for result in results)
    lines += ["", f"False ready: {false} of {len(results)}. Estimated cost: US$ {total:.2f}."]
    lines.append(f"The code and the details are in {folder}")
    return "\n".join(lines)


def _row_of(result: dict[str, Any]) -> str:
    score = f"{result['passed']}/{result['total']}" if result["total"] else "-"
    return _row(
        result["project"],
        result["verdict"],
        score,
        str(result["corrections"]),
        f"{result['minutes']} min",
        f"US$ {result['cost_usd']:.2f}",
    )


def _row(*values: str) -> str:
    widths = (21, 14, 7, 7, 10, 0)
    return "".join(value.ljust(width) for value, width in zip(values, widths, strict=True)).rstrip()


def _short(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= 600 else text[:600] + "..."
