"""A Python project that already exists: its libraries, and how to check it.

Nobody tells the script how the project is checked. It tries the tools that the project
already uses on the untouched code, and keeps only what passes there. So a check that
fails later fails because of the new work.
"""

import configparser
import re
import shutil
import tomllib
from pathlib import Path, PurePosixPath
from typing import Any

from workflows.engine import git, sandbox
from workflows.new_feature.python_project import (
    ProjectError,
    bad_library,
    run_in_copy,
    to_install,
    usable_python,
    uv,
)

CHECK_FILE = ".venv/nagare_check.py"
"""In the environment, because an agent cannot change it and it is never committed."""

CHECK = '''\
"""Checks the project. Nagare wrote this file, outside what is committed."""

import subprocess
import sys
from pathlib import Path

COMMANDS = {commands!r}
ACCEPTANCE = {acceptance!r}
OPTIONS = {options!r}
NO_TESTS = 5


def run(*arguments: str) -> int:
    print("$", *arguments, flush=True)
    # -P keeps a file of the project from taking the place of a tool.
    return subprocess.run([sys.executable, "-P", "-m", *arguments], check=False).returncode


results = []
for command in COMMANDS:
    code = run(*command)
    results.append(code == 0 or (command[0] == "pytest" and code == NO_TESTS))
acceptance = sorted(str(path) for path in Path().glob(ACCEPTANCE))
if acceptance:
    results.append(run("pytest", *OPTIONS, *acceptance) == 0)
sys.exit(0 if all(results) else 1)
'''

# Without conftest.py and the options of the project, because these tests depend on nothing else.
ACCEPTANCE_OPTIONS = [
    *("-q", "--noconftest", "--import-mode=importlib"),
    *("-o", "addopts=", "-o", "python_functions=test"),
]

NOT_COMMITTED = [
    ".venv/",
    "__pycache__/",
    "*.pyc",
    ".pytest_cache/",
    ".mypy_cache/",
    ".ruff_cache/",
    ".coverage",
]

REQUIREMENTS = [
    "requirements.txt",
    "requirements-dev.txt",
    "requirements_dev.txt",
    "dev-requirements.txt",
    "requirements-test.txt",
    "requirements_test.txt",
    "test-requirements.txt",
]

SETTINGS = {
    *("pyproject.toml", "uv.lock", "poetry.lock", "setup.py", "setup.cfg", "tox.ini"),
    *("pytest.ini", ".pytest.ini", "pytest.toml", ".pytest.toml", "mypy.ini", ".mypy.ini"),
    *("ruff.toml", ".ruff.toml", "noxfile.py", ".pre-commit-config.yaml", ".python-version"),
    *(".gitignore", ".gitattributes", ".gitmodules", "conftest.py", "check.py"),
}

ATTEMPTS = 3
"""How often to look for old tests that fail, because one failure can hide another."""


def needs_approval(name: str, change: str) -> bool:
    """Old tests and settings protect what already works. A new file of tests is free."""
    path = PurePosixPath(name)
    if path.name in SETTINGS or path.parts[0] == ".github":
        return True
    if path.name in REQUIREMENTS or "requirements" in path.parts[:-1]:
        return True
    in_tests = bool({"test", "tests"} & set(path.parts[:-1]))
    is_test = in_tests or path.match("test_*.py") or path.match("*_test.py")
    return is_test and change != "A"


