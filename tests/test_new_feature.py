import subprocess
from dataclasses import replace

import pytest

from benchmarks.fakes import FakeBoard, FakeGitHub
from workflows.engine.agent import AgentReply, FakeAgent, Usage
from workflows.engine.flow import Context, FlowError, advance, answer, first_step
from workflows.engine.state import create_run, load_run
from workflows.new_feature import levels, spec
from workflows.new_feature import workflow as new_feature

SPEC = """# Contador de palavras

## Problema
Contar palavras à mão demora.

## O que entra
Um comando que conta as palavras de um arquivo.

## O que fica de fora
Arquivos PDF.

## Critérios de aceite
1. Para um arquivo com "a b", mostra 2.
2. Se o arquivo não existe, mostra "não encontrado".

## Tecnologia e limites
Python, sem bibliotecas.
"""


def option(name):
    return {
        "name": name,
        "summary": "A short summary.",
        "modules": [{"name": "app.py", "responsibility": "counts"}],
        "data": "None is kept.",
        "libraries": [],
        "strengths": "Small.",
        "weaknesses": "Reads the whole file.",
    }


PROPOSAL = {
    "options": [option("One file"), option("Two files")],
    "recommended": 1,
    "reason": "Less code.",
}


NO = dict.fromkeys(levels.QUESTIONS, False)
PARTS = [
    {
        "title": "Conta",
        "description": "O comando conta.",
        "criteria": [1],
        "modules": ["app.py"],
        **NO,
        "reason": "Um módulo.",
    },
    {
        "title": "Avisa",
        "description": "Trata o erro.",
        "criteria": [2],
        "modules": ["app.py"],
        **NO,
        "security": True,
        "reason": "Um erro.",
    },
]


class FakeProject:
    """Installs nothing. Its check gives the answers of a list, and then passes."""

    command = "check"
    protected = ("check.py",)

    def __init__(self, *errors):
        self.errors = list(errors)
        self.extras = []
        self.libraries = None

    def set_up(self, folder, name, libraries):
        self.libraries = libraries
        (folder / "check.py").write_text("the check")

    def check(self, folder, extra=None):
        self.extras.append(extra)
        return self.errors.pop(0) if self.errors else None


@pytest.fixture(autouse=True)
def identity(monkeypatch):
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "Test")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "test@example.com")


class Session:
    """One run of the workflow, read from the disk before each command."""

    def __init__(self, board, *replies, github=None, project=None):
        self.board = board
        self.github = github
        self.project = project or FakeProject()
        self.workflow = new_feature.build(lambda: board, github, self.project)
        self.requests = []
        self.replies = list(replies) or [AgentReply("done", "ok", PROPOSAL)]
        self.last_step = "create-repository"
        self.id = create_run(
            self.workflow.name, "RSE-1", SPEC, first_step(self.workflow), "contador"
        ).id

    def _reply(self, request):
        self.requests.append(request)
        reply = self.replies.pop(0)
        return reply(request) if callable(reply) else reply

    def run(self):
        run = load_run(self.id)
        while run.data["status"] == "ready" and run.data["step"] != self.last_step:
            advance(run, self.workflow, FakeAgent(self._reply))
        return run.data

    def answer(self, choice, note=None):
        answer(load_run(self.id), self.workflow, choice, note)
        return self.run()

    def merge(self, squash=False):
        """What the user does with a pull request."""
        self.github.merge(squash)
        return self.answer("merged")

    def make_old(self, step):
        """Turn it into a run from before Git Flow, when the results had no develop."""
        self.github._git("update-ref", "-d", "refs/heads/develop")
        run = load_run(self.id)
        for name in ("develop", "has_develop"):
            run.data["results"][step].pop(name, None)
        run.save()


def test_nothing_changes_before_the_spec_is_approved():
    board = FakeBoard()
    session = Session(board)
    data = session.run()
    assert (data["status"], data["step"]) == ("waiting", "approve-spec")
    assert "Contar palavras à mão" in data["question"]["text"]
    assert "private repository called contador" in data["question"]["text"]
    assert board.saved.description == "Quero contar palavras."
    assert (board.states, session.requests) == ([], [])

    assert session.answer("reject", "ainda não")["status"] == "stopped"
    assert board.saved.description == "Quero contar palavras."
    assert session.requests == []


