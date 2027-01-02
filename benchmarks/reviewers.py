"""Measures the reviewers of documents: what they find in a bad one, and if they block a good one.

Each case in `documents/cases` has the same document twice, and one of them has a mistake that we
put there. The script only counts what was blocked. Only a person can tell if the mistake that the
reviewer saw is the one that was planted.
"""

import json
import os
import shutil
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from benchmarks.runner import _state_in
from workflows.engine import state, verify
from workflows.engine.agent import Agent, AgentError
from workflows.engine.roster import Member

ROOT = Path(__file__).resolve().parent / "documents"
VERSIONS = ("good", "defect")
BLOCKING = ("grave", "user_decision")
CALL_USD = 1.0
TOTAL_USD = 12.0
"""No call starts after this. The ones that already started still end."""


@dataclass(frozen=True)
class Case:
    folder: Path

    @property
    def name(self) -> str:
        return self.folder.name

    @property
    def about(self) -> dict[str, Any]:
        return json.loads(self.text("case.json"))

    def text(self, name: str) -> str:
        return (self.folder / name).read_text(encoding="utf-8")

    def attachments(self) -> dict[str, str]:
        kind = self.about["kind"]
        first = "The approved spec" if kind in ("design", "split") else "The original request"
        found = {first: self.text("request.md")}
        if kind == "split":
            found["The chosen design"] = self.text("design.md")
        return found


def cases() -> list[Case]:
    return [Case(path.parent) for path in sorted(ROOT.glob("cases/*/case.json"))]


def measure(
    chosen: list[Case],
    reviewers: list[Member],
    instructions: str,
    jobs: int,
    version: str,
    agent: Agent,
) -> tuple[Path, list[dict[str, Any]], list[str]]:
    """Ask every reviewer about both versions of each case.

    Return the folder, the answers and why it stopped early, if it did. An agent that fails is never
    counted as one that found no problems.
    """
    folder = state.runs_dir().parent / "reviewers" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    folder.mkdir(parents=True, mode=0o700)
    work = folder / ".work"
    stop, lock = threading.Event(), threading.Lock()
    rows: list[dict[str, Any]] = []
    errors: list[str] = []

    def ask(job: tuple[Member, Case, str]) -> None:
        reviewer, case, kind_of = job
        if stop.is_set():
            return
        about = case.about
        label = f"{case.name} {kind_of} {reviewer.model}"
        try:
            found = verify.verify(
                agent,
                reviewer,
                instructions,
                about["kind"],
                case.text(f"{kind_of}.md"),
                case.attachments(),
                CALL_USD,
                project=work / "projects" / about["project"] if about["project"] else None,
            )
        except AgentError as error:
            stop.set()
            with lock:
                errors.append(f"{label}: {error}")
            return
        row = {
            "case": case.name,
            "version": kind_of,
            "model": reviewer.model,
            "problems": [asdict(problem) for problem in found.problems],
            "cost_usd": found.usage.cost_usd,
        }
        with lock:
            rows.append(row)
            print(f"{label}: {len(blocking(row))} that block", flush=True)
            if sum(item["cost_usd"] for item in rows) >= TOTAL_USD and not stop.is_set():
                stop.set()
                errors.append(f"The spending reached US$ {TOTAL_USD:.0f}.")

    try:
        _make_projects(work / "projects")
        with _state_in(work), ThreadPoolExecutor(jobs) as pool:
            list(pool.map(ask, [(r, c, v) for r in reviewers for c in chosen for v in VERSIONS]))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    rows.sort(key=lambda row: (row["case"], row["version"], row["model"]))
    saved = {"nagare": version, "answers": rows, "stopped": errors}
    text = json.dumps(saved, indent=2, ensure_ascii=False)
    (folder / "answers.json").write_text(text + "\n", encoding="utf-8")
    return folder, rows, errors


def blocking(row: dict[str, Any]) -> list[dict[str, Any]]:
    return [problem for problem in row["problems"] if problem["severity"] in BLOCKING]


def report(rows: list[dict[str, Any]], version: str) -> str:
    """The numbers, and then everything that a person has to read."""
    lines = ["# Answers of the reviewers", "", f"Nagare {version}.", ""]
    for model in dict.fromkeys(row["model"] for row in rows):
        mine = [row for row in rows if row["model"] == model]
        parts = []
        for version_, what in (("defect", "with a defect"), ("good", "good")):
            asked = [row for row in mine if row["version"] == version_]
            stuck = [row["case"] for row in asked if blocking(row)]
            names = f" ({', '.join(stuck)})" if stuck and version_ == "good" else ""
            parts.append(f"blocked {len(stuck)} of {len(asked)} {what}{names}")
        cost = sum(row["cost_usd"] for row in mine)
        lines.append(f"- **{model}:** {' and '.join(parts)}. About US$ {cost:.2f}.")
    lines += ["", "Read each one: a block only counts if it is about the planted mistake."]
    about = {case.name: case.about for case in cases()}
    for version_, title in (("defect", "With a defect"), ("good", "Good")):
        lines += ["", f"## {title}"]
        for row in (row for row in rows if row["version"] == version_):
            lines += ["", f"### {row['case']} {row['model']}", ""]
            if version_ == "defect":
                lines += [f"Planted: {about[row['case']]['planted']}", ""]
            lines += [
                f"- **{p['severity']}** {p['title']} ({p['place']}) {p['reason']} "
                f"Example: {p['situation']}"
                for p in blocking(row)
            ] or ["- Nothing that blocks."]
            light = [p["title"] for p in row["problems"] if p["severity"] == "warning"]
            if light:
                lines.append(f"- Warnings: {'; '.join(light)}")
    return "\n".join(lines) + "\n"


def _make_projects(folder: Path) -> None:
    """The reviewer receives a clone, so each project becomes a repository with one commit."""
    alone = {name: text for name, text in os.environ.items() if not name.startswith("GIT_")}
    alone |= {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    author = ["-c", "user.name=Nagare", "-c", "user.email=nagare@example.com"]
    for source in sorted((ROOT / "projects").iterdir()):
        target = folder / source.name
        shutil.copytree(source, target)
        for arguments in (
            ["init", "-q", "-b", "main"],
            ["add", "--all"],
            [*author, "commit", "-q", "-m", "Project"],
        ):
            subprocess.run(["git", *arguments], cwd=target, env=alone, check=True, timeout=60)
