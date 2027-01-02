"""A bug in a project that already exists, with fake agents and a real git."""

import pytest

from tests.test_add_feature import (
    OLD,
    ExistingSession,
    FakeExisting,
    add_branch,
    branches,
    changes_old_test,
)
from tests.test_new_feature import identity, writes  # noqa: F401
from workflows.bugfix import workflow as bugfix
from workflows.engine.agent import AgentReply, FakeAgent
from workflows.engine.flow import Context, advance, answer, first_step
from workflows.engine.state import create_run, load_run
from workflows.new_feature import spec
from workflows.new_feature.workflow import skill

REPORT = """# O total ignora o último item

## O que acontece
Com dois itens, o total mostra só o primeiro.

## Como reproduzir
Somar 1 e 2.

## O que não pode mudar
Um carrinho vazio mostra 0.

## Critérios de aceite
1. Com 1 e 2, o total é 3.
2. Com nenhum item, o total é 0.

## Ambiente e limites
Python 3.12.
"""

FILE = "tests/acceptance/test_rse_1_1_part_1.py"
TESTS = (
    "def test_criterion_1_two():\n    assert 1 == 3\n\n\ndef test_criterion_2_none():\n    pass\n"
)
BUG = ([f"{FILE}::test_criterion_1_two"], "assert 1 == 3")
STUCK = AgentReply("stuck", "It always shows 3 here.")


class FakeBuggy(FakeExisting):
    """`runs` are the results of the tests of the bug. After them, the bug appears."""

    def __init__(self, *errors, runs=()):
        super().__init__(*errors)
        self.runs = list(runs)

    def run_tests(self, folder, file, text):
        assert not (folder / "left.py").exists()
        return self.runs.pop(0) if self.runs else BUG


class BugSession(ExistingSession):
    def __init__(self, folder, *replies, project=None):
        super().__init__(folder, project=project or FakeBuggy())
        self.workflow = bugfix.build(lambda: self.board, self.github, self.project)
        self.replies = list(replies)
        stopped = load_run(self.id)
        stopped.data["status"] = "stopped"
        stopped.save()
        self.id = create_run(
            self.workflow.name, "RSE-1", REPORT, first_step(self.workflow), "contador"
        ).id

    def approve(self):
        self.run()
        return self.answer("approve")


def reproduces(text=TESTS):
    def reply(request):
        # The name of the run is in the prompt, as the agent finds it.
        file = request.prompt.rsplit("`", 2)[1]
        writes("left.py")(request)
        return writes(file, text, "Somei 1 e 2.")(request)

    return reply


def fixes(text="x = 2\n"):
    def reply(request):
        writes("app.py", text)(request)
        return AgentReply("done", "changed the sum", {"cause": "The loop ended too early."})

    return reply


@pytest.fixture
def start(tmp_path):
    return lambda *replies, **options: BugSession(tmp_path, *replies, **options)


def test_the_user_confirms_the_bug_before_the_fix(start):
    session = start(reproduces(), fixes())
    data = session.approve()
    assert (data["status"], data["step"]) == ("waiting", "confirm-bug")
    text = data["question"]["text"]
    for expected in ("Somei 1 e 2.", "`test_criterion_1_two`", "assert 1 == 3", "def test_crit"):
        assert expected in text
    assert "# fmt: off" not in text
    assert len(session.requests) == 1
    assert session.board.saved.state == "waiting"

    data = session.answer("yes")
    assert (data["status"], data["step"]) == ("waiting", "merge")
    (pull,) = session.github.pulls
    assert pull["title"] == "fix: O total ignora o último item"
    assert "The loop ended too early." in pull["body"]
    assert "- [x] 1. Com 1 e 2, o total é 3." in pull["body"]
    names = session.github.files(pull["branch"])
    assert len(names) == len(OLD) + 1
    assert "left.py" not in names

    assert (pull["branch"], pull["base"]) == ("fix/rse-1-2", "develop")
    data = session.merge()
    assert data["status"] == "done"
    assert "reaches main with a release" in data["history"][-1]["summary"]
    assert session.github._git("show", "main:app.py") == "x = 1"
    assert session.github._git("show", "develop:app.py") == "x = 2"
    assert session.board.saved.state == "finished"
    assert "Cause: The loop ended too early." in data["history"][-1]["summary"]
    ((code, body),) = session.board.comments.values()
    assert (code, "**What this work used:** about US$ 0.00" in body) == ("RSE-1", True)


def test_who_fixes_sees_the_tests_and_can_run_the_check(start):
    session = start(reproduces(), fixes())
    session.approve()
    session.answer("yes")
    found, work = session.requests
    assert found.prompt.startswith("# Reproduce a bug")
    assert work.prompt.startswith("# Fix a bug")
    for request in (found, work):
        assert REPORT in request.prompt
        assert "# This project already exists" in request.prompt
        assert (request.model, request.can_edit, request.check_command) == ("sonnet", True, "check")
    assert "test_criterion_1_two" in work.prompt