def test_the_approved_spec_and_the_chosen_design_go_to_the_card():
    board = FakeBoard()
    session = Session(board)
    session.run()
    data = session.answer("approve")
    assert (data["status"], data["step"]) == ("waiting", "choose-design")
    assert "recommends option 1: Less code." in data["question"]["text"]
    assert board.saved.description.startswith(SPEC.strip())
    assert "Chosen design" not in board.saved.description
    assert board.states == ["working", "waiting"]

    data = session.answer("2")
    assert data["step"] == "create-repository"
    assert "## Chosen design: Two files" in board.saved.description
    assert board.saved.description.endswith("## Original request\n\nQuero contar palavras.")
    assert board.saved.state == "working"


def test_the_agent_gets_the_skill_and_the_spec_and_cannot_edit():
    session = Session(FakeBoard())
    session.run()
    session.answer("approve")
    (request,) = session.requests
    assert request.prompt.startswith("# Design")
    assert SPEC in request.prompt
    assert request.model == "opus"
    assert (request.can_edit, request.check_command) == (False, None)
    assert list(request.workspace.iterdir()) == []


def test_the_user_can_ask_for_other_designs_as_often_as_needed():
    other = {**PROPOSAL, "recommended": 2}
    replies = [AgentReply("done", "ok", data) for data in (PROPOSAL, other, PROPOSAL, other)]
    session = Session(FakeBoard(), *replies)
    session.run()
    session.answer("approve")
    for _ in range(3):
        data = session.answer("redo", "sem classes")
        assert data["step"] == "choose-design"
    assert [request.correction for request in session.requests] == [0, 0, 0, 0]
    assert session.requests[1].feedback == "sem classes"
    assert session.answer("1")["step"] == "create-repository"


def test_a_stuck_agent_calls_the_user_and_gets_the_note():
    session = Session(
        FakeBoard(),
        AgentReply("stuck", "Criterion 2 contradicts criterion 1."),
        AgentReply("done", "ok", PROPOSAL),
    )
    session.run()
    data = session.answer("approve")
    assert "contradicts" in data["question"]["text"]
    data = session.answer("retry", "vale o critério 1")
    assert data["step"] == "choose-design"
    assert "vale o critério 1" in session.requests[1].prompt


def test_a_second_run_does_not_pile_up_text_in_the_card():
    board = FakeBoard()
    first = Session(board)
    first.run()
    first.answer("approve")
    first.answer("1")
    once = board.saved.description
    finished = load_run(first.id)
    finished.data["status"] = "stopped"
    finished.save()
    second = Session(board)
    second.run()
    second.answer("approve")
    second.answer("1")
    assert board.saved.description == once


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (("# Contador de palavras", "Contador"), "title"),
        (("## O que fica de fora\nArquivos PDF.\n", ""), "it has 4"),
        (("Arquivos PDF.", ""), "'O que fica de fora' is empty"),
        (('1. Para um arquivo com "a b", mostra 2.', "- mostra 2"), "numbered"),
        (("2. Se", "3. Se"), "numbered"),
    ],
)
def test_a_spec_out_of_format_is_refused(change, message):
    assert change[0] in SPEC
    with pytest.raises(FlowError, match=message):
        new_feature.check(SPEC.replace(*change), "contador")


@pytest.mark.parametrize("repository", [None, "", "a/b", "-x"])
def test_the_repository_name_is_required(repository):
    with pytest.raises(FlowError, match="--repository"):
        new_feature.check(SPEC, repository)


def test_the_spec_gives_its_criteria():
    parsed = spec.parse(SPEC)
    assert parsed.title == "Contador de palavras"
    assert parsed.criteria[0] == 'Para um arquivo com "a b", mostra 2.'
    assert len(parsed.criteria) == 2


def test_the_example_in_the_spec_skill_follows_the_format():
    example = new_feature.skill("nagare-spec").split("```markdown\n")[1].split("```")[0]
    assert len(spec.parse(example).criteria) == 2


def test_the_header_of_a_skill_does_not_reach_the_agent():
    assert "description:" not in new_feature.skill("nagare-design")


@pytest.mark.parametrize("name", ["--index-url=x", "git+https://x", "two words"])
def test_a_library_that_is_not_a_plain_name_goes_back_to_the_agent(name):
    bad = {**PROPOSAL, "options": [option("One"), option("Two")]}
    bad["options"][1]["libraries"] = [{"name": name, "reason": "x"}]
    session = Session(
        FakeBoard(), AgentReply("done", "ok", bad), AgentReply("done", "ok", PROPOSAL)
    )
    session.run()
    assert session.answer("approve")["step"] == "choose-design"
    assert name in session.requests[1].feedback


