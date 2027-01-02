"""The loop between the author of a document and its reviewer, with fake agents."""

import re
from pathlib import Path

import pytest

from benchmarks.fakes import FakeBoard, FakeGitHub
from scripts import nagare
from tests.test_add_feature import ExistingSession
from tests.test_bugfix import REPORT, BugSession, reproduces
from tests.test_new_feature import (
    OFF_SCRIPT,
    PARTS,
    PROPOSAL,
    SPEC,
    SPLIT,
    Session,
    both_parts,
    identity,  # noqa: F401
    writes,
    writes_tests,
)
from workflows.add_feature import workflow as add_feature
from workflows.bugfix import workflow as bugfix
from workflows.engine import review, roster
from workflows.engine.agent import AgentReply, FakeAgent, Usage
from workflows.engine.config import SettingsError
from workflows.engine.flow import FlowError, advance
from workflows.engine.state import load_run
from workflows.new_feature import workflow as new_feature

ROOT = Path(__file__).parent.parent


def problem(severity, title="It is not clear"):
    return {
        "severity": severity,
        "title": title,
        "place": "Criterion 2",
        "quote": "",
        "reason": "Two people would do it in two ways.",
        "situation": "An empty file.",
    }


def found(*severities):
    """What the reviewer answers. The title has the severity, to find it later."""
    problems = [problem(name, f"A {name} thing") for name in severities]
    return AgentReply("done", "ok", {"problems": problems}, Usage(cost_usd=0.1))


CLEAN = found()
GRAVE = found("grave")
ANSWER = {"problem": 1, "answer": "corrected", "reason": "Now it says what happens."}


def design(answer=None, **changes):
    data = {**PROPOSAL, **changes}
    return AgentReply("done", "ok", data if answer is None else {**data, "answers": [answer]})


def split(answer=None):
    data = {"parts": [dict(part) for part in PARTS]}
    return AgentReply("done", "ok", data if answer is None else {**data, "answers": [answer]})


def record(session, name):
    return load_run(session.id).data["documents"][name]


def events(session, name):
    return [item for item in load_run(session.id).data["history"] if item["event"] == name]


@pytest.fixture
def start():
    def create(*reviews, replies=()):
        session = Session(FakeBoard(), *replies)
        session.reviews = list(reviews)
        session.run()
        return session

    return create


def send(session, text=SPEC, answers="1. corrected: done", model=None):
    review.revise(load_run(session.id), text, answers, model)
    return session.run()


# The spec, which the chat corrects.


def test_the_spec_is_verified_before_the_user_reads_it(start):
    session = start(found("warning"))
    data = load_run(session.id).data
    assert (data["status"], data["step"]) == ("waiting", "approve-spec")
    assert "A warning thing" in data["question"]["text"]
    (request,) = session.reviewed
    assert (request.can_edit, request.model) == (False, "sonnet")
    assert "Quero contar palavras." in request.prompt
    assert SPEC.strip() in request.prompt
    (call,) = data["calls"]
    assert (call["step"], call["task"], call["cost_usd"]) == ("verify-spec", "verify", 0.1)


def test_a_grave_problem_waits_for_the_chat_and_goes_to_another_call(start):
    session = start(GRAVE, CLEAN)
    data = load_run(session.id).data
    assert (data["status"], data["step"]) == ("waiting", "verify-spec")
    assert list(data["question"]["options"]) == ["stop"]
    assert "nagare revise rse-1-1" in data["question"]["text"]
    better = SPEC.replace("mostra 2", "mostra o número 2")
    assert send(session, better)["step"] == "approve-spec"
    assert load_run(session.id).spec == better
    again = session.reviewed[1].prompt
    for expected in ("A grave thing", "1. corrected: done", "already corrected it", better.strip()):
        assert expected in again
    assert (record(session, "spec")["used"], record(session, "spec")["stops"]) == (1, 0)


