import json

import pytest

from workflows.engine import state
from workflows.engine.state import StateError, create_run, list_runs, load_run, open_run


def make(card="RSE-1", spec="a spec"):
    return create_run("example", card, spec, "first")


def test_a_run_is_private_and_can_be_read_back():
    run = make()
    assert run.id == "rse-1-1"
    assert load_run(run.id).data == run.data
    assert run.spec == "a spec"
    assert run.path.stat().st_mode & 0o077 == 0


@pytest.mark.parametrize("card", ["../RSE-1", "RSE", "RSE-1/x", "", "RSE-1\n"])
def test_a_card_code_cannot_be_a_path(card):
    with pytest.raises(StateError, match="not a card code"):
        make(card)


@pytest.mark.parametrize("run_id", ["../../etc", ".lock", "rse-9-1", ""])
def test_an_unknown_run_is_refused(run_id):
    with pytest.raises(StateError, match="no run called"):
        load_run(run_id)


def test_an_empty_spec_is_refused():
    with pytest.raises(StateError, match="empty"):
        make(spec="  \n")


def test_a_card_has_one_unfinished_run_at_a_time():
    run = make()
    with pytest.raises(StateError, match="unfinished run: rse-1-1"):
        make()
    run.data["status"] = "done"
    run.save()
    assert make().id == "rse-1-2"


def test_a_crash_while_creating_leaves_no_run(monkeypatch):
    def crash(self):
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(state.Run, "save", crash)
        with pytest.raises(KeyboardInterrupt):
            make()
    assert list_runs() == []
    assert make().id == "rse-1-1"


def test_a_crash_while_saving_keeps_the_previous_state(monkeypatch):
    run = make()
    run.data["step"] = "second"

    def crash(*_):
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(state.os, "replace", crash)
        with pytest.raises(KeyboardInterrupt):
            run.save()
    assert load_run(run.id).data["step"] == "first"


def test_two_commands_cannot_change_the_same_run():
    run = make()
    with open_run(run.id):
        assert state.is_locked(run)
        with pytest.raises(StateError, match="already working"), open_run(run.id):
            pass
    assert not state.is_locked(run)


@pytest.mark.parametrize("content", ["{", "[]", json.dumps({"schema": 99})])
def test_a_state_that_cannot_be_trusted_is_refused(content):
    run = make()
    (run.path / "state.json").write_text(content)
    with pytest.raises(StateError):
        load_run(run.id)
