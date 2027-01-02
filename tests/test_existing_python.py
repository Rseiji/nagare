"""Projects that already exist, installed and checked for real."""

import subprocess

import pytest

from tests.test_new_feature import identity  # noqa: F401
from tests.test_python_project import real
from workflows.add_feature.existing_python import ExistingPython, ProjectError, _failing
from workflows.engine import git

ACCEPTANCE = "tests/acceptance/test_rse_1_1_part_*.py"
FILE = ACCEPTANCE.replace("*", "1")

# In `src`, with a style that passes, types that do not, and one test that needs the network.
PROJECT = {
    "pyproject.toml": """\
[project]
name = "shop"
version = "1"
requires-python = ">=3.10"
dependencies = ["iniconfig"]

[dependency-groups]
dev = ["pytest"]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.ruff]
line-length = 100

[tool.mypy]
strict = true

[tool.pytest.ini_options]
testpaths = ["tests"]
""",
    "src/shop/__init__.py": "",
    "src/shop/price.py": (
        "import iniconfig\n\nREADER = iniconfig.IniConfig\n\n\ndef double(x):\n    return 2 * x\n"
    ),
    "tests/conftest.py": "import pytest\n\n\n@pytest.fixture\ndef two():\n    return 2\n",
    "tests/test_price.py": (
        "import urllib.request\n\nfrom shop.price import double\n\n\n"
        "def test_double(two):\n    assert double(two) == 4\n\n\n"
        'def test_net():\n    urllib.request.urlopen("https://example.com", timeout=5)\n'
    ),
}


def create(folder, files):
    for name, text in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text)
    subprocess.run(["git", "init", "-q", "-b", "work"], cwd=folder, check=True)
    git.commit(folder, "old")
    return folder


@pytest.fixture
def project(tmp_path):
    folder = tmp_path / "project"
    folder.mkdir()
    return create(folder, PROJECT)


@real
def test_only_what_passes_today_is_used(project):
    python = ExistingPython()
    facts = python.study(project, ACCEPTANCE)
    assert [command[0:2] for command in facts["commands"]] == [
        ["ruff", "format"],
        ["ruff", "check"],
        ["pytest", "-q"],
    ]
    assert [item["name"] for item in facts["left_out"]] == ["mypy ."]
    assert facts["failing"] == ["tests/test_price.py::test_net"]
    assert facts["tests"] == "1"
    assert git.changes(project, "HEAD") == {}
    assert python.check(project, facts) is None

    # The feature breaks an old test.
    code = project / "src/shop/price.py"
    code.write_text(code.read_text().replace("2 * x", "3 * x"))
    assert "test_double" in python.check(project, facts)
    code.write_text(PROJECT["src/shop/price.py"])

    # The acceptance tests count, and their style does not.
    header = "# fmt: off\n# ruff: noqa\n# mypy: ignore-errors\n"
    test = (
        "import os, shop.price\ndef test_criterion_1_x( ):\n    assert shop.price.double(1)=={}\n"
    )
    assert python.check(project, facts, {FILE: header + test.format(2)}) is None
    assert "test_criterion_1_x" in python.check(project, facts, {FILE: header + test.format(3)})

    # A new file of the agent is formatted, and not refused.
    (project / "src/shop/new.py").write_text("y = {  'a':1 }\n")
    assert python.check(project, facts) is None
    assert (project / "src/shop/new.py").read_text() == 'y = {"a": 1}\n'

    # What the agent runs gives the same answer.
    done = subprocess.run(python.command.split(), cwd=project, capture_output=True, text=True)
    assert done.returncode == 0, done.stdout
    assert git.changes(project, "HEAD") == {"src/shop/new.py": "A"}


@real
def test_the_tests_of_a_bug_fail_or_cannot_run(tmp_path):
    folder = create(tmp_path, {"app.py": "def double(x):\n    return 3 * x\n"})
    python = ExistingPython()
    python.study(folder, ACCEPTANCE)
    test = "import app\ndef test_criterion_1_x():\n    assert app.double(1) == {}\n"
    failing, output = python.run_tests(folder, FILE, test.format(2))
    assert failing == [f"{FILE}::test_criterion_1_x"]
    assert "assert 3 == 2" in output
    assert python.run_tests(folder, FILE, test.format(3))[0] == []
    assert python.run_tests(folder, FILE, "import nothing_here\n")[0] == [FILE]
    fixture = "def test_criterion_1_x(unknown):\n    pass\n"
    assert python.run_tests(folder, FILE, fixture)[0] == [FILE]
    assert not (folder / FILE).exists()


@real
def test_a_project_with_a_lock_gets_the_new_library_in_it(project):
    uv = ["uv", "--no-config", "lock", "--quiet"]
    subprocess.run(uv, cwd=project, check=True)
    python = ExistingPython()
    facts = python.study(project, ACCEPTANCE)
    python.add_libraries(project, ["pluggy", "iniconfig", "json"])
    python.install(project, facts)
    settings = (project / "pyproject.toml").read_text()
    assert "pluggy" in settings
    assert settings.count("iniconfig") == 1
    assert 'name = "pluggy"' in (project / "uv.lock").read_text()
    assert python.check(project, facts) is None


@real
def test_a_project_with_only_requirements_and_no_tests(tmp_path):
    files = {"app.py": "import iniconfig\n", "requirements.txt": "iniconfig"}
    folder = create(tmp_path, files)
    python = ExistingPython()
    facts = python.study(folder, ACCEPTANCE)
    assert (facts["tests"], facts["left_out"]) == ("0", [])
    python.add_libraries(folder, ["pluggy", "iniconfig"])
    assert (folder / "requirements.txt").read_text() == "iniconfig\npluggy\n"
    python.install(folder, facts)
    test = "import app, pluggy\ndef test_criterion_1_x():\n    pass\n"
    assert python.check(folder, facts, {FILE: test}) is None


@real
@pytest.mark.parametrize(
    ("files", "message"),
    [
        ({"index.js": ""}, "no Python code"),
        ({"app.py": "", "pyproject.toml": "[tool.poetry]\nname = 'x'\n"}, "cannot read the lib"),
        ({"app.py": "", "setup.py": ""}, "cannot read the lib"),
        ({"app.py": "", ".venv/x": ""}, "its own .venv"),
    ],
)
def test_a_project_it_cannot_work_with_is_refused(tmp_path, files, message):
    with pytest.raises(ProjectError, match=message):
        ExistingPython().study(create(tmp_path, files), ACCEPTANCE)


def test_the_tests_that_fail_are_read_from_the_summary():
    output = """\
FAILED tests/test_a.py::test_x[a b] - assert 1 == 2
FAILED tests/test_a.py::TestB::test_y
ERROR tests/test_c.py - ModuleNotFoundError: No module named 'x'
ERROR tests/test_c.py - ModuleNotFoundError: No module named 'x'
1 failed, 2 passed in 0.1s
"""
    assert _failing(output) == [
        "tests/test_a.py::test_x[a b]",
        "tests/test_a.py::TestB::test_y",
        "tests/test_c.py",
    ]