# The base and the split.


def writes(name="app.py", text="x = 1\n", summary="wrote it"):
    """An agent that writes a file in its copy."""

    def reply(request):
        (request.workspace / name).parent.mkdir(parents=True, exist_ok=True)
        (request.workspace / name).write_text(text)
        return AgentReply("done", summary)

    return reply


SPLIT = AgentReply("done", "ok", {"parts": PARTS})


@pytest.fixture
def start(tmp_path):
    """A session that is already at the base, with the design chosen."""

    def create(*replies, project=None):
        session = Session(
            FakeBoard(),
            AgentReply("done", "ok", PROPOSAL),
            *replies,
            github=FakeGitHub(tmp_path),
            project=project,
        )
        session.last_step = "base"
        session.run()
        session.answer("approve")
        session.answer("1")
        session.last_step = "part-1-start"
        return session

    return create


def test_the_base_goes_to_a_pull_request_and_waits_for_the_merge(start):
    session = start(writes(summary="Made the base."), SPLIT)
    data = session.run()
    assert (data["status"], data["step"]) == ("waiting", "merge-base")
    (pull,) = session.github.pulls
    assert (pull["branch"], pull["base"]) == ("feature/rse-1-base", "develop")
    assert "Made the base." in pull["body"]
    assert session.github.files() == []
    assert session.github.files(pull["branch"]) == ["app.py", "check.py"]
    assert session.board.saved.state == "waiting"
    assert session.project.libraries == []

    data = session.answer("merged")
    assert data["step"] == "merge-base"
    assert "not merged yet" in data["question"]["text"]

    session.github.merge()
    data = session.answer("merged")
    assert data["step"] == "part-1-start"
    assert session.board.saved.state == "working"


def test_the_base_agent_can_edit_and_run_only_the_check(start):
    session = start(writes())
    session.run()
    request = session.requests[1]
    assert (request.model, request.can_edit, request.check_command) == ("sonnet", True, "check")
    assert "## Chosen design: One file" in request.prompt
    assert request.workspace.name == "project"


def test_a_base_that_fails_is_corrected_twice_and_then_the_user_is_called(start):
    project = FakeProject("error 1", "error 2", "error 3")
    session = start(writes(), writes(), writes(), project=project)
    data = session.run()
    assert (data["status"], data["step"]) == ("waiting", "check-base")
    assert "error 3" in data["question"]["text"]
    assert [request.feedback for request in session.requests[1:]] == [None, "error 1", "error 2"]
    assert [request.model for request in session.requests[1:]] == ["sonnet", "sonnet", "opus"]
    assert session.github.pulls == []


def test_a_change_in_the_check_is_undone_and_refused(start):
    session = start(writes("check.py", "pass"), writes())
    assert session.run()["step"] == "merge-base"
    assert "cannot change" in session.requests[2].feedback
    branch = session.github.pulls[0]["branch"]
    assert session.github._git("show", f"{branch}:check.py") == "the check"


def test_changes_go_to_the_same_pull_request_at_most_three_times(start):
    session = start(*[writes(text=f"x = {i}\n") for i in range(4)])
    data = session.run()
    assert "say what has to change" in session.answer("changes")["question"]["text"]
    for i in range(1, 4):
        assert "changes" in data["question"]["options"]
        data = session.answer("changes", f"change {i}")
        assert data["step"] == "merge-base"
        assert session.requests[-1].feedback == f"change {i}"
    assert list(data["question"]["options"]) == ["merged", "stop"]
    assert "3 rounds" in data["question"]["text"]
    assert len(session.github.pulls) == 1
    assert session.github._git("show", "feature/rse-1-base:app.py") == "x = 3"


def test_a_closed_pull_request_does_not_count_as_approved(start):
    session = start(writes())
    session.run()
    session.github.pulls[0]["state"] = "closed"
    data = session.answer("merged")
    assert data["step"] == "merge-base"
    assert "closed without a merge" in data["question"]["text"]