def test_after_two_corrections_only_the_user_can_accept_it(start):
    session = start(GRAVE, GRAVE, GRAVE)
    send(session)
    data = send(session)
    assert list(data["question"]["options"]) == ["correct", "proceed", "stop"]
    with pytest.raises(FlowError, match="user has to answer"):
        send(session)
    assert session.answer("proceed", "é raro")["step"] == "approve-spec"
    assert len(session.reviewed) == 3
    (decision,) = record(session, "spec")["decisions"]
    assert (decision["kind"], decision["about"]) == ("accepted", ["A grave thing"])
    session.answer("approve")
    card = session.board.saved.description
    assert "Accepted as it is in the spec: A grave thing (note of the user: é raro)" in card
    # Who designs and who reads the design know it too.
    assert "Accepted as it is" in session.requests[0].prompt
    assert "Accepted as it is" in session.reviewed[3].prompt


def test_the_user_can_give_one_more_correction(start):
    session = start(GRAVE, GRAVE, GRAVE, GRAVE, CLEAN)
    send(session)
    send(session)
    data = session.answer("correct", "tira o critério 2")
    assert list(data["question"]["options"]) == ["stop"]
    assert "tira o critério 2" in data["question"]["text"]
    assert len(session.reviewed) == 3
    assert list(send(session)["question"]["options"]) == ["correct", "proceed", "stop"]
    session.answer("correct")
    assert send(session)["step"] == "approve-spec"


def test_a_decision_uses_no_correction_and_stops_at_most_twice(start):
    both = found("user_decision", "grave")
    session = start(both, both, both, both, both)
    assert "YOUR DECISION" in load_run(session.id).data["question"]["text"]
    answers = "1. corrected: one\n2. corrected: two"
    for expected in ((1, 0), (2, 0), (2, 1), (2, 2)):
        data = send(session, answers=answers)
        assert (record(session, "spec")["stops"], record(session, "spec")["used"]) == expected
    assert "proceed" in data["question"]["options"]


def test_the_run_can_end_at_the_verification(start):
    session = start(GRAVE)
    assert session.answer("stop")["status"] == "stopped"
    assert session.board.states == []


@pytest.mark.parametrize(
    ("answers", "message"),
    [
        ("", "no answer: \\[1\\]"),
        ("1. corrected", "not an answer"),
        ("1. disagree:", "not an answer"),
        ("1. corrected: a\n1. corrected: b", "two answers"),
        ("1. corrected: a\n7. corrected: b", "no problem with these numbers: \\[7\\]"),
    ],
)
def test_each_problem_needs_an_answer(start, answers, message):
    session = start(GRAVE)
    with pytest.raises(FlowError, match=message):
        send(session, answers=answers)
    assert load_run(session.id).data["status"] == "waiting"


def test_a_new_version_is_only_accepted_while_it_is_expected(start):
    session = start(CLEAN)
    with pytest.raises(FlowError, match="not waiting for a new version"):
        send(session)


def test_the_author_of_the_spec_chooses_the_reviewer(start):
    session = start(GRAVE, CLEAN)
    send(session, model="claude-sonnet-5-6")
    assert [request.model for request in session.reviewed] == ["sonnet", "opus"]
    assert load_run(session.id).data["author_model"] == "claude-sonnet-5-6"


# The design and the split, which an agent corrects.


def test_the_design_goes_back_to_its_author_with_the_last_version(start):
    replies = [design(), design(ANSWER, reason="Smaller."), design(ANSWER)]
    session = start(CLEAN, GRAVE, GRAVE, CLEAN, replies=replies)
    data = session.answer("approve")
    assert data["step"] == "choose-design"
    first, second, third = session.requests
    assert "# The version to correct" not in first.prompt
    assert "answers" not in first.data_schema["properties"]
    for expected in ("# The version to correct", "## Option 2: Two files", "A grave thing"):
        assert expected in second.prompt
    assert "answers" in second.data_schema["required"]
    assert "Smaller." in third.prompt
    assert [request.correction for request in session.requests] == [0, 1, 2]
    # Opus wrote it, so another model reads it.
    assert {request.model for request in session.reviewed[1:]} == {"sonnet"}
    assert "Now it says what happens." in session.reviewed[2].prompt
    assert "answers" not in data["results"]["design"]
    assert data["results"]["design"]["reason"] == "Less code."
    assert len(events(session, "returned")) == 2
    assert events(session, "failed") == events(session, "redone") == []


