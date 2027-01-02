"""The workflows only know a board. The settings say which one it is."""

from pathlib import Path

import pytest

from adapters import manifests
from workflows.add_feature.workflow import WORKFLOW as ADD_FEATURE
from workflows.bugfix.workflow import WORKFLOW as BUGFIX
from workflows.engine import board_factory, config, linear
from workflows.engine.board import Provider, Stage
from workflows.engine.config import SettingsError
from workflows.new_feature.workflow import WORKFLOW as NEW_FEATURE

ROOT = Path(__file__).parent.parent


def choose(service):
    data = config.load()
    data["board"]["service"] = service
    data["board"]["states"]["waiting"] = "To review"
    config.save(data)


def test_linear_is_the_default():
    assert board_factory.provider() is linear.PROVIDER


@pytest.mark.parametrize("workflow", [NEW_FEATURE, ADD_FEATURE, BUGFIX])
def test_another_board_only_needs_the_settings(workflow, monkeypatch):
    other = Provider("other", "Other", (("other", "write_card"),), lambda states: states, None)
    monkeypatch.setitem(board_factory.PROVIDERS, "other", other)
    assert ("linear", "UpdateIssue") in workflow.needs()
    choose("other")
    assert board_factory.connect()[Stage.WAITING] == "To review"
    assert ("other", "write_card") in workflow.needs()
    assert "linear" not in {service for service, _ in workflow.needs()}


def test_an_unknown_board_is_refused():
    choose("jira")
    with pytest.raises(SettingsError, match="there is no board 'jira'"):
        board_factory.provider()


def test_every_board_is_complete():
    known = {item.name for item in manifests.load()}
    for name, provider in board_factory.PROVIDERS.items():
        assert name == provider.name
        assert name in known
        assert {service for service, _ in provider.needs} == {name}
    assert set(config.load()["board"]["states"]) == {stage.value for stage in Stage}


def test_no_workflow_and_no_command_knows_the_service():
    files = [ROOT / "scripts" / "nagare.py"]
    for name in ("new_feature", "add_feature", "bugfix"):
        files += (ROOT / "workflows" / name).glob("*.py")
    found = [str(file) for file in files if "linear" in file.read_text().lower()]
    assert found == []
