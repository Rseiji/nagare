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