class ExistingPython:
    command = f".venv/bin/python -P {CHECK_FILE}"
    """What the agent runs. The script runs the same one in a clean copy."""

    def __init__(self, python: str = "/usr/bin/python3"):
        self._python = python

    def study(self, folder: Path, acceptance: str) -> dict[str, Any]:
        """Install the project and find out which checks pass before anything changes."""
        files = git.files(folder)
        if not any(name.endswith(".py") for name in files):
            raise ProjectError("There is no Python code in this repository.")
        if any(name.startswith(".venv/") for name in files):
            raise ProjectError("The project has its own .venv in git. Remove it from there first.")
        facts: dict[str, Any] = {
            "commands": [],
            "acceptance": acceptance,
            "left_out": [],
            "failing": [],
            "tests": "",
        }
        shutil.rmtree(folder / ".venv", ignore_errors=True)
        self.install(folder, facts)
        for command in _style_and_types(folder):
            tried = [*command, "--check"] if command[:2] == ["ruff", "format"] else command
            result = _try(folder, tried)
            if result.code == 0:
                facts["commands"].append(command)
            else:
                facts["left_out"].append(
                    {"name": " ".join(tried), "reason": _last_line(result.output)}
                )
        _study_tests(folder, facts)
        self.install(folder, facts)
        return facts

    def install(self, folder: Path, facts: dict[str, Any]) -> None:
        """Bring the environment to what the project asks for now."""
        git.ignore(folder, NOT_COMMITTED)
        python = str(usable_python(self._python))
        if not (folder / ".venv").exists():
            uv(folder, "venv", "--quiet", "--python", python)
        # --no-build refuses packages that would run their own code to install.
        options = ["--quiet", "--no-build", "--link-mode", "copy"]
        if (folder / "uv.lock").is_file():
            everything = ["--inexact", "--all-groups", "--all-extras"]
            only_libraries = ["--no-install-project", "--no-install-workspace"]
            uv(
                *(folder, "sync", "--frozen", "--python", python, *options),
                *(*everything, *only_libraries),
                configured=True,
            )
        # Without --python, an environment that is active in the terminal would be used.
        here = ["pip", "install", "--python", ".venv/bin/python", *options]
        if not (folder / "uv.lock").is_file() and (sources := _sources(folder)):
            uv(folder, *here, *sources, configured=True)
        uv(folder, *here, *_tools(folder))
        _show_code(folder)
        text = CHECK.format(
            commands=facts["commands"],
            acceptance=facts["acceptance"],
            options=ACCEPTANCE_OPTIONS,
        )
        (folder / CHECK_FILE).write_text(text, encoding="utf-8")

    def add_libraries(self, folder: Path, libraries: list[str]) -> None:
        """Write the new libraries of the approved design where the project keeps its own."""
        for library in libraries:
            if bad_library(library):
                raise ProjectError(f"'{library}' is not a plain package name.")
        known = _libraries(folder)
        new = [name for name in to_install(libraries) if name not in known]
        if not new:
            return
        if _lists_libraries(_settings(folder)):
            lock = ["--no-build"] if (folder / "uv.lock").is_file() else ["--frozen"]
            python = str(usable_python(self._python))
            uv(
                *(folder, "add", "--quiet", "--no-sync", "--python", python, *lock, *new),
                configured=True,
            )
            return
        path = folder / "requirements.txt"
        text = path.read_text(encoding="utf-8") if path.is_file() else ""
        if text and not text.endswith("\n"):
            text += "\n"
        path.write_text(text + "\n".join(new) + "\n", encoding="utf-8")

    def check(
        self, folder: Path, facts: dict[str, Any], extra: dict[str, str] | None = None
    ) -> str | None:
        """Check a clean copy of what would be committed. Return what is wrong, if anything."""
        if ["ruff", "format", "."] in facts["commands"]:
            # Format the real files first, because the check only formats its own copy.
            environment = folder / ".venv"
            formatted = sandbox.run(
                [".venv/bin/python", "-P", "-m", "ruff", "format", "."],
                folder,
                {folder / ".git": folder / ".git", environment: environment},
            )
            if formatted.code != 0:
                return formatted.output[-4000:]
        result = run_in_copy(folder, self.command.split(), extra)
        return None if result.code == 0 else result.output[-4000:]

    def run_tests(self, folder: Path, file: str, text: str) -> tuple[list[str], str]:
        """Run one file of tests. Return the ones that fail, or the file if it cannot run."""
        command = ["pytest", *ACCEPTANCE_OPTIONS, "--color=no", "-rfE", file]
        result = run_in_copy(folder, [".venv/bin/python", "-P", "-m", *command], {file: text})
        errors = re.search(r"^ERROR ", result.output, re.MULTILINE)
        if result.code not in (0, 1) or errors:
            return [file], result.output[-4000:]
        return _failing(result.output), result.output[-4000:]


def _try(folder: Path, command: list[str]) -> sandbox.Result:
    return run_in_copy(folder, [".venv/bin/python", "-P", "-m", *command])