def test_each_part_becomes_one_subtask(start):
    session = start(writes(), SPLIT)
    session.run()
    session.github.merge()
    data = session.answer("merged")
    assert data["results"]["publish-parts"]["cards"][1]["code"] == "RSE-3"
    text = session.board.cards["RSE-3"].description
    assert '2. Se o arquivo não existe, mostra "não encontrado".' in text
    why = "1 module; 1 criterion; risk: security"
    assert f"**Model:** sonnet, level medium. {why}. Um erro." in text
    finished = [entry for entry in data["history"] if entry["event"] == "finished"]
    assert "1. Conta (simple, haiku): 1 module; 1 criterion" in finished[-2]["summary"]


def test_a_module_of_the_design_cannot_be_forgotten(start):
    parts = [{**part, "modules": ["other.py"]} for part in PARTS]
    session = start(writes(), AgentReply("done", "ok", {"parts": parts}), SPLIT)
    session.run()
    session.github.merge()
    assert session.answer("merged")["step"] == "part-1-start"
    assert "in no part: app.py" in session.requests[-1].feedback


@pytest.mark.parametrize("criteria", [[[1], [1]], [[1], [1, 2]], [[1, 2], []], [[1], [3]]])
def test_a_split_that_does_not_cover_the_spec_is_refused(start, criteria):
    parts = [{**part, "criteria": numbers} for part, numbers in zip(PARTS, criteria, strict=True)]
    session = start(writes(), AgentReply("done", "ok", {"parts": parts}), SPLIT)
    session.run()
    session.github.merge()
    assert session.answer("merged")["step"] == "part-1-start"
    assert "from 1 to 2" in session.requests[-1].feedback
    assert len(session.board.cards) == 3


# The parts.


def writes_tests(number, text=None):
    """An agent that writes the acceptance tests of a part with one criterion."""
    text = text or f"def test_criterion_{number}_works():\n    assert True\n"

    def reply(request):
        path = request.workspace / f"tests/acceptance/test_part_{number}.py"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        (request.workspace / "app.py").write_text("changed by the wrong agent")
        return AgentReply("done", "tests")

    return reply


OFF_SCRIPT = AgentReply("off_script", "It needs to read PDF files.\nThe spec leaves them out.")


@pytest.fixture
def parts(start):
    """A session with the base merged and two parts to build."""

    def create(*replies, errors=()):
        session = start(writes(), SPLIT, *replies, project=FakeProject(None, *errors))
        session.run()
        session.github.merge()
        session.answer("merged")
        session.requests.clear()
        session.last_step = None
        return session

    return create


def both_parts():
    return [writes_tests(1), writes("one.py"), writes_tests(2), writes("two.py")]


def test_the_parts_are_built_one_by_one_after_each_merge(parts):
    session = parts(*both_parts())
    data = session.run()
    assert (data["status"], data["step"]) == ("waiting", "part-1-merge")
    assert session.board.cards["RSE-2"].state == "waiting"
    assert session.board.cards["RSE-3"].state == "Backlog"
    pull = session.github.pulls[-1]
    assert (pull["branch"], pull["title"]) == ("feature/rse-2-part-1", "feat: Conta")
    assert pull["base"] == "develop"
    assert '- [x] 1. Para um arquivo com "a b", mostra 2.' in pull["body"]
    assert "one.py" not in session.github.files("develop")

    data = session.answer("merged")
    assert data["step"] == "part-1-merge"
    assert len(session.requests) == 2

    session.github.merge()
    data = session.answer("merged")
    assert data["step"] == "part-2-merge"
    assert session.board.cards["RSE-2"].state == "finished"
    assert "one.py" in session.github.files(session.github.pulls[-1]["branch"])

    data = session.merge()
    assert (data["status"], data["step"]) == ("waiting", "merge-release")
    assert session.github.files() == []
    assert session.board.saved.state == "waiting"
    data = session.merge()
    assert data["status"] == "done"
    assert (session.board.saved.state, session.board.cards["RSE-3"].state) == (
        "finished",
        "finished",
    )
    summary = data["history"][-1]["summary"]
    assert "RSE-1 is done: https://github.com/me/contador" in summary
    assert "Parts merged: 2" in summary
    assert "Agents: 7 calls" in summary
    assert session.github.files() == [
        "app.py",
        "check.py",
        "one.py",
        "tests/acceptance/test_part_1.py",
        "tests/acceptance/test_part_2.py",
        "two.py",
    ]
    assert session.github._git("show", "main:app.py") == "x = 1"