def test_the_second_correction_goes_to_the_stronger_agent(start, monkeypatch):
    table = roster.load()
    monkeypatch.setitem(table._tasks, ("design", None), "light")
    monkeypatch.setattr("workflows.engine.flow.load", lambda: table)
    replies = [design(), design(ANSWER), design(ANSWER)]
    session = start(CLEAN, GRAVE, GRAVE, CLEAN, replies=replies)
    session.answer("approve")
    assert [request.model for request in session.requests] == ["haiku", "haiku", "sonnet"]
    # The reviewer changes with who wrote the last version.
    assert [request.model for request in session.reviewed[1:]] == ["sonnet", "sonnet", "opus"]


def test_an_author_who_does_not_answer_corrects_the_format_first(start):
    replies = [design(), design(), design({**ANSWER, "answer": "disagree"})]
    session = start(CLEAN, GRAVE, CLEAN, replies=replies)
    assert session.answer("approve")["step"] == "choose-design"
    last = session.requests[-1]
    assert "no answer: [1]" in last.feedback
    # The error of the format does not hide what the reviewer said.
    assert "A grave thing" in last.prompt
    assert "1. disagree: Now it says" in session.reviewed[-1].prompt
    assert record(session, "design")["used"] == 1


def test_the_user_accepts_a_design_with_problems_only_after_the_corrections(start):
    replies = [design(), design(ANSWER), design(ANSWER)]
    session = start(CLEAN, GRAVE, GRAVE, GRAVE, replies=replies)
    data = session.answer("approve")
    assert (data["status"], data["step"]) == ("waiting", "verify-design")
    assert list(data["question"]["options"]) == ["correct", "proceed", "stop"]
    assert session.board.saved.state == "waiting"
    data = session.answer("proceed")
    assert data["step"] == "choose-design"
    assert "A grave thing" in data["question"]["text"]
    assert session.answer("1")["step"] == "create-repository"
    assert "Accepted as it is in the design" in session.board.saved.description


def test_the_decision_of_the_user_goes_to_the_author_the_reviewer_and_the_card(start):
    choice = found("user_decision", "user_decision")
    answers = {**PROPOSAL, "answers": [ANSWER, {**ANSWER, "problem": 2}]}
    replies = [design(), AgentReply("done", "ok", answers)]
    session = start(CLEAN, choice, CLEAN, replies=replies)
    data = session.answer("approve")
    assert list(data["question"]["options"]) == ["decide", "stop"]
    assert data["question"]["text"].count("A user_decision thing") == 2
    # Without the note there is no answer, and nobody is paid to ask again.
    assert session.answer("decide")["step"] == "verify-design"
    assert len(session.reviewed) == 2
    assert session.answer("decide", "sem limite")["step"] == "choose-design"
    assert "the user answered: sem limite" in session.requests[-1].prompt
    assert "the user answered: sem limite" in session.reviewed[-1].prompt
    assert session.requests[-1].correction == 0
    session.answer("1")
    assert "the user answered: sem limite" in session.board.saved.description


def test_other_designs_start_the_count_again(start):
    replies = [design(), design(ANSWER), design()]
    session = start(CLEAN, GRAVE, CLEAN, CLEAN, replies=replies)
    session.answer("approve")
    assert session.answer("redo", "sem classes")["step"] == "choose-design"
    assert record(session, "design")["used"] == 0
    assert "# The version to correct" not in session.requests[-1].prompt
    assert "The user asked: sem classes" in session.reviewed[-1].prompt


def test_the_same_text_is_not_paid_twice_after_a_crash(start, monkeypatch):
    session = start(CLEAN, found("warning"))
    with monkeypatch.context() as broken:
        broken.setattr(review, "_next", lambda *_: 1 / 0)
        data = session.answer("approve")
        assert (data["status"], data["step"]) == ("error", "verify-design")
    advance(load_run(session.id), session.workflow, FakeAgent(session._reply))
    assert session.run()["step"] == "choose-design"
    assert len(session.reviewed) == 2


def test_a_reviewer_that_gives_up_approves_nothing(start):
    session = start(AgentReply("stuck", "I cannot read it."), CLEAN)
    data = load_run(session.id).data
    assert (data["status"], data["step"]) == ("error", "verify-spec")
    advance(load_run(session.id), session.workflow, FakeAgent(session._reply))
    assert session.run()["step"] == "approve-spec"


