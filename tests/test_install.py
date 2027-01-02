"""The installation, always in a temporary home folder."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from adapters.claude_code import ASK_RULES, InstallError, install

ROOT = Path(__file__).parent.parent


@pytest.fixture
def source(tmp_path):
    """A copy of the repository, so a test can change or delete it."""
    copy = tmp_path / "source"
    for name in ("adapters", "scripts", "skills", "workflows"):
        shutil.copytree(ROOT / name, copy / name, ignore=shutil.ignore_patterns("__pycache__"))
    return copy


@pytest.fixture
def folder(tmp_path):
    return tmp_path / "home" / ".claude"


def files(folder):
    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in folder.rglob("*")
        if path.is_file()
    }


def run(script, *arguments, home):
    keep = {"PATH": os.environ["PATH"], "PYTHONDONTWRITEBYTECODE": "1"}
    return subprocess.run(
        [sys.executable, script, *arguments],
        env={**keep, "HOME": str(home)},
        cwd=home,
        capture_output=True,
        text=True,
        check=False,
    )


def test_it_works_without_the_repository(source, folder):
    home = folder.parent
    home.mkdir()
    done = run(source / "scripts" / "install.py", home=home)
    assert done.returncode == 0, done.stderr
    shutil.rmtree(source)
    script = folder / "nagare" / "scripts" / "nagare.py"
    (home / "spec.md").write_text("Say hello.")
    start = ("start", "RSE-1", "--spec", home / "spec.md", "--workflow", "example")
    for arguments in (start, ("run",), ("answer", "rse-1-1", "approve"), ("run",)):
        done = run(script, *arguments, home=home)
        assert done.returncode == 0, done.stderr
    assert "rse-1-1: done" in done.stdout
    code = "import sys; sys.path.insert(0, sys.argv[1]); from workflows import new_feature as n; "
    code += "[print(len(n.skill(name))) for name in sys.argv[2:]]"
    names = ["nagare-design", "nagare-base", "nagare-split", "nagare-acceptance"]
    done = subprocess.run(
        [sys.executable, "-I", "-c", code, folder / "nagare", *names, "nagare-implement"],
        cwd=home,
        capture_output=True,
        text=True,
        check=True,
    )
    assert len(done.stdout.split()) == 5


def test_nothing_installed_mentions_the_repository(source, folder):
    install(source, folder, "the-command")
    for name, content in files(folder).items():
        assert str(source).encode() not in content, name
        assert str(ROOT).encode() not in content, name
        if name.endswith(".md"):
            assert b"{{" not in content, name
            assert b"scripts/nagare.py" not in content, name
    assert b"the-command next" in files(folder)["skills/nagare-feature/SKILL.md"]


def test_what_the_user_has_stays(source, folder):
    (folder / "skills" / "mine").mkdir(parents=True)
    (folder / "skills" / "mine" / "SKILL.md").write_text("mine")
    settings = {"theme": "dark", "hooks": {"Stop": []}, "permissions": {"ask": ["A"], "deny": []}}
    (folder / "settings.json").write_text(json.dumps(settings))
    (folder / "settings.json").chmod(0o600)
    report = install(source, folder, "x")
    settings["permissions"]["ask"] = ["A", *ASK_RULES]
    assert json.loads((folder / "settings.json").read_text()) == settings
    assert (folder / "settings.json").stat().st_mode & 0o777 == 0o600
    assert json.loads((report.backup / "settings.json").read_text())["permissions"]["ask"] == ["A"]
    assert (folder / "skills" / "mine" / "SKILL.md").read_text() == "mine"


def test_installing_again_changes_nothing(source, folder):
    install(source, folder, "x")
    before = files(folder)
    report = install(source, folder, "x")
    assert (report.written, report.removed, report.backup) == ([], [], None)
    assert files(folder) == before


def test_an_update_replaces_and_removes_only_what_is_ours(source, folder):
    install(source, folder, "x")
    (folder / "skills" / "nagare-mine").mkdir()
    (folder / "skills" / "nagare-mine" / "SKILL.md").write_text("mine")
    shutil.rmtree(source / "skills" / "nagare-split")
    (source / "workflows" / "example.py").write_text("new")
    report = install(source, folder, "x")
    assert report.written == ["nagare/workflows/example.py"]
    assert set(report.removed) == {
        "skills/nagare-split/LICENSE-pstack",
        "skills/nagare-split/SKILL.md",
    }
    assert report.backup is None
    assert not (folder / "skills" / "nagare-split").exists()
    assert (folder / "skills" / "nagare-mine" / "SKILL.md").read_text() == "mine"


def test_what_the_user_changed_goes_to_a_backup(source, folder):
    install(source, folder, "x")
    skill = folder / "skills" / "nagare-spec" / "SKILL.md"
    skill.write_text("my version")
    report = install(source, folder, "x")
    assert skill.read_text() != "my version"
    assert (report.backup / "skills/nagare-spec/SKILL.md").read_text() == "my version"


@pytest.mark.parametrize("text", ["{", "[]", '{"permissions": []}', '{"permissions": {"ask": 1}}'])
def test_settings_that_cannot_be_read_stop_everything(source, folder, text):
    folder.mkdir(parents=True)
    (folder / "settings.json").write_text(text)
    with pytest.raises(InstallError, match=r"settings\.json"):
        install(source, folder, "x")
    assert files(folder) == {"settings.json": text.encode()}


def test_a_link_is_not_followed(source, folder, tmp_path):
    (tmp_path / "other").mkdir()
    (folder / "skills").mkdir(parents=True)
    (folder / "skills" / "nagare-spec").symlink_to(tmp_path / "other")
    with pytest.raises(InstallError, match="is a link"):
        install(source, folder, "x")
    assert list((tmp_path / "other").iterdir()) == []


def test_a_record_cannot_reach_other_files(source, folder):
    install(source, folder, "x")
    record = folder / "nagare" / "installed.json"
    names = ["settings.json", "skills/mine/SKILL.md", "nagare/../../secret"]
    record.write_text(json.dumps({**json.loads(record.read_text()), **dict.fromkeys(names, "")}))
    (folder.parent / "secret").write_text("secret")
    assert install(source, folder, "x").removed == []
    assert (folder.parent / "secret").exists()
    assert (folder / "settings.json").exists()


def test_another_chat_can_use_the_program_of_this_machine(source, folder):
    install(source, folder, "wsl.exe -- the-command", program=False)
    found = files(folder)
    assert b"wsl.exe -- the-command next" in found["skills/nagare-feature/SKILL.md"]
    assert not [name for name in found if name.endswith(".py")]
