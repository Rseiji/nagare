"""The state of a run, kept on disk outside any repository."""

import fcntl
import json
import os
import re
import shutil
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SCHEMA = 1
FINISHED = ("done", "stopped")

CARD_PATTERN = re.compile(r"[a-z][a-z0-9]*-[0-9]+")


class StateError(Exception):
    """The run cannot be created, found or read."""


def runs_dir() -> Path:
    base = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state"
    return Path(base) / "nagare" / "runs"


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class Run:
    """One execution of a workflow. `data` is saved as a whole by `save`."""

    def __init__(self, path: Path, data: dict[str, Any]):
        self.path = path
        self.data = data

    @property
    def id(self) -> str:
        return self.path.name

    @property
    def spec(self) -> str:
        return (self.path / "spec.md").read_text(encoding="utf-8")

    def write_spec(self, text: str) -> None:
        """Replace the spec in one move, before it is approved."""
        temporary = self.path / "spec.md.tmp"
        temporary.write_text(text, encoding="utf-8")
        os.replace(temporary, self.path / "spec.md")

    def log(self, event: str, **details: Any) -> None:
        self.data["history"].append({"at": now(), "event": event, **details})

    def save(self) -> None:
        """Replace the state file in one move, so a crash never leaves half a file."""
        self.data["updated_at"] = now()
        text = json.dumps(self.data, indent=2, ensure_ascii=False)
        temporary = self.path / "state.json.tmp"
        with open(temporary, "w", encoding="utf-8") as file:
            file.write(text + "\n")
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, self.path / "state.json")
        _sync_directory(self.path)


def create_run(
    workflow: str,
    card: str,
    spec: str,
    first_step: str,
    repository: str | None = None,
    author_model: str | None = None,
) -> Run:
    """Create a run for a card, unless the card already has an unfinished one."""
    card = card.lower()
    if not CARD_PATTERN.fullmatch(card):
        raise StateError(f"'{card}' is not a card code. Use something like RSE-16.")
    if not spec.strip():
        raise StateError("The spec is empty.")

    root = runs_dir()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    with _locked(root / ".lock"):
        previous = [run for run in list_runs() if run.data["card"] == card]
        for run in previous:
            if run.data["status"] not in FINISHED:
                raise StateError(f"{card} already has an unfinished run: {run.id}.")
        run_id = f"{card}-{len(previous) + 1}"

        # Build the folder aside and move it at the end: a crash leaves no broken run.
        building = Path(tempfile.mkdtemp(prefix=".new-", dir=root))
        try:
            (building / "spec.md").write_text(spec, encoding="utf-8")
            run = Run(
                building,
                {
                    "schema": SCHEMA,
                    "workflow": workflow,
                    "card": card,
                    "repository": repository,
                    "author_model": author_model,
                    "status": "ready",
                    "step": first_step,
                    "running": False,
                    "question": None,
                    "answer": None,
                    "message": None,
                    "results": {},
                    "corrections": {},
                    "calls": [],
                    "history": [],
                    "created_at": now(),
                },
            )
            run.log("created")
            run.save()
            building.rename(root / run_id)
            _sync_directory(root)
        except BaseException:
            shutil.rmtree(building, ignore_errors=True)
            raise
    return Run(root / run_id, run.data)


def load_run(run_id: str) -> Run:
    """Read a run without locking it. Use `open_run` to change it."""
    path = runs_dir() / run_id
    if not re.fullmatch(CARD_PATTERN.pattern + r"-[0-9]+", run_id) or not path.is_dir():
        raise StateError(f"There is no run called '{run_id}'.")
    try:
        data = json.loads((path / "state.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise StateError(f"The state of {run_id} cannot be read: {error}") from error
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise StateError(f"{run_id} was saved by another version of Nagare.")
    return Run(path, data)


def list_runs() -> list[Run]:
    root = runs_dir()
    if not root.is_dir():
        return []
    names = [path.name for path in root.iterdir() if not path.name.startswith(".")]
    return [load_run(name) for name in sorted(names)]


@contextmanager
def open_run(run_id: str) -> Iterator[Run]:
    """Load a run that only this process can change until the block ends."""
    path = load_run(run_id).path
    with _locked(path / ".lock", busy=f"Another command is already working on {run_id}."):
        yield load_run(run_id)


def is_locked(run: Run) -> bool:
    """Tell whether a command is working on the run right now."""
    try:
        with _locked(run.path / ".lock", busy="busy"):
            return False
    except StateError:
        return True


@contextmanager
def _locked(path: Path, busy: str | None = None) -> Iterator[None]:
    """Hold a file lock. The system releases it if the process dies."""
    with open(path, "a", encoding="utf-8") as file:
        try:
            fcntl.flock(file, fcntl.LOCK_EX | (fcntl.LOCK_NB if busy else 0))
        except BlockingIOError as error:
            raise StateError(busy) from error
        yield


def _sync_directory(path: Path) -> None:
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