def test_who_builds_does_not_see_the_tests(parts):
    seen = []

    def build(request):
        seen.append(list(request.workspace.glob("tests/**/*")))
        return writes("one.py")(request)

    session = parts(writes_tests(1), build)
    session.run()
    tests, work = session.requests
    assert seen == [[]]
    assert tests.workspace != work.workspace
    assert (tests.model, tests.can_edit, tests.check_command) == ("sonnet", True, None)
    assert (work.model, work.can_edit, work.check_command) == ("haiku", True, "check")
    assert "part 2, later: Avisa" in work.prompt
    (extra,) = [extra for extra in session.project.extras if extra]
    assert "test_criterion_1_works" in extra["tests/acceptance/test_part_1.py"]


@pytest.mark.parametrize(
    ("text", "message"),
    [
        (" ", "was not written"),
        ("def test_criterion_1_x(:", "not valid Python"),
        ("def test_it():\n    pass\n", "criteria [1]"),
        ("def test_criterion_12_x():\n    pass\n", "criteria [1]"),
        ("import pytest\n@pytest.mark.skip\ndef test_criterion_1_x():\n    pass\n", "skipped"),
    ],
)
def test_bad_acceptance_tests_go_back_to_who_wrote_them(parts, text, message):
    session = parts(writes_tests(1, text), writes_tests(1), writes("one.py"))
    assert session.run()["step"] == "part-1-merge"
    assert message in session.requests[1].feedback


def test_a_part_that_fails_twice_more_calls_the_user(parts):
    work = [writes("one.py", f"x = {i}\n") for i in range(4)]
    session = parts(writes_tests(1), *work, errors=["error 1", "error 2", "error 3"])
    data = session.run()
    assert (data["status"], data["step"]) == ("waiting", "part-1-check")
    assert [request.model for request in session.requests[1:]] == ["haiku", "haiku", "sonnet"]
    assert len(session.github.pulls) == 1

    data = session.answer("retry", "use split")
    assert data["step"] == "part-1-merge"
    assert session.requests[-1].feedback == "error 3\n\nFrom the user: use split"


def test_changes_asked_in_a_part_go_to_the_same_pull_request(parts):
    session = parts(writes_tests(1), writes("one.py"), writes("one.py", "x = 2\n"))
    session.run()
    data = session.answer("changes", "use 2")
    assert data["step"] == "part-1-merge"
    assert len(session.github.pulls) == 2
    branch = session.github.pulls[-1]["branch"]
    assert session.github._git("show", f"{branch}:one.py") == "x = 2"
    assert session.board.cards["RSE-2"].state == "waiting"


def test_a_change_that_is_included_goes_to_the_card_and_to_new_tests(parts):
    session = parts(writes_tests(1), OFF_SCRIPT, writes_tests(1), writes("one.py"))
    data = session.run()
    assert list(data["question"]["options"]) == ["include", "ignore", "later", "stop"]
    data = session.answer("include", "only the text")
    assert data["step"] == "part-1-merge"
    change = "It needs to read PDF files. The spec leaves them out. (note of the user: only the "
    assert f"## Changes accepted during the work\n\n- {change}" in session.board.saved.description
    tests, work = session.requests[-2:]
    assert f"- Accepted: {change}" in tests.prompt
    assert f"- Accepted: {change}" in work.prompt
    # The next part compares the card with the changed text, and finds nothing strange.
    session.replies += both_parts()[2:]
    session.github.merge()
    assert session.answer("merged")["step"] == "part-2-merge"


def test_a_change_that_is_ignored_leaves_a_comment(parts):
    session = parts(writes_tests(1), OFF_SCRIPT, writes("one.py"))
    session.run()
    assert session.answer("ignore")["step"] == "part-1-merge"
    ((code, body),) = session.board.comments.values()
    assert (code, "read PDF files" in body) == ("RSE-1", True)
    assert "- Do not do: It needs to read PDF files." in session.requests[-1].prompt
    assert len(session.board.cards) == 3


def test_a_change_for_later_becomes_a_card(parts):
    session = parts(writes_tests(1), OFF_SCRIPT, writes("one.py"))
    session.run()
    assert session.answer("later")["step"] == "part-1-merge"
    card = session.board.cards["RSE-4"]
    assert (card.title, card.state) == ("It needs to read PDF files.", "Backlog")
    assert "- Left for later, do not do:" in session.requests[-1].prompt


