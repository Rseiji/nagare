"""The questions about access, with fake keys, and once in a real terminal."""

import json
import os
import pty
import select
import subprocess
import sys
import time
from pathlib import Path

import pytest

from adapters import claude_hooks, configure, manifests
from adapters.claude_hooks import HooksError
from workflows.engine import config

ROOT = Path(__file__).parent.parent
UP, DOWN, ENTER = b"\x1b[A", b"\x1b[B", b"\r"
MINE = {"theme": "dark", "hooks": {"PreToolUse": [{"matcher": "*", "hooks": []}]}}


@pytest.fixture
def path(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    monkeypatch.setattr(configure, "_in_terminal", lambda: True)
    linear = [item for item in manifests.load() if item.name == "linear"]
    monkeypatch.setattr(manifests, "load", lambda: linear)
    found = {
        "claude_ai_Linear": "https://mcp.linear.app/mcp",
        "Other": "https://mcp.other.com/mcp",
        "Trick": "https://mcp.linear.app.other.com/mcp",
    }
    monkeypatch.setattr(configure, "connections", lambda: found)
    return tmp_path / "claude" / "settings.json"


@pytest.fixture
def answer(monkeypatch):
    def prepare(*keys, names=""):
        left = iter(keys)
        monkeypatch.setattr(configure, "read_key", lambda: next(left))
        texts = iter(names.split("|"))
        monkeypatch.setattr("builtins.input", lambda question: next(texts))

    return prepare


def choice(path):
    return claude_hooks.read(claude_hooks.load(path))["linear"]


def test_enter_accepts_what_nagare_suggests(path, answer, capsys):
    answer(*[ENTER] * 6)
    configure.run()
    assert choice(path).groups == {"read": "allow", "write": "allow", "delete": "deny"}
    assert choice(path).connections == ("claude_ai_Linear",)
    shown = capsys.readouterr().out
    assert "Deleting and merging: block" in shown
    answer(*[ENTER] * 5)
    configure.run()
    assert "Nothing changed" in capsys.readouterr().out


def test_the_choices_change_and_the_rest_stays(path, answer, capsys):
    path.parent.mkdir()
    path.write_text(json.dumps(MINE))
    path.chmod(0o600)
    keys = (ENTER, ENTER, DOWN, ENTER, UP, ENTER, ENTER, ENTER)
    answer(*keys, names="not.a.name|abc-123 claude_ai_Linear")
    configure.run()
    assert choice(path).groups == {"read": "allow", "write": "ask", "delete": "ask"}
    assert config.choices(config.load())["linear"] == choice(path)
    assert choice(path).connections == ("abc-123", "claude_ai_Linear")
    saved = json.loads(path.read_text())
    assert saved["theme"] == "dark"
    assert saved["hooks"]["PreToolUse"][0] == MINE["hooks"]["PreToolUse"][0]
    [backup] = path.parent.glob("nagare/backups/*/settings.json")
    assert json.loads(backup.read_text()) == MINE
    assert backup.stat().st_mode & 0o777 == path.stat().st_mode & 0o777 == 0o600
    assert str(backup) in capsys.readouterr().out


def test_the_chat_can_be_closed(path, answer, capsys):
    answer(*[ENTER] * 4, DOWN, ENTER, ENTER)
    configure.run()
    assert choice(path).only_nagare is True
    assert "curl and wget to linear.app" in capsys.readouterr().out
    answer(*[ENTER] * 5)
    configure.run()
    assert "Nothing changed" in capsys.readouterr().out


def test_a_service_can_be_off(path, answer):
    answer(DOWN, ENTER, ENTER)
    configure.run()
    assert choice(path).enabled is False


@pytest.mark.parametrize("keys", [(b"q",), (ENTER, b"\x03"), (ENTER,) * 5 + (DOWN, ENTER)])
def test_leaving_saves_nothing(path, answer, capsys, keys):
    answer(*keys)
    configure.run()
    assert "Nothing was saved" in capsys.readouterr().out
    assert not path.exists()
    assert not config.user_file().exists()


def test_a_change_in_the_middle_is_not_lost(path, answer, monkeypatch):
    path.parent.mkdir()
    path.write_text("{}")
    answer(*[ENTER] * 6)

    def other_program(question):
        path.write_text('{"theme": "light"}')
        return ""

    monkeypatch.setattr("builtins.input", other_program)
    with pytest.raises(HooksError, match="changed"):
        configure.run()
    assert json.loads(path.read_text()) == {"theme": "light"}


def test_the_connections_come_from_claude(tmp_path, monkeypatch):
    fake = tmp_path / "claude"
    fake.write_text(
        "#!/bin/sh\necho 'Checking MCP server health…'\necho\n"
        "echo 'claude.ai Linear: https://mcp.linear.app/mcp - ✔ Connected'\n"
        "echo 'local: python3 server.py - ✔ Connected'\n"
    )
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path), prepend=os.pathsep)
    assert configure.connections() == {"claude_ai_Linear": "https://mcp.linear.app/mcp"}
    monkeypatch.setenv("PATH", "")
    assert configure.connections() == {}