@pytest.mark.parametrize(
    ("runs", "message"),
    [
        ([([], "2 passed"), ([], "2 passed")], "do not show the bug"),
        ([([FILE], "ImportError"), ([FILE], "ImportError")], "could not run"),
        ([BUG, ([], "2 passed")], "different results"),
    ],
)
def test_a_test_that_does_not_show_the_bug_goes_back(start, runs, message):
    session = start(reproduces(), reproduces(), project=FakeBuggy(runs=runs))
    assert session.approve()["step"] == "confirm-bug"
    assert message in session.requests[1].feedback


def test_every_criterion_needs_a_test(start):
    session = start(reproduces("def test_criterion_1_x():\n    pass\n"), reproduces())
    assert session.approve()["step"] == "confirm-bug"
    assert "criteria [2]" in session.requests[1].feedback


def test_the_user_gives_details_at_most_twice(start):
    session = start(STUCK, STUCK, STUCK)
    data = session.approve()
    assert "It always shows 3 here." in data["question"]["text"]
    assert "Tries left: 2" in data["question"]["text"]
    data = session.answer("retry", "usa a versão 2")
    assert "usa a versão 2" in session.requests[1].prompt
    assert "Tries left: 1" in data["question"]["text"]
    data = session.answer("retry", "com desconto")
    assert data["status"] == "stopped"
    assert "could not be reproduced" in data["message"]
    ((code, body),) = session.board.comments.values()
    assert (code, body.count("It always shows 3 here.")) == ("RSE-1", 3)
    assert session.github.pulls == []


def test_wrong_tests_also_end_in_a_question(start):
    passes = [([], "2 passed")] * 8
    session = start(*[reproduces()] * 4, project=FakeBuggy(runs=passes))
    data = session.approve()
    assert (data["status"], data["step"]) == ("waiting", "reproduce")
    assert [request.model for request in session.requests] == ["sonnet", "sonnet", "opus"]
    assert "Tries left: 2" in data["question"]["text"]
    assert "Tries left: 1" in session.answer("retry", "x")["question"]["text"]


def test_another_bug_is_reproduced_again(start):
    session = start(reproduces(), reproduces(), fixes())
    session.approve()
    data = session.answer("no", "o problema é o desconto")
    assert data["step"] == "confirm-bug"
    assert session.requests[1].feedback == "o problema é o desconto"
    assert session.answer("yes")["step"] == "merge"


def test_a_fix_that_changes_nothing_or_fails_is_corrected(start):
    nothing = AgentReply("done", "ok", {"cause": "x"})
    session = start(reproduces(), nothing, fixes(), fixes("x = 3\n"), project=FakeBuggy("still"))
    session.approve()
    assert session.answer("yes")["step"] == "merge"
    assert "Nothing in the project changed" in session.requests[2].feedback
    assert session.requests[3].feedback == "still"
    assert [request.model for request in session.requests[1:]] == ["sonnet", "sonnet", "opus"]


def test_the_agent_cannot_change_the_tests_of_the_bug(start):
    def cheats(request):
        (file,) = request.workspace.glob("tests/acceptance/*.py")
        file.write_text("def test_criterion_1_two():\n    pass\n")
        return fixes()(request)

    session = start(reproduces(), cheats)
    session.approve()
    assert session.answer("yes")["step"] == "merge"
    (pull,) = session.github.pulls
    (file,) = [name for name in session.github.files(pull["branch"]) if "acceptance" in name]
    assert "assert 1 == 3" in session.github._git("show", f"{pull['branch']}:{file}")


def test_an_old_test_only_changes_after_the_user_accepts(start):
    def both(request):
        changes_old_test()(request)
        return fixes()(request)

    session = start(reproduces(), both)
    session.approve()
    data = session.answer("yes")
    assert (data["status"], data["step"]) == ("waiting", "check")
    assert "tests/test_app.py" in data["question"]["text"]
    assert session.answer("allow")["step"] == "merge"
    assert "as you approved" in session.github.pulls[0]["body"]


def test_changes_asked_in_the_review_go_to_the_same_pull_request(start):
    session = start(reproduces(), fixes(), fixes("x = 3\n"))
    session.approve()
    session.answer("yes")
    assert session.answer("changes", "use 3")["step"] == "merge"
    (pull,) = session.github.pulls
    assert session.github._git("show", f"{pull['branch']}:app.py") == "x = 3"


