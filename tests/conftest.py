import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "nagare.py"


@pytest.fixture(autouse=True)
def private_state(tmp_path, monkeypatch):
    """Keep every test away from the real runs and choices of the user."""
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    # The tests with the real Claude Code need the login that is there.
    if not os.environ.get("NAGARE_REAL_AGENT"):
        monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude-config"))


@pytest.fixture
def nagare(tmp_path):
    """Run the command as the user does."""
    (tmp_path / "spec.md").write_text("Say hello.")

    def call(*arguments):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *arguments],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            check=False,
        )

    return call
