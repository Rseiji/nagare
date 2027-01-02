import pytest


@pytest.fixture(autouse=True)
def private_state(tmp_path, monkeypatch):
    """Keep every test away from the real runs of the user."""
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
