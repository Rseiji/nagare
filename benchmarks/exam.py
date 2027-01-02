"""Applies our own exam to a program. No agent sees the exam, before or after the work."""

import shutil
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree

from workflows.engine import sandbox

FOLDER = ".exam"
HELPER = Path(__file__).resolve().parent / "program.py"


class ExamError(Exception):
    """The exam did not run, so it says nothing about the program."""


@dataclass(frozen=True)
class Score:
    passed: int
    total: int
    failures: list[str]


def take(exam: Path, code: Path, run: Callable[[Path], sandbox.Result]) -> Score:
    """Copy the program and the exam to a new folder, and let `run` execute `command` there."""
    with tempfile.TemporaryDirectory(prefix="exam-", dir=code.parent) as name:
        folder = Path(name).resolve() / "program"
        shutil.copytree(code, folder, symlinks=True, ignore=shutil.ignore_patterns(".git", ".venv"))
        # A project could have brought a folder with this name.
        shutil.rmtree(folder / FOLDER, ignore_errors=True)
        (folder / FOLDER).mkdir()
        shutil.copy(exam, folder / FOLDER / "test_exam.py")
        shutil.copy(HELPER, folder / FOLDER / HELPER.name)
        (folder / FOLDER / "pytest.ini").write_text("[pytest]\n")
        output = run(folder).output
        return _read(folder / FOLDER / "result.xml", output)


def command(python: str) -> list[str]:
    """Nothing of the project changes how the exam runs: no settings, no conftest.py."""
    options = ["-q", "--noconftest", "-p", "no:cacheprovider", "-c", f"{FOLDER}/pytest.ini"]
    return [
        *(python, "-P", "-m", "pytest", *options),
        *("--rootdir", FOLDER, "--junitxml", f"{FOLDER}/result.xml", f"{FOLDER}/test_exam.py"),
    ]


def _read(path: Path, output: str) -> Score:
    try:
        cases = list(ElementTree.parse(path).iter("testcase"))
    except (OSError, ElementTree.ParseError):
        cases = []
    if not cases:
        raise ExamError(f"The exam did not run: {output.strip()[-500:]}")
    failures = [
        case.get("name", "")
        for case in cases
        if any(case.find(kind) is not None for kind in ("failure", "error", "skipped"))
    ]
    return Score(len(cases) - len(failures), len(cases), failures)