def command(tmp_path):
    # Without `claude` in the PATH, nothing of this machine is read.
    environment = {
        "PATH": "/nowhere",
        "HOME": str(tmp_path),
        "TERM": "xterm",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    return [sys.executable, str(ROOT / "scripts" / "nagare.py"), "configure"], environment


def test_an_agent_cannot_answer(tmp_path):
    line, environment = command(tmp_path)
    done = subprocess.run(
        line, env=environment, input="\r" * 9, capture_output=True, text=True, check=False
    )
    assert done.returncode == 1
    assert "needs a terminal" in done.stderr


def test_in_a_real_terminal(tmp_path):
    line, environment = command(tmp_path)
    ours, theirs = pty.openpty()
    program = subprocess.Popen(
        line, env=environment, stdin=theirs, stdout=theirs, stderr=theirs, start_new_session=True
    )
    os.close(theirs)
    shown = b""

    def wait_for(text):
        nonlocal shown
        limit = time.monotonic() + 15
        while text not in shown:
            ready = select.select([ours], [], [], max(0, limit - time.monotonic()))[0]
            assert ready, shown.decode()
            shown += os.read(ours, 4096)
        shown = b""

    try:
        # GitHub comes first. Enter keeps what Nagare suggests.
        wait_for(b"block everything\r\n")
        os.write(ours, ENTER)
        for _ in range(3):
            wait_for(b"Block")
            os.write(ours, ENTER)
        wait_for(b"or Enter: ")
        os.write(ours, ENTER)
        wait_for(b"every project\r\n")
        os.write(ours, ENTER)
        wait_for(b"block everything\r\n")
        os.write(ours, ENTER)
        wait_for(b"  Block\r\n")
        os.write(ours, DOWN)
        wait_for(b"  Block\r\n")
        os.write(ours, ENTER)
        for _ in range(2):
            wait_for(b"Block")
            os.write(ours, ENTER)
        wait_for(b"or Enter: ")
        os.write(ours, b"linear\r")
        wait_for(b"every project\r\n")
        os.write(ours, ENTER)
        wait_for(b"Cancel\r\n")
        os.write(ours, ENTER)
        wait_for(b"Saved in")
        assert program.wait(timeout=15) == 0
    finally:
        program.kill()
        program.wait()
        os.close(ours)
    saved = json.loads((tmp_path / ".config" / "nagare" / "settings.json").read_text())
    assert saved["access"]["linear"]["read"] == "ask"
    found = choice(tmp_path / ".claude" / "settings.json")
    assert found.groups == {"read": "ask", "write": "allow", "delete": "deny"}
    assert found.connections == ("linear",)