def _study_tests(folder: Path, facts: dict[str, Any]) -> None:
    """Run the old tests. The ones that already fail will not count."""
    command = ["pytest", "-q", "--color=no", f"--ignore-glob={facts['acceptance']}"]
    skipped: list[str] = []
    for _ in range(ATTEMPTS):
        result = _try(folder, [*command, "-rfE", *skipped])
        if result.code in (0, 5):
            facts["commands"].append([*command, *skipped])
            passed = re.search(r"\b(\d+) passed\b", result.output)
            facts["tests"] = passed[1] if passed else "0"
            return
        failing = _failing(result.output)
        new = [name for name in failing if name not in facts["failing"]]
        if not new:
            break
        facts["failing"] += new
        skipped += [f"--deselect={name}" if "::" in name else f"--ignore={name}" for name in new]
    facts["failing"] = []
    facts["left_out"].append({"name": "pytest", "reason": _last_line(result.output)})


def _failing(output: str) -> list[str]:
    """The tests, or whole files, in the summary that pytest writes at the end."""
    found = re.findall(r"^(?:FAILED|ERROR) (\S+\.py(?:::.*?)?)(?: - .*)?$", output, re.MULTILINE)
    return list(dict.fromkeys(found))


def _last_line(output: str) -> str:
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    return lines[-1][:200] if lines else "it gave no reason"


def _settings(folder: Path) -> dict[str, Any]:
    path = folder / "pyproject.toml"
    if not path.is_file():
        return {}
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise ProjectError(f"pyproject.toml cannot be read: {error}") from error


def _lists_libraries(settings: dict[str, Any]) -> bool:
    project = settings.get("project")
    return project is not None and "dependencies" not in project.get("dynamic", [])


def _sources(folder: Path) -> list[str]:
    """Where a project without uv.lock says which libraries it needs."""
    settings = _settings(folder)
    files = [name for name in REQUIREMENTS if (folder / name).is_file()]
    sources = [argument for name in files for argument in ("-r", name)]
    if _lists_libraries(settings):
        sources += ["-r", "pyproject.toml", "--all-extras"]
        for group in settings.get("dependency-groups", {}):
            sources += ["--group", group]
    if not sources and ("poetry" in settings.get("tool", {}) or (folder / "setup.py").is_file()):
        raise ProjectError(
            "The script cannot read the libraries of this project. It needs them in uv.lock, in "
            "the [project] table of pyproject.toml or in requirements.txt."
        )
    return sources


def _libraries(folder: Path) -> set[str]:
    """The names that the project already lists, as `to_install` writes them."""
    settings = _settings(folder)
    lines = list(settings.get("project", {}).get("dependencies", []))
    for name in REQUIREMENTS:
        if (folder / name).is_file():
            lines += (folder / name).read_text(encoding="utf-8").splitlines()
    names = [re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)", line) for line in lines]
    return {re.sub(r"[-_.]+", "-", name[1]).lower() for name in names if name}


def _uses(folder: Path, tool: str) -> dict[str, Any] | None:
    """The settings of a tool, or None if the project does not use it."""
    if tool in (tools := _settings(folder).get("tool", {})):
        return tools[tool]
    if any((folder / name).is_file() for name in (f"{tool}.toml", f".{tool}.toml")):
        return {}
    for name in (f"{tool}.ini", f".{tool}.ini", "setup.cfg"):
        parser = configparser.ConfigParser(interpolation=None, strict=False)
        try:
            parser.read(folder / name, encoding="utf-8")
        except configparser.Error:
            continue
        if parser.has_section(tool):
            return dict(parser[tool])
    return None


def _tools(folder: Path) -> list[str]:
    return ["pytest", *(tool for tool in ("mypy", "ruff") if _uses(folder, tool) is not None)]


def _style_and_types(folder: Path) -> list[list[str]]:
    commands = []
    if _uses(folder, "ruff") is not None:
        commands += [["ruff", "format", "."], ["ruff", "check", "."]]
    mypy = _uses(folder, "mypy")
    if mypy is not None:
        chosen = {"files", "modules", "packages"} & set(mypy)
        commands.append(["mypy"] if chosen else ["mypy", "."])
    return commands


def _show_code(folder: Path) -> None:
    """Let Python find the code of the project without installing it, also in a copy."""
    (packages,) = (folder / ".venv" / "lib").glob("python*/site-packages")
    # Relative to this file, so it follows the environment to each copy.
    (packages / "nagare.pth").write_text("../../../..\n../../../../src\n", encoding="utf-8")