@pytest.fixture
def at_the_split(tmp_path):
    def create(*reviews, replies):
        session = Session(FakeBoard(), design(), writes(), *replies, github=FakeGitHub(tmp_path))
        session.reviews = [CLEAN, CLEAN, *reviews]
        session.last_step = None
        session.run()
        session.answer("approve")
        session.answer("1")
        return session

    return create


def test_the_split_is_corrected_before_it_becomes_cards(at_the_split):
    session = at_the_split(
        GRAVE, found("user_decision"), replies=[split(), split(ANSWER), split(ANSWER)]
    )
    data = session.merge()
    assert (data["status"], data["step"]) == ("waiting", "verify-split")
    assert len(session.board.cards) == 1
    request = session.reviewed[-1]
    for expected in ("## Part 2: Avisa", "## Chosen design: One file", "**Modules:** `app.py`"):
        assert expected in request.prompt
    session.last_step = "part-1-start"
    assert session.answer("decide", "só texto")["step"] == "part-1-start"
    assert len(session.board.cards) == 3
    assert "the user answered: só texto" in session.board.saved.description


# The lock.


@pytest.mark.parametrize("name", ["spec", "design", "split"])
def test_nothing_is_created_from_a_text_that_was_not_verified(at_the_split, name):
    session = at_the_split(replies=[split()])
    session.last_step = "publish-parts"
    session.merge()
    run = load_run(session.id)
    if name == "spec":
        run.write_spec(SPEC.replace("mostra 2", "mostra 3"))
    elif name == "design":
        run.data["results"]["design"]["reason"] = "Another one."
    else:
        run.data["results"]["split"]["parts"][0]["description"] = "Something else."
    run.save()
    session.last_step = None
    data = session.run()
    assert (data["status"], data["step"]) == ("error", "publish-parts")
    assert f"The {name} in use is not the one that was verified" in data["message"]
    assert len(session.board.cards) == 1


def test_the_chosen_design_has_to_be_one_of_the_two(start):
    session = start()
    session.answer("approve")
    session.answer("1")
    run = load_run(session.id)
    run.data["results"]["choose-design"]["name"] = "Three files"
    run.save()
    session.last_step = None
    assert "not one of the two" in session.run()["message"]


def test_a_run_from_before_the_reviewer_ends_the_old_way(start, tmp_path):
    session = Session(FakeBoard(), design(), writes(), SPLIT, github=FakeGitHub(tmp_path))
    session.last_step = "verify-spec"
    session.run()
    run = load_run(session.id)
    del run.data["results"]["read-card"]["verify"]
    run.data["step"] = "approve-spec"
    run.save()
    session.last_step = "part-1-tests"
    session.run()
    session.answer("approve")
    session.answer("1")
    assert session.merge()["step"] == "part-1-tests"
    assert session.reviewed == []


# A change that the user accepts while a part is built.


@pytest.fixture
def with_a_change(at_the_split):
    def create(*reviews):
        session = at_the_split(CLEAN, *reviews, replies=[split(), writes_tests(1), OFF_SCRIPT])
        session.merge()
        session.replies = [writes_tests(1), *both_parts()[1:]]
        return session

    return create


def test_an_accepted_change_is_verified_before_the_card_and_the_tests(with_a_change):
    session = with_a_change(GRAVE, found("warning"))
    before = session.board.saved.description
    data = session.answer("include")
    assert (data["status"], data["step"]) == ("waiting", "part-1-work")
    assert list(data["question"]["options"]) == ["rewrite", "anyway", "drop", "stop"]
    assert session.board.saved.description == before
    request = session.reviewed[-1]
    assert "It needs to read PDF files." in request.prompt
    assert SPEC.strip() in request.prompt
    # Haiku wrote it, and the first reviewer is already another model.
    assert request.model == "sonnet"

    assert session.answer("rewrite")["step"] == "part-1-work"
    assert session.answer("rewrite", "Ler PDF só com texto.")["step"] == "part-1-merge"
    assert "Ler PDF só com texto." in session.reviewed[-1].prompt
    card = session.board.saved.description
    assert "- Ler PDF só com texto." in card
    assert "It needs to read PDF files." not in card
    assert "- Accepted: Ler PDF só com texto." in session.requests[-1].prompt
    assert "A warning thing" in events(session, "redone")[-1]["summary"]
    assert session.merge()["step"] == "part-2-merge"


