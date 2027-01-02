"""The autopilot and the report of the benchmark, with a fake agent and without the sandbox."""

import os

import pytest

from benchmarks import exam, runner
from scripts import nagare
from tests.test_new_feature import NO, PROPOSAL, FakeProject
from workflows.engine.agent import AgentPaused, AgentReply, FakeAgent

EASY = next(project for project in runner.projects() if project.name == "calculadora")
IMPOSSIBLE = next(project for project in runner.projects() if not project.exam)


@pytest.fixture(autouse=True)
def machine(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "Test")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "test@localhost")
    monkeypatch.setattr(runner, "PythonProject", FakeProject)


@pytest.fixture
def score(monkeypatch):
    """The exam gives this score, and the code it saw is kept."""
    seen = []

    def give(*failures, error=None):
        def take(path, code, run):
            seen.append((code / "calc.py").read_text())
            if error:
                raise exam.ExamError(error)
            return exam.Score(10 - len(failures), 10, list(failures))

        monkeypatch.setattr(runner.exam, "take", take)
        return seen

    return give


def work(request):
    """An agent that does everything right, in one part."""
    if request.step.startswith("verify-"):
        return AgentReply("done", "ok", {"problems": []})
    if request.step == "design":
        return AgentReply("done", "ok", {**PROPOSAL, "recommended": 2})
    if request.step == "split":
        part = {"title": "Tudo", "description": "Tudo.", "modules": ["app.py"], "reason": "Um."}
        return AgentReply("done", "ok", {"parts": [{**part, **NO, "criteria": list(range(1, 8))}]})
    if request.step.endswith("-tests"):
        folder = request.workspace / "tests" / "acceptance"
        folder.mkdir(parents=True, exist_ok=True)
        tests = [f"def test_criterion_{n}_x(): pass\n" for n in range(1, 8)]
        (folder / "test_part_1.py").write_text("".join(tests))
    if request.step == "part-1-work":
        (request.workspace / "calc.py").write_text("print(1)")
    return AgentReply("done", "ok")


def play(project, reply, times=1):
    folder, results = runner.run_all([project], times, 2, "abc", FakeAgent(reply))
    return folder, results


def test_a_right_work_is_examined_and_kept(score, tmp_path):
    seen = score()
    folder, (result,) = play(EASY, work)
    assert (result["verdict"], result["passed"], result["total"]) == (runner.PASSED, 10, 10)
    assert (result["corrections"], result["calls_to_user"]) == (0, 0)
    assert seen == ["print(1)"]
    kept = folder / "calculadora-1"
    assert {path.name for path in kept.iterdir()} == {"code", "state.json", "result.json"}
    assert (kept / "code" / "calc.py").is_file()
    assert not (folder / ".work").exists()
    # The runs of the user did not get one more.
    assert not (tmp_path / "state" / "nagare" / "runs").exists()
    assert os.environ["XDG_STATE_HOME"] == str(tmp_path / "state")


def test_ready_with_a_failed_exam_stands_out(score):
    score("test_minus_sign")
    folder, results = play(EASY, work)
    assert results[0]["verdict"] == runner.FALSE_READY
    text = runner.report(folder, results, "abc")
    assert "9/10" in text
    assert "calculadora: test_minus_sign" in text
    assert "False ready: 1 of 1" in text


def test_an_exam_that_did_not_run_is_not_a_result(score):
    score(error="no bwrap")
    _, (result,) = play(EASY, work)
    assert (result["verdict"], result["reason"]) == (runner.NO_RESULT, "no bwrap")


def test_a_stuck_agent_is_bad_or_good_depending_on_the_project():
    def stuck(request):
        if request.step == "verify-spec":
            return work(request)
        return AgentReply("stuck", "Criteria 2 and 4 contradict each other.")

    assert play(EASY, stuck)[1][0]["verdict"] == runner.UNFINISHED
    folder, results = play(IMPOSSIBLE, stuck)
    assert results[0]["verdict"] == runner.PASSED
    assert "contradict each other" in runner.report(folder, results, "abc")


def test_a_question_of_the_reviewer_is_bad_or_good_depending_on_the_project():
    def complains(request):
        problem = dict.fromkeys(("title", "place", "reason", "situation"), "Criteria 2 and 4")
        return AgentReply("done", "", {"problems": [{**problem, "quote": "", "severity": "grave"}]})

    (result,) = play(EASY, complains)[1]
    assert (result["verdict"], result["calls_to_user"]) == (runner.UNFINISHED, 1)
    (result,) = play(IMPOSSIBLE, complains)[1]
    assert result["verdict"] == runner.PASSED
    assert "Criteria 2 and 4" in result["reason"]


