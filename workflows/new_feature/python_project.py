"""The Python project a run creates: its fixed files, its libraries and its check."""

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from workflows.engine import git, sandbox

ACCEPTANCE = "tests/acceptance"
TOOLS = ["mypy", "pytest", "ruff"]

CHECK = '''\
"""Formats the code, then checks style, types and tests.

Nagare wrote this file. A change in it, in pyproject.toml, in uv.lock, in .gitignore or
in tests/acceptance is undone, and the work is not accepted.
"""

import subprocess
import sys
from pathlib import Path


def run(*arguments: str) -> bool:
    print("$", *arguments, flush=True)
    # -P keeps a file of the project from taking the place of a tool.
    return subprocess.run([sys.executable, "-P", "-m", *arguments], check=False).returncode == 0


config = "pyproject.toml"
results = [
    run("ruff", "format", "--config", config, "."),
    run("ruff", "check", "--config", config, "."),
    run("mypy", "--config-file", config),
    run("pytest", "-q", "-c", config, "--ignore=tests/acceptance", "tests"),
]
if list(Path("tests/acceptance").glob("test_*.py")):
    # Without conftest.py, because the tests of the spec depend on nothing else.
    results.append(run("pytest", "-q", "-c", config, "--noconftest", "tests/acceptance"))
sys.exit(0 if all(results) else 1)
'''

PYPROJECT = """\
[project]
name = {name}
version = "0.1.0"
requires-python = ">=3.12"
dependencies = {libraries}

[dependency-groups]
dev = {tools}

[tool.ruff]
line-length = 100
extend-exclude = ["tests/acceptance"]

[tool.ruff.lint]
select = ["B", "E", "F", "I", "UP"]

[tool.mypy]
files = ["."]
mypy_path = "src"
explicit_package_bases = true
check_untyped_defs = true
ignore_missing_imports = true
exclude = ["^tests/acceptance/", "^\\\\.venv/"]

[tool.pytest.ini_options]
addopts = ["--import-mode=importlib", "-p", "no:cacheprovider"]
pythonpath = [".", "src"]
"""

IGNORE = """\
.venv/
__pycache__/
.mypy_cache/
.ruff_cache/
"""


class ProjectError(Exception):
    """The project could not be prepared."""


def bad_library(name: str) -> bool:
    """Only a plain package name: no address, no option and no version."""
    return not re.fullmatch(r"[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?", name)


def to_install(libraries: list[str]) -> list[str]:
    """Leave out what Python already has, because PyPI has packages with the same names."""
    names = {re.sub(r"[-_.]+", "-", name).lower() for name in libraries}
    return sorted(
        name
        for name in names
        if name.replace("-", "_") not in sys.stdlib_module_names and name not in TOOLS
    )


class PythonProject:
    command = ".venv/bin/python -P check.py"
    """What the agent runs. The script runs the same one in a clean copy."""

    protected = ("check.py", "pyproject.toml", "uv.lock", ".gitignore", ACCEPTANCE)

    def __init__(self, python: str = "/usr/bin/python3"):
        self._python = python

    def set_up(self, folder: Path, name: str, libraries: list[str]) -> None:
        """Write the fixed files and install the libraries of the approved design."""
        for library in libraries:
            if bad_library(library):
                raise ProjectError(f"'{library}' is not a plain package name.")
        python = usable_python(self._python)
        text = PYPROJECT.format(
            name=json.dumps(re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")),
            libraries=json.dumps(to_install(libraries)),
            tools=json.dumps(TOOLS),
        )
        (folder / "check.py").write_text(CHECK, encoding="utf-8")
        (folder / "pyproject.toml").write_text(text, encoding="utf-8")
        (folder / ".gitignore").write_text(IGNORE, encoding="utf-8")
        if not (folder / ".venv").exists():
            uv(folder, "venv", "--quiet", "--python", str(python))
        # --no-build refuses packages that would run their own code to install.
        uv(folder, "lock", "--quiet", "--no-build")
        uv(folder, "sync", "--quiet", "--locked", "--no-build", "--link-mode", "copy")

    def check(self, folder: Path, extra: dict[str, str] | None = None) -> str | None:
        """Check a clean copy of what would be committed. Return what is wrong, if anything.

        `extra` adds files the agent did not see, such as the acceptance tests.
        """
        environment = folder / ".venv"
        # Format the real files first, because the check only formats its own copy.
        ruff = [".venv/bin/python", "-P", "-m", "ruff", "format"]
        formatted = sandbox.run(
            [*ruff, "--config", "pyproject.toml", "."],
            folder,
            {folder / ".git": folder / ".git", environment: environment},
        )
        if formatted.code != 0:
            return formatted.output[-4000:]
        result = run_in_copy(folder, self.command.split(), extra)
        return None if result.code == 0 else result.output[-4000:]


def usable_python(program: str) -> Path:
    """The agent cannot read the home folder, so its Python must live outside it."""
    python = Path(program).resolve()
    if not python.is_file() or python.is_relative_to(Path.home()):
        raise ProjectError(f"The projects need a Python outside the home folder, not {python}.")
    return python


def run_in_copy(
    folder: Path, command: list[str], extra: dict[str, str] | None = None
) -> sandbox.Result:
    """Run a command, isolated, in a copy that only has what would be committed."""
    with tempfile.TemporaryDirectory(prefix="check-", dir=folder.parent) as name:
        copy = Path(name).resolve()
        for file in git.files(folder):
            (copy / file).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(folder / file, copy / file, follow_symlinks=False)
        for file, text in (extra or {}).items():
            (copy / file).parent.mkdir(parents=True, exist_ok=True)
            (copy / file).write_text(text, encoding="utf-8")
        return sandbox.run(command, copy, {copy / ".venv": folder / ".venv"})


def uv(folder: Path, *arguments: str, configured: bool = False) -> None:
    """Run uv. Only with `configured` it follows the settings that the project has for it."""
    home = str(Path.home() / ".local" / "bin" / "uv")
    program = shutil.which("uv") or shutil.which(home)
    if program is None:
        raise ProjectError("'uv' was not found on this machine.")
    command = [program, *([] if configured else ["--no-config"]), "--no-python-downloads"]
    command += arguments
    try:
        done = subprocess.run(
            command, cwd=folder, capture_output=True, text=True, timeout=600, check=False
        )
    except subprocess.TimeoutExpired as error:
        raise ProjectError("uv took more than 10 minutes.") from error
    if done.returncode != 0:
        raise ProjectError(f"uv {arguments[0]} failed: {done.stderr.strip()[-1000:]}")
