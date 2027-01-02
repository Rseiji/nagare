import os

import pytest


@pytest.fixture(autouse=True)
def private_state(tmp_path, monkeypatch):
    """Keep every test away from the real runs and choices of the user."""
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    # The tests with the real Claude Code need the login that is there.
    if not os.environ.get("NAGARE_REAL_AGENT"):
        monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude-config"))