def test_the_user_can_want_the_change_anyway(with_a_change):
    session = with_a_change(GRAVE)
    session.answer("include")
    assert session.answer("anyway")["step"] == "part-1-merge"
    assert "It needs to read PDF files." in session.board.saved.description
    assert session.merge()["step"] == "part-2-merge"


def test_the_user_can_give_up_the_change(with_a_change):
    session = with_a_change(GRAVE)
    session.replies = [writes("one.py")]
    session.answer("include")
    assert session.answer("drop")["step"] == "part-1-merge"
    assert "It needs to read PDF" not in session.board.saved.description
    assert "- Do not do: It needs to read PDF files." in session.requests[-1].prompt
    assert any("Left out by the user" in body for _, body in session.board.comments.values())


# The other workflows.


def test_the_reviewer_sees_the_project_that_exists(tmp_path):
    session = ExistingSession(tmp_path)
    seen = []

    def look(request):
        seen.append((request.step, (request.workspace / "app.py").is_file()))
        return CLEAN

    session.reviews = [look, look, look]
    session.last_step = "part-1-start"
    session.to_the_parts()
    assert seen == [("verify-spec", True), ("verify-design", True), ("verify-split", True)]


def test_the_report_of_a_bug_is_verified_after_the_study(tmp_path):
    session = BugSession(tmp_path, reproduces())
    session.reviews = [GRAVE, GRAVE, GRAVE]
    data = session.run()
    assert (data["status"], data["step"]) == ("waiting", "verify-spec")
    assert "the report of a bug" in session.reviewed[0].prompt
    send(session, REPORT)
    send(session, REPORT)
    session.answer("proceed")
    assert session.answer("approve")["step"] == "confirm-bug"
    assert "Accepted as it is in the spec: A grave thing" in session.requests[-1].prompt


def test_every_possible_author_needs_a_reviewer():
    table = roster.load()
    table.refuse_without_reviewer(new_feature.AUTHORS, "claude-opus-5-6")
    strong = roster.Member("reviewer", "opus", None)
    table._agents["reviewer"] = strong
    table.refuse_without_reviewer((), "sonnet")
    for tasks, author in ((new_feature.AUTHORS, None), ((), "opus")):
        with pytest.raises(SettingsError, match="every reviewer uses the same model"):
            table.refuse_without_reviewer(tasks, author)


@pytest.mark.parametrize("workflow", [new_feature, add_feature, bugfix])
def test_the_readme_shows_every_verification(workflow):
    steps = workflow.WORKFLOW.steps({"split": {"parts": [{"title": "One"}]}})
    text = (ROOT / Path(workflow.__file__).parent / "README.md").read_text(encoding="utf-8")
    titles = {re.split(r" *\| *", line)[1] for line in text.splitlines() if line.startswith("| ")}
    shown = [step.title for step in steps if step.name.startswith("verify-")]
    assert shown
    assert set(shown) <= titles


def test_the_command_starts_and_revises(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(nagare.gate, "refuse_blocked", lambda needs: None)
    workflow = new_feature.build(FakeBoard, None, None)
    reviews = [GRAVE, CLEAN]
    monkeypatch.setitem(
        nagare.WORKFLOWS, "new-feature", (workflow, FakeAgent(lambda _: reviews.pop(0)))
    )
    file, answers = tmp_path / "spec.md", tmp_path / "answers.txt"
    file.write_text(SPEC)
    answers.write_text("1. corrected: done")
    begin = ["start", "RSE-1", "--spec", str(file), "--workflow", "new-feature"]
    assert nagare.main([*begin, "--repository", "contador"]) == 0
    assert nagare.NO_AUTHOR in capsys.readouterr().out
    assert nagare.main(["run"]) == 0
    assert "nagare revise rse-1-1 --spec" in capsys.readouterr().out

    send_it = ["revise", "rse-1-1", "--spec", str(file), "--answers", str(answers)]
    file.write_text("# Nothing else")
    assert nagare.main(send_it) == 1
    assert "The spec is not ready" in capsys.readouterr().err
    file.write_text(SPEC)
    assert nagare.main([*send_it, "--author-model", "opus"]) == 0
    assert nagare.NO_AUTHOR not in capsys.readouterr().out
    assert nagare.main(["run"]) == 0
    assert "Do you approve this spec" in capsys.readouterr().out