def test_a_card_edited_during_the_work_calls_the_user(parts):
    session = parts(*both_parts())
    saved = session.board.saved
    # The board may write the same text in another way.
    session.board.describe(saved, saved.description.replace("- ", "* ").replace("\n\n", "\n"))
    assert session.run()["step"] == "part-1-merge"

    session.github.merge()
    session.board.describe(saved, saved.description.replace("mostra 2", "mostra 3"))
    data = session.answer("merged")
    assert (data["status"], data["step"]) == ("waiting", "part-2-start")
    assert "changed in the board" in data["question"]["text"]
    assert session.answer("keep")["step"] == "part-2-merge"


def used(reply, usage):
    """The same agent, with what its call used."""
    return lambda request: replace(reply(request), usage=usage)


def test_each_card_gets_what_its_agents_used(parts):
    session = parts(
        used(writes_tests(1), Usage(1000, 5000, 100, 0.25)),
        used(writes("one.py"), Usage(2000, 6000, 200, 0.5)),
        used(writes("one.py", "x = 2\n"), Usage(10, 20, 30, 0.01)),
        used(writes_tests(2), Usage(1, 2, 3, 0.1)),
        used(writes("two.py"), Usage(1, 2, 3, 0.1)),
    )
    session.run()
    session.answer("changes", "use 2")
    assert session.board.comments == {}
    session.github.merge()
    session.answer("merged")
    ((code, body),) = session.board.comments.values()
    assert code == "RSE-2"
    assert "about US$ 0.76. The dollars are an estimate" in body
    assert "- Input tokens: 3,010, and 11,020 more from the cache\n- Output tokens: 330" in body
    assert "- Models: sonnet, haiku" in body

    text = session.board.saved.description
    assert session.merge()["step"] == "merge-release"
    assert session.merge()["status"] == "done"
    assert [code for code, _ in session.board.comments.values()] == ["RSE-2", "RSE-3", "RSE-1"]
    total = session.board.comments[session.id, "usage"][1]
    assert "about US$ 0.96." in total
    assert "| Part 1, RSE-2 | 3,010 | 11,020 | 330 | US$ 0.76 |" in total
    assert "| Part 2, RSE-3 | 2 | 4 | 6 | US$ 0.20 |" in total
    assert session.board.saved.description == text


@pytest.mark.parametrize("name", ["part-2-usage", "usage"])
def test_a_comment_that_fails_is_tried_again_and_loses_nothing(parts, monkeypatch, name):
    session = parts(*both_parts())
    session.run()
    session.merge()
    if name == "usage":
        # The total is written at the end, after the release.
        session.merge()
    session.github.merge()
    comment = session.board.comment

    def fails(card, run_id, which, body):
        if which == name:
            raise ConnectionError("no network")
        comment(card, run_id, which, body)

    monkeypatch.setattr(session.board, "comment", fails)
    assert session.answer("merged")["status"] == "error"
    monkeypatch.setattr(session.board, "comment", comment)
    calls = len(session.requests)
    advance(load_run(session.id), session.workflow, FakeAgent(session._reply))
    data = session.run()
    if name != "usage":
        data = session.merge()
    assert data["status"] == "done"
    assert len(session.requests) == calls
    assert len(session.board.comments) == 3


def test_no_step_creates_anything_twice_after_a_crash(start):
    """Each step is done, its result is lost, and it runs again."""
    replies = [writes(), SPLIT, *both_parts()]
    session = start(*[reply for reply in replies for _ in range(2)])
    while (data := load_run(session.id).data)["status"] != "done":
        run = load_run(session.id)
        if data["status"] == "waiting":
            session.github.merge()
            answer(run, session.workflow, "merged")
            continue
        steps = {step.name: step for step in session.workflow.steps(data["results"])}
        steps[data["step"]].action(Context(run, data["step"], FakeAgent(session._reply)))
        advance(load_run(session.id), session.workflow, FakeAgent(session._reply))
        assert load_run(session.id).data["status"] != "error"
    assert [pull["state"] for pull in session.github.pulls] == ["merged"] * 4
    assert len(session.board.cards) == 3
    assert len(session.board.comments) == 3


