"""The only file of settings of the user, and how an update changes it."""

import copy
import json

import pytest

from adapters import manifests
from workflows.engine import config
from workflows.engine.config import SettingsError

DEFAULTS = config.read(config.DEFAULTS)


def write(**changes):
    path = config.user_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"schemaVersion": 1, **changes}))


def changed(**values):
    """The defaults with other values, by their place, such as board__service."""
    data = copy.deepcopy(DEFAULTS)
    for name, value in values.items():
        *places, last = name.split("__")
        target = data
        for place in places:
            target = target[place]
        target[last] = value
    return data


def test_what_is_missing_has_the_default():
    assert config.load() == DEFAULTS
    write(board={"states": {"waiting": "Review"}})
    found = config.load()
    assert found["board"]["states"] == {**DEFAULTS["board"]["states"], "waiting": "Review"}
    assert (found["board"]["service"], found["access"]) == ("linear", DEFAULTS["access"])


def test_every_service_has_its_access_in_the_defaults():
    assert set(DEFAULTS["access"]) == {item.name for item in manifests.load()}


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"schemaVersion": 2}, "schemaVersion"),
        ({"bord": {}}, "'bord' does not exist. There is: schemaVersion, board, access, agents"),
        ({"board": "linear"}, "'board' must be an object"),
        ({"board": {"states": {"working": " "}}}, "'board.states.working' is empty"),
        ({"access": {"jira": {}}}, "'access.jira' does not exist"),
        ({"access": {"linear": {"read": "yes"}}}, "'access.linear.read' must be one of"),
        ({"access": {"linear": {"enabled": 1}}}, "'access.linear.enabled' must be true or false"),
        ({"access": {"linear": {"connections": ["a|.*"]}}}, "'access.linear.connections' has"),
        ({"access": {"linear": {"connections": [1]}}}, "'access.linear.connections' has"),
        ({"limits": {"corrections": 1.5}}, "'limits.corrections' must be a whole number"),
        ({"limits": {"corrections": -1}}, "'limits.corrections' must be 0 or more"),
        ({"git": {"featureBranch": "no"}}, "'git.featureBranch' must be true or false"),
        ({"limits": {"parts": 0}}, "'limits.parts' must be 1 or more"),
        ({"limits": {"budgetUsd": 0}}, "'limits.budgetUsd' must be more than 0"),
        ({"limits": {"budgetUsd": float("inf")}}, "'limits.budgetUsd' must be more than 0"),
        ({"limits": {"budgetUsd": True}}, "'limits.budgetUsd' must be a number"),
    ],
)
def test_a_mistake_says_where_it_is(changes, message):
    write(**changes)
    with pytest.raises(SettingsError, match=message):
        config.load()


def test_a_file_that_is_not_json_is_refused():
    write()
    config.user_file().write_text("{")
    with pytest.raises(SettingsError, match="cannot be read as JSON"):
        config.load()


def test_the_first_installation_has_everything():
    assert config.update({}, DEFAULTS, None) == (DEFAULTS, [])


def test_an_update_only_changes_what_the_user_did_not():
    before = changed(board__states__working="Doing", board__states__waiting="Review")
    mine = copy.deepcopy(before)
    mine["board"]["states"]["waiting"] = "Mine"
    found, notes = config.update(before, DEFAULTS, mine)
    assert found == changed(board__states__waiting="Mine")
    assert notes == [
        'board.states.working follows the new default: "In Progress"',
        'board.states.waiting stays "Mine". The default is now "In Review"',
    ]
    assert config.update(DEFAULTS, DEFAULTS, found) == (found, [])


def test_an_update_adds_what_is_new_and_removes_what_is_gone():
    before = changed(old=1)
    del before["board"]["states"]
    found, notes = config.update(before, DEFAULTS, before)
    assert found == DEFAULTS
    assert len(notes) == 2
    assert "board.states is new" in notes[0]
    assert "old does not exist anymore" in notes[1]


def test_an_update_never_changes_an_access_rule():
    before = changed(access__linear__write="ask")
    found, notes = config.update(before, DEFAULTS, before)
    assert found == before
    assert notes == ['access.linear.write stays "ask". The default is now "allow"']


def test_without_the_old_defaults_every_choice_stays():
    mine = changed(board__states__working="Doing")
    assert config.update({}, DEFAULTS, mine)[0] == mine


def test_a_name_with_a_mistake_is_not_removed_in_silence():
    with pytest.raises(SettingsError, match="'bord' does not exist"):
        config.update(DEFAULTS, DEFAULTS, changed(bord={}))


def test_an_update_keeps_the_agents_of_the_user():
    mine = changed(tasks__build="careful", agents__careful={"model": "opus", "stronger": None})
    after = changed(agents__light={"model": "new", "stronger": "standard"})
    found, notes = config.update(DEFAULTS, after, mine)
    assert found["agents"]["careful"] == mine["agents"]["careful"]
    assert found["tasks"]["build"] == "careful"
    assert notes == ['agents.light.model follows the new default: "new"']


def test_saving_keeps_what_was_there():
    assert config.save(DEFAULTS) is None
    mine = changed(board__states__waiting="Mine")
    backup = config.save(mine)
    assert config.load() == mine
    assert json.loads(backup.read_text()) == DEFAULTS
