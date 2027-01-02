"""The project a run creates, with the real tools. The first run downloads them."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from workflows.engine import git, sandbox
from workflows.new_feature.python_project import (
    ProjectError,
    PythonProject,
    bad_library,
    to_install,
)


def _isolation_works():
    if not shutil.which("bwrap") or not shutil.which("uv"):
        return False
    probe = ["bwrap", "--unshare-all", "--ro-bind", "/", "/", "true"]
    return subprocess.run(probe, capture_output=True).returncode == 0


real = pytest.mark.skipif(not _isolation_works(), reason="needs bubblewrap and uv")


def test_only_plain_names_can_be_installed(tmp_path):
    for name in ("requests", "ruamel.yaml", "a"):
        assert not bad_library(name)
    for name in ("", "--index-url", "x==1", "git+https://x", "a b", "./x", "x;y"):
        assert bad_library(name)
        with pytest.raises(ProjectError):
            PythonProject().set_up(tmp_path, "app", [name])
    assert list(tmp_path.iterdir()) == []


def test_what_python_already_has_is_not_downloaded():
    assert to_install(["argparse", "Requests", "pytest", "sqlite3"]) == ["requests"]


@pytest.fixture(scope="module")
def ready(tmp_path_factory):
    folder = tmp_path_factory.mktemp("ready") / "project"
    folder.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "work"], cwd=folder, check=True)
    PythonProject().set_up(folder, "My app_", [])
    return folder


@pytest.fixture
def project(ready, tmp_path):
    folder = tmp_path / "project"
    shutil.copytree(ready, folder, symlinks=True, copy_function=os.link)
    (folder / "app.py").write_text("def double(x: int) -> int:\n    return 2 * x\n")
    (folder / "tests").mkdir()
    (folder / "tests/test_app.py").write_text(
        "from app import double\n\n\ndef test_double() -> None:\n    assert double(2) == 4\n"
    )
    return folder


@real
def test_a_good_project_passes_and_nothing_is_left_behind(project):
    (project / "app.py").write_text("def double( x:int )->int: return 2*x\n")
    assert PythonProject().check(project) is None
    assert (project / "app.py").read_text() == "def double(x: int) -> int:\n    return 2 * x\n"
    assert [path.name for path in project.parent.iterdir()] == ["project"]


@real
@pytest.mark.parametrize(
    ("file", "text", "message"),
    [
        ("app.py", "def double(x: int) -> int:\n    return 3 * x\n", "assert 6 == 4"),
        ("app.py", "def double(x: int) -> str:\n    return 2 * x\n", "Incompatible return"),
        ("other.py", "import os\n", "F401"),
        ("app.py", "def double(:\n", "app.py"),
    ],
)
def test_each_kind_of_problem_is_reported(project, file, text, message):
    (project / file).write_text(text)
    assert message in PythonProject().check(project)


@real
def test_the_acceptance_tests_count_and_stay_out_of_the_project(project):
    wrong = {
        "tests/acceptance/test_part_1.py": "def test_criterion_1():\n    assert 0, 'not yet'\n"
    }
    assert "not yet" in PythonProject().check(project, wrong)
    assert not (project / "tests/acceptance").exists()


@real
def test_the_check_of_a_second_part_does_not_count_as_a_change(project, monkeypatch):
    """The tests of the first part are already there, and the check of the agent runs them."""
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "Test")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "test@localhost")
    (project / "tests/acceptance").mkdir()
    (project / "tests/acceptance/test_part_1.py").write_text("def test_criterion_1():\n    pass\n")
    git.commit(project, "feat: part 1")
    nagare = PythonProject()
    assert sandbox.run(nagare.command.split(), project).code == 0
    assert list(project.glob("tests/acceptance/__pycache__/*.pyc"))
    assert git.restore(project, nagare.protected) == []
    assert nagare.check(project) is None


@real
def test_an_agent_cannot_cheat_the_acceptance_tests_with_common_files(project):
    hook = "import pytest\n\n\ndef pytest_runtest_call() -> None:\n    pytest.skip('skipped')\n"
    (project / "conftest.py").write_text(hook)
    (project / "pytest.ini").write_text("[pytest]\naddopts = --collect-only\n")
    (project / "pytest.py").write_text("")
    wrong = {
        "tests/acceptance/test_part_1.py": "def test_criterion_1():\n    assert 0, 'not yet'\n"
    }
    assert "not yet" in PythonProject().check(project, wrong)


@real
def test_a_file_that_would_not_be_committed_does_not_count(project):
    (project / "__pycache__").mkdir()
    (project / "__pycache__/helper.py").write_text("x = 1\n")
    (project / "tests/test_helper.py").write_text(
        "from pathlib import Path\n\n\ndef test_it() -> None:\n"
        "    assert Path('__pycache__/helper.py').exists()\n"
    )
    assert "test_it" in PythonProject().check(project)
    assert "__pycache__/helper.py" not in git.files(project)


@real
def test_the_code_of_an_agent_is_isolated(tmp_path):
    secret = Path.home() / f".nagare-test-{tmp_path.name}"
    secret.write_text("fake")
    script = f"""
import os, pathlib, urllib.request
def attempt(name, action):
    try:
        action()
        print(name, "worked")
    except Exception:
        print(name, "blocked")
attempt("inside", lambda: open("x", "w").close())
attempt("secret", lambda: open({str(secret)!r}).read())
attempt("system", lambda: open("/etc/x", "w"))
attempt("windows", lambda: os.listdir("/mnt/c"))
attempt("network", lambda: urllib.request.urlopen("https://example.com", timeout=5))
print("tokens", [name for name in os.environ if "TOKEN" in name or "KEY" in name])
"""
    try:
        result = sandbox.run(["python3", "-c", script], tmp_path)
    finally:
        secret.unlink()
    assert result.output.splitlines() == [
        "inside worked",
        "secret blocked",
        "system blocked",
        "windows blocked",
        "network blocked",
        "tokens []",
    ]


@real
def test_a_check_that_hangs_is_ended(tmp_path):
    result = sandbox.run(["sleep", "60"], tmp_path, timeout_seconds=1)
    assert (result.code, "was ended" in result.output) == (124, True)