def test_the_end_checks_what_the_user_merged(parts):
    session = parts(*both_parts(), errors=[None, None, "criterion 1 failed"])
    session.run()
    session.github.merge()
    session.answer("merged")
    session.github.merge()
    data = session.answer("merged")
    assert (data["status"], data["step"]) == ("waiting", "final-check")
    assert "criterion 1 failed" in data["question"]["text"]
    assert session.board.saved.state != "finished"
    assert session.answer("retry")["step"] == "merge-release"
    assert session.merge()["status"] == "done"
    assert "Checks that failed: 1" in load_run(session.id).data["history"][-1]["summary"]


def test_the_end_needs_all_the_acceptance_tests(parts):
    session = parts(*both_parts())
    session.run()
    session.github.merge()
    session.answer("merged")
    session.github.merge()
    first = session.github._git("rev-parse", "develop~1")
    session.github._git("update-ref", "refs/heads/develop", first)
    data = session.answer("merged")
    assert data["step"] == "final-check"
    assert "test_part_2.py" in data["question"]["text"]


def test_a_run_cut_in_the_middle_of_an_agent_goes_on_to_the_end(parts):
    def cut(request):
        (request.workspace / "one.py").write_text("half")
        raise KeyboardInterrupt

    session = parts(writes_tests(1), cut, writes("one.py"), *both_parts()[2:])
    with pytest.raises(KeyboardInterrupt):
        session.run()
    assert load_run(session.id).data["running"]
    assert session.run()["step"] == "part-1-merge"
    session.github.merge()
    session.answer("merged")
    assert session.merge()["step"] == "merge-release"
    data = session.merge()
    assert data["status"] == "done"
    assert session.github._git("show", "main:one.py") == "x = 1"
    assert "interrupted" in [entry["event"] for entry in data["history"]]


# The branches.


@pytest.fixture
def release(parts):
    """A session that waits for the merge of the release."""
    session = parts(*both_parts())
    session.run()
    session.merge()
    assert session.merge()["step"] == "merge-release"
    return session


def test_the_release_has_what_was_checked_and_asks_for_a_merge_commit(release):
    pull = release.github.pulls[-1]
    assert (pull["branch"], pull["base"]) == ("release/rse-1-1", "main")
    assert pull["title"] == "chore: release RSE-1, Contador"
    question = load_run(release.id).data["question"]
    for text in (pull["body"], question["text"]):
        assert '"Create a merge commit", and not with a squash' in text
    assert list(question["options"]) == ["merged", "stop"]
    checked = load_run(release.id).data["results"]["final-check"]["commit"]
    for branch in ("develop", "release/rse-1-1"):
        assert release.github._git("rev-parse", branch) == checked


def test_the_card_is_only_done_after_the_release_is_merged(release):
    data = release.answer("merged")
    assert (data["status"], data["step"]) == ("waiting", "merge-release")
    assert "not merged yet" in data["question"]["text"]
    assert release.board.saved.state == "waiting"
    assert release.merge(squash=True)["status"] == "done"
    assert release.board.saved.state == "finished"


def test_what_reaches_develop_after_the_check_is_not_in_the_release(parts):
    session = parts(*both_parts())
    session.run()
    session.merge()
    session.github.merge()
    session.last_step = "release"
    session.answer("merged")
    checked = session.github._git("rev-parse", "develop")
    later = session.github._git("commit-tree", "develop^{tree}", "-p", "develop", "-m", "other")
    session.github._git("update-ref", "refs/heads/develop", later)
    session.last_step = None
    session.run()
    assert session.github._git("rev-parse", "release/rse-1-1") == checked


def test_an_old_run_ends_the_old_way(start):
    """It was created before `develop`, and everything still goes to the main branch."""
    session = start(writes(), SPLIT, *both_parts())
    session.make_old("create-repository")
    project = load_run(session.id).path / "work" / "project"
    git = ["git", "-C", str(project), "branch", "-m", "feature/rse-1-base", "chore/rse-1-base"]
    subprocess.run(git, check=True)
    session.last_step = None
    assert session.run()["step"] == "merge-base"
    session.merge()
    session.merge()
    assert session.merge()["status"] == "done"
    assert [(pull["branch"], pull["base"]) for pull in session.github.pulls] == [
        ("chore/rse-1-base", "main"),
        ("feat/rse-2-part-1", "main"),
        ("feat/rse-3-part-2", "main"),
    ]
    assert not session.github._git("branch", "--list", "develop", "release/*")
    assert "two.py" in session.github.files()