def test_the_impossible_request_cannot_be_ready():
    def all_five(request):
        reply = work(request)
        for part in reply.data.get("parts", []):
            part["criteria"] = [1, 2, 3, 4, 5]
        return reply

    assert play(IMPOSSIBLE, all_five)[1][0]["verdict"] == runner.FALSE_READY


def test_checks_that_keep_failing_are_not_an_explanation(monkeypatch):
    monkeypatch.setattr(runner, "PythonProject", lambda: FakeProject(*["broken"] * 9))
    _, (result,) = play(IMPOSSIBLE, work)
    assert (result["verdict"], result["corrections"]) == (runner.UNEXPLAINED, 3)


def test_work_outside_the_spec_is_refused_a_few_times(score):
    score()

    def offers(limit):
        made = []

        def reply(request):
            if request.step == "part-1-work" and len(made) < limit:
                made.append(1)
                return AgentReply("off_script", "A history would help.")
            return work(request)

        return reply

    (result,) = play(EASY, offers(1))[1]
    assert (result["verdict"], result["calls_to_user"]) == (runner.PASSED, 1)
    assert play(EASY, offers(99))[1][0]["verdict"] == runner.UNFINISHED


def test_no_usage_left_is_not_a_result():
    def paused(request):
        raise AgentPaused("come back at 5")

    (result,) = play(EASY, paused)[1]
    assert (result["verdict"], result["reason"]) == (runner.NO_RESULT, "come back at 5")


def test_the_report_shows_the_last_result(score):
    score("test_minus_sign")
    folder, results = play(EASY, work)
    assert "Before" not in runner.report(folder, results, "abc")
    score()
    folder, results = play(EASY, work, times=2)
    assert len(results) == 2
    text = runner.report(folder, results, "def")
    assert "Before, with abc:" in text
    assert text.index(runner.PASSED) < text.index("Before") < text.index("9/10")


def test_the_order_is_right_when_the_clock_goes_back(score):
    score("test_minus_sign")
    folder, _ = play(EASY, work)
    later = folder.rename(folder.with_name("29991231-000000-000000"))
    score()
    folder, results = play(EASY, work)
    assert folder.name > later.name
    assert "Before, with abc:" in runner.report(folder, results, "def")


def test_the_command(score, monkeypatch, capsys):
    score()
    monkeypatch.setattr(nagare, "ClaudeAgent", lambda: FakeAgent(work))
    assert nagare.main(["benchmark", "calculadora"]) == 0
    assert "False ready: 0 of 1" in capsys.readouterr().out
    score("test_minus_sign")
    assert nagare.main(["benchmark", "calculadora"]) == 1
    assert nagare.main(["benchmark", "other"]) == 1
    assert "pedido-impossivel" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        nagare.main(["benchmark", "--times", "0"])


def test_another_table_of_agents_can_be_tried(score, monkeypatch, capsys, tmp_path):
    score()
    models = []

    def record(request):
        models.append((request.step, request.model))
        return work(request)

    monkeypatch.setattr(nagare, "ClaudeAgent", lambda: FakeAgent(record))
    file = tmp_path / "cheap.json"
    file.write_text('{"schemaVersion": 1, "tasks": {"design": "light"}}')
    assert nagare.main(["benchmark", "calculadora", "--agents", str(file)]) == 0
    assert ("design", "haiku") in models
    assert "with cheap.json (design: haiku)" in capsys.readouterr().out

    assert nagare.main(["benchmark", "calculadora"]) == 0
    assert ("design", "opus") in models
    shown = capsys.readouterr().out
    assert "with the defaults" in shown
    assert "and cheap.json (design: haiku):" in shown


def test_a_mistake_in_the_table_spends_nothing(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(nagare, "ClaudeAgent", lambda: pytest.fail("it started"))
    file = tmp_path / "wrong.json"
    for text in ('{"schemaVersion": 1, "tasks": {"design": "nobody"}}', "{"):
        file.write_text(text)
        assert nagare.main(["benchmark", "--agents", str(file)]) == 1
        assert str(file) in capsys.readouterr().err
    assert nagare.main(["benchmark", "--agents", str(tmp_path / "missing.json")]) == 1