def test_the_example_in_the_skill_follows_the_format():
    example = skill("nagare-bug-report").split("```markdown\n")[1].split("```")[0]
    assert len(spec.parse(example).criteria) == 2


@pytest.mark.parametrize(("where", "pulls"), [("approve", 1), ("hotfix", 2)])
def test_no_step_creates_anything_twice_after_a_crash(start, where, pulls):
    """Each step is done, its result is lost, and it runs again."""
    session = start(*[reply for reply in (reproduces(), fixes()) for _ in range(2)])
    while (data := load_run(session.id).data)["status"] != "done":
        run = load_run(session.id)
        if data["status"] == "waiting":
            choice = {"approve-spec": where, "confirm-bug": "yes"}.get(data["step"], "merged")
            if choice == "merged":
                session.github.merge()
            answer(run, session.workflow, choice)
            continue
        steps = {step.name: step for step in session.workflow.steps(data["results"])}
        if data["step"] not in ("approve-spec", "confirm-bug"):
            steps[data["step"]].action(Context(run, data["step"], FakeAgent(session._reply)))
        advance(load_run(session.id), session.workflow, FakeAgent(session._reply))
        assert load_run(session.id).data["status"] != "error", load_run(session.id).data["message"]
    assert [pull["state"] for pull in session.github.pulls] == ["merged"] * pulls


# The hotfix.


@pytest.fixture
def hotfix(start):
    """A hotfix with its first pull request open. Develop has a file that main does not have."""

    class Project(FakeBuggy):
        def study(self, folder, acceptance):
            facts = super().study(folder, acceptance)
            return {**facts, "tests": "30" if (folder / "new.py").exists() else "20"}

        def check(self, folder, facts, extra=None):
            assert facts["tests"] == ("30" if (folder / "new.py").exists() else "20")
            return super().check(folder, facts, extra)

    def create(*errors):
        session = start(reproduces(), fixes(), project=Project(*errors))
        add_branch(session, "develop", "new.py")
        question = session.run()["question"]
        assert list(question["options"]) == ["approve", "hotfix", "reject"]
        assert "30 that pass" in question["text"]
        session.answer("hotfix")
        assert session.answer("yes")["step"] == "merge"
        return session

    return create


@pytest.mark.parametrize("squash", [False, True])
def test_a_hotfix_goes_to_main_and_then_to_develop(hotfix, squash):
    session = hotfix()
    assert "20 that pass" in session.requests[0].prompt
    (first,) = session.github.pulls
    assert (first["branch"], first["base"]) == ("hotfix/rse-1-2", "main")
    assert "new.py" not in session.github.files(first["branch"])

    data = session.merge(squash)
    assert (data["status"], data["step"]) == ("waiting", "merge-develop")
    assert '"Create a merge commit"' in data["question"]["text"]
    assert list(data["question"]["options"]) == ["merged", "stop"]
    second = session.github.pulls[-1]
    assert (second["branch"], second["base"]) == ("hotfix/rse-1-2-develop", "develop")
    assert session.github._git("show", "main:app.py") == "x = 2"
    assert session.github._git("show", "develop:app.py") == "x = 1"
    assert session.board.saved.state == "waiting"

    data = session.merge()
    assert data["status"] == "done"
    assert session.github._git("show", "develop:app.py") == "x = 2"
    assert "new.py" in session.github.files("develop")
    assert "new.py" not in session.github.files("main")
    assert session.board.saved.state == "finished"
    assert "with a release" not in data["history"][-1]["summary"]


def test_a_hotfix_is_checked_again_in_develop(hotfix):
    session = hotfix(None, None, "broken in develop")
    session.merge()
    data = session.merge()
    assert (data["status"], data["step"]) == ("waiting", "check-develop")
    assert "broken in develop" in data["question"]["text"]
    assert session.board.saved.state != "finished"


def test_a_hotfix_also_creates_develop(start):
    session = start(reproduces(), fixes())
    assert "no branch develop" in session.run()["question"]["text"]
    session.answer("hotfix")
    session.answer("yes")
    session.merge()
    assert session.merge()["status"] == "done"
    assert session.github._git("show", "develop:app.py") == "x = 2"


def test_an_old_run_ends_the_old_way(start):
    session = start(reproduces(), fixes())
    session.run()
    session.make_old("study")
    run = load_run(session.id)
    run.data.update(status="ready", question=None)
    run.save()
    assert list(session.run()["question"]["options"]) == ["approve", "reject"]
    session.answer("approve")
    session.answer("yes")
    data = session.merge()
    assert data["status"] == "done"
    assert "develop" not in data["history"][-1]["summary"]
    assert [(pull["branch"], pull["base"]) for pull in session.github.pulls] == [
        ("fix/rse-1-2", "main")
    ]
    assert branches(session) == ["fix/rse-1-2", "main"]
