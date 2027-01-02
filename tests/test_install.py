"""The installation, always in a temporary home folder."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from adapters import claude_code, setup
from adapters.claude_code import ASK_RULES, InstallError, install
from workflows.engine import config, state

ROOT = Path(__file__).parent.parent


@pytest.fixture
def source(tmp_path):
    """A copy of the repository, so a test can change or delete it."""
    copy = tmp_path / "source"
    for name in (
        "adapters",
        "agents",
        "config",
        "hooks",
        "rules",
        "scripts",
        "skills",
        "workflows",
    ):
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


def run(program, *arguments, home):
    keep = {"PATH": os.environ["PATH"], "PYTHONDONTWRITEBYTECODE": "1"}
    python = [sys.executable] if program.suffix == ".py" else []
    return subprocess.run(
        [*python, program, *arguments],
        env={**keep, "HOME": str(home)},
        cwd=home,
        capture_output=True,
        text=True,
        check=False,
    )


def test_it_works_without_the_repository(source, folder):
    home = folder.parent
    home.mkdir()
    done = run(source / "scripts" / "nagare.py", "install", home=home)
    assert done.returncode == 0, done.stderr
    shutil.rmtree(source)
    nagare = home / ".local" / "bin" / "nagare"
    (home / "spec.md").write_text("Say hello.")
    start = ("start", "RSE-1", "--spec", home / "spec.md", "--workflow", "example")
    for arguments in (start, ("run",), ("answer", "rse-1-1", "approve"), ("run",)):
        done = run(nagare, *arguments, home=home)
        assert done.returncode == 0, done.stderr
    assert "rse-1-1: done" in done.stdout
    assert json.loads((home / ".config" / "nagare" / "settings.json").read_text())["board"]
    mine = home / ".config" / "nagare" / "agents.json"
    mine.write_text('{"schemaVersion": 1, "tasks": {"fix": "light"}}')
    shown = run(nagare, "agents", home=home).stdout
    assert ["fix", "-", "light", "haiku", "sonnet", "yours"] in map(str.split, shown.splitlines())
    (home / "x.json").write_text('{"title": "T", "boxes": [{"id": "a", "text": "A"}]}')
    draw = folder / "skills" / "nagare-diagram" / "draw.py"
    assert "x.svg" in run(draw, "x.json", home=home).stdout
    code = "import sys; sys.path.insert(0, sys.argv[1]); "
    code += "from workflows.new_feature import workflow as n; "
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
    # This folder is not the usual one, so its settings are also protected by their path.
    own = f"Edit(/{folder}/settings*.json)"
    settings["permissions"]["ask"] = [
        "A",
        *ASK_RULES,
        own,
        f"Edit(/{config.user_file().parent}/settings*.json)",
    ]
    assert json.loads((folder / "settings.json").read_text()) == settings
    assert (folder / "settings.json").stat().st_mode & 0o777 == 0o600
    assert json.loads((report.backup / "settings.json").read_text())["permissions"]["ask"] == ["A"]
    assert (folder / "skills" / "mine" / "SKILL.md").read_text() == "mine"


def test_the_rules_are_copied_beside_the_ones_of_the_user(source, folder):
    (folder / "rules").mkdir(parents=True)
    (folder / "rules" / "mine.md").write_text("mine")
    install(source, folder, "x")
    assert (folder / "rules" / "nagare-access.md").exists()
    (source / "rules" / "nagare-access.md").unlink()
    assert install(source, folder, "x").removed == ["rules/nagare-access.md"]
    assert (folder / "rules" / "mine.md").read_text() == "mine"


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
    # The tools of the skills go too, but not the program.
    assert not [name for name in found if name.startswith("nagare/") and name.endswith(".py")]
    assert "skills/nagare-diagram/draw.py" in found


# The command, with install and update.


def git(folder, *arguments):
    identity = ["-c", "user.name=t", "-c", "user.email=t@localhost"]
    subprocess.run(["git", "-C", folder, *identity, *arguments], check=True, capture_output=True)


def commit(folder, title):
    git(folder, "add", "-A")
    git(folder, "commit", "-q", "-m", title)


@pytest.fixture
def repository(source, folder, monkeypatch):
    """The source as a repository on GitHub, and a home folder with nothing."""
    git(source, "init", "-q", "-b", "main")
    commit(source, "first version")
    monkeypatch.setenv("HOME", str(folder.parent))
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
    for name in ("CLAUDE_CONFIG_DIR", "XDG_STATE_HOME", "WSL_DISTRO_NAME"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(setup, "ROOT", source)
    monkeypatch.setattr(setup, "REPOSITORY", str(source))
    return source


def test_an_update_brings_what_was_committed(repository, folder, capfd):
    setup.install()
    assert "first version" in capfd.readouterr().out
    (repository / "skills" / "nagare-new").mkdir()
    (repository / "skills" / "nagare-new" / "SKILL.md").write_text("run {{nagare}} now")
    shutil.rmtree(repository / "skills" / "nagare-split")
    commit(repository, "second version")
    (repository / "workflows" / "example.py").write_text("not committed")
    setup.update()
    shown = capfd.readouterr().out
    assert "New since your version" in shown
    assert "Installed" in shown and "second version" in shown
    assert "nagare login" not in shown
    launcher = folder.parent / ".local" / "bin" / "nagare"
    assert (folder / "skills/nagare-new/SKILL.md").read_text() == f"run {launcher} now"
    assert not (folder / "skills" / "nagare-split").exists()
    assert "not committed" not in (folder / "nagare/workflows/example.py").read_text()
    setup.update()
    assert "already up to date" in capfd.readouterr().out


def test_an_update_keeps_the_settings_of_the_user(repository, capfd):
    setup.install()
    shown = capfd.readouterr().out
    assert "created, with the defaults" in shown
    data = config.load()
    assert data["board"]["service"] == "linear"
    data["board"]["states"]["waiting"] = "Mine"
    data["access"]["linear"]["write"] = "ask"
    config.save(data)
    defaults = repository / "config" / "settings.json"
    text = defaults.read_text().replace("In Review", "Review").replace("In Progress", "Doing")
    defaults.write_text(text)
    commit(repository, "other defaults")
    setup.update()
    shown = capfd.readouterr().out
    assert 'board.states.working follows the new default: "Doing"' in shown
    assert 'board.states.waiting stays "Mine"' in shown
    assert "GitHub, Linear are not in use" in shown
    found = json.loads(config.user_file().read_text())
    assert found["board"]["states"] == {"working": "Doing", "waiting": "Mine", "finished": "Done"}
    assert found["access"]["linear"]["write"] == "ask"
    config.user_file().write_text("{")
    before = config.user_file().read_bytes()
    with pytest.raises(config.SettingsError, match="cannot be read"):
        setup.install()
    assert config.user_file().read_bytes() == before


def test_an_update_can_use_a_folder(repository, folder, capfd):
    setup.install()
    (repository / "skills" / "nagare-spec" / "SKILL.md").write_text("trying")
    setup.update(repository)
    assert (folder / "skills/nagare-spec/SKILL.md").read_text() == "trying"
    assert "not committed" in capfd.readouterr().out


def test_an_update_keeps_the_choice_of_windows(repository, folder, tmp_path, monkeypatch):
    far = tmp_path / "windows" / ".claude"
    monkeypatch.setenv("WSL_DISTRO_NAME", "Ubuntu")
    monkeypatch.setattr(setup, "_windows_folder", lambda: far)
    setup.install(windows=True)
    shutil.rmtree(far)
    setup.install()
    launcher = folder.parent / ".local" / "bin" / "nagare"
    text = (far / "skills/nagare-feature/SKILL.md").read_text()
    assert f"`wsl.exe -d Ubuntu -- {launcher} next" in text


def test_a_failed_download_changes_nothing(repository, folder, monkeypatch):
    setup.install()
    before = files(folder)
    monkeypatch.setattr(setup, "REPOSITORY", str(repository / "missing"))
    with pytest.raises(InstallError, match="download failed"):
        setup.update()
    with pytest.raises(InstallError, match="not the Nagare repository"):
        setup.update(folder)
    assert files(folder) == before


def test_a_command_of_another_program_is_not_replaced(repository, folder):
    other = folder.parent / ".local" / "bin" / "nagare"
    other.parent.mkdir(parents=True)
    other.write_text("another program")
    with pytest.raises(InstallError, match="not from Nagare"):
        setup.install()
    assert other.read_text() == "another program"
    assert not folder.exists()


def test_nothing_changes_in_the_middle_of_a_step(repository, folder):
    setup.install()
    run = state.create_run("example", "RSE-1", "spec", "greet")
    with state.open_run(run.id) as busy:
        busy.data["running"] = True
        busy.save()
        for action in (setup.install, setup.update):
            with pytest.raises(InstallError, match="middle of a step"):
                action()
    setup.install()


def test_the_installed_copy_cannot_install_itself(repository, folder):
    setup.install()
    nagare = folder.parent / ".local" / "bin" / "nagare"
    done = run(nagare, "install", home=folder.parent)
    assert done.returncode == 1
    assert "nagare update" in done.stderr


def test_the_rules_have_the_command():
    found = claude_code._rules(ROOT, "/bin/nagare")
    assert b"`/bin/nagare board`" in found["rules/nagare-integrations.md"]
    assert not any(b"{{nagare}}" in content for content in found.values())
