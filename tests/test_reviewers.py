"""The measure of the reviewers, with a fake agent."""

import json

import pytest

from benchmarks import reviewers
from scripts import nagare
from workflows.engine import state, verify
from workflows.engine.agent import AgentError, AgentReply, FakeAgent, Usage
from workflows.new_feature import spec

CASES = reviewers.cases()


def answer(severity="grave", cost=0.01):
    item = {"severity": severity, "title": "T", "place": "P", "quote": ""}
    problems = [{**item, "reason": "R", "situation": "S"}]
    return AgentReply("done", "ok", {"problems": problems}, Usage(cost_usd=cost))


@pytest.fixture
def run(monkeypatch, capsys):
    def call(reply, *arguments):
        monkeypatch.setattr(nagare, "ClaudeAgent", lambda: FakeAgent(reply))
        code = nagare.main(["benchmark", "--documents", *arguments])
        shown = capsys.readouterr()
        return code, shown.out + shown.err

    return call


def saved():
    [path] = (state.runs_dir().parent / "reviewers").glob("*/answers.json")
    return json.loads(path.read_text(encoding="utf-8"))


def test_there_are_five_cases_of_each_type_or_so():
    kinds = [case.about["kind"] for case in CASES]
    assert len(CASES) == 20
    assert {kind: kinds.count(kind) for kind in kinds} == {
        "spec": 6,
        "bug-report": 4,
        "design": 5,
        "split": 5,
    }


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.name)
def test_a_case_is_complete(case):
    about = case.about
    assert about["kind"] in verify.KINDS
    assert about["defect"] in ("contradiction", "gap", "outside the request", "false claim")
    assert about["planted"]
    assert case.text("good.md") != case.text("defect.md")
    assert all(text.strip() for text in case.attachments().values())
    if about["project"]:
        assert (reviewers.ROOT / "projects" / about["project"]).is_dir()
    if about["kind"] in ("spec", "bug-report"):
        for version in reviewers.VERSIONS:
            spec.parse(case.text(f"{version}.md"))


def test_both_reviewers_read_everything(run):
    requests = []

    def reply(request):
        requests.append(request)
        about = [case.about for case in CASES if case.text("good.md").strip() in request.prompt]
        if about and about[0]["project"]:
            assert any(request.workspace.glob("*.py")) or any(request.workspace.glob("*/*.py"))
        return answer()

    code, shown = run(reply, "--jobs", "8")
    assert code == 0
    assert len(requests) == 80
    assert {request.model for request in requests} == {"sonnet", "opus"}
    assert "blocked 20 of 20 with a defect and blocked 20 of 20 good" in shown
    for request in requests:
        # An agent that knew what was planted would only confirm it.
        assert not any(case.about["planted"] in request.prompt for case in CASES)
    found = saved()
    assert (len(found["answers"]), found["stopped"]) == (80, [])


def test_a_warning_does_not_block(run):
    _, shown = run(lambda request: answer("warning"), "S1")
    assert "**sonnet:** blocked 0 of 1 with a defect and blocked 0 of 1 good" in shown


def test_it_stops_when_an_agent_fails(run):
    calls = []

    def reply(request):
        calls.append(request)
        if len(calls) == 3:
            raise AgentError("the limit was used up", Usage())
        return answer()

    code, shown = run(reply, "--jobs", "1")
    assert (code, len(calls)) == (1, 3)
    assert "the limit was used up" in shown
    assert len(saved()["answers"]) == 2


def test_it_stops_at_the_limit_of_spending(run):
    calls = []

    def reply(request):
        calls.append(request)
        return answer(cost=reviewers.TOTAL_USD / 2)

    code, shown = run(reply, "--jobs", "1")
    assert (code, len(calls)) == (1, 2)
    assert "The spending reached US$ 12." in shown


def test_other_reviewers_can_be_tried(run, tmp_path):
    file = tmp_path / "cheap.json"
    file.write_text('{"schemaVersion": 1, "agents": {"reviewer": {"model": "haiku"}}}')
    models = []

    def reply(request):
        models.append(request.model)
        return answer()

    assert run(reply, "S1", "--agents", str(file))[0] == 0
    assert set(models) == {"haiku", "opus"}


def test_what_does_not_make_sense_is_refused(run):
    def never(request):
        pytest.fail("it started")

    code, shown = run(never, "S99")
    assert code == 1
    assert "There is no S99" in shown
    code, shown = run(never, "--times", "2")
    assert code == 1
    assert "--times" in shown


@pytest.mark.parametrize(
    ("name", "sonnet"),
    [
        ("first-run", "blocked 20 of 20 with a defect and blocked 6 of 20 good"),
        ("second-run", "blocked 4 of 4 with a defect and blocked 0 of 4 good"),
    ],
)
def test_the_saved_runs_can_still_be_read(name, sonnet):
    folder = reviewers.ROOT / name
    data = json.loads((folder / "answers.json").read_text(encoding="utf-8"))
    text = reviewers.report(data["answers"], data["nagare"])
    assert text == (folder / "report.md").read_text(encoding="utf-8")
    assert f"**sonnet:** {sonnet}" in text
