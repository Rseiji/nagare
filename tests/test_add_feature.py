"""A feature in a project that already exists, with fake agents and a real git."""

import subprocess

import pytest

from benchmarks.fakes import FakeBoard, FakeGitHub
from tests.test_new_feature import (
    PARTS,
    PROPOSAL,
    SPEC,
    SPLIT,
    Session,
    identity,  # noqa: F401
    option,
    writes,
)
from workflows.add_feature import workflow as add_feature
from workflows.engine.agent import AgentReply, FakeAgent
from workflows.engine.config import Branches
from workflows.engine.flow import Context, FlowError, advance, answer, first_step
from workflows.engine.state import create_run, load_run

OLD = {
    "app.py": "x = 1\n",
    "pyproject.toml": "[project]\n",
    "tests/test_app.py": "def test_x():\n    assert True\n",
}


class FakeExisting:
    """Installs nothing. Its check gives the answers of a list, and then passes."""

    command = "check"

    def __init__(self, *errors):
        self.errors = list(errors)
        self.extras = []
        self.installs = 0

    def study(self, folder, acceptance):
        assert (folder / "app.py").is_file()
        return {
            "commands": [["ruff", "check", "."], ["pytest", "-q"]],
            "acceptance": acceptance,
            "left_out": [{"name": "mypy .", "reason": "Found 3 errors"}],
            "failing": ["tests/test_net.py::test_it"],
            "tests": "12",
        }

    def install(self, folder, facts):
        self.installs += 1

    def add_libraries(self, folder, libraries):
        if libraries:
            (folder / "requirements.txt").write_text("\n".join(libraries))

    def check(self, folder, facts, extra=None):
        self.extras.append(extra)
        return self.errors.pop(0) if self.errors else None


class ExistingSession(Session):
    def __init__(self, folder, *replies, project=None):
        self.board = FakeBoard()
        self.github = FakeGitHub(folder)
        self.github.create_repository("contador", "someone")
        copy = folder / "seed"
        for arguments in (
            ["clone", "-q", self.github.remote, copy],
            ["-C", copy, "switch", "-q", "-C", "main"],
        ):
            subprocess.run(["git", *arguments], check=True, capture_output=True)
        for name, text in OLD.items():
            (copy / name).parent.mkdir(exist_ok=True)
            (copy / name).write_text(text)
        for arguments in (
            ["add", "-A"],
            ["commit", "-qm", "old"],
            ["push", "-q", "origin", "main"],
        ):
            subprocess.run(["git", "-C", copy, *arguments], check=True, capture_output=True)
        self.project = project or FakeExisting()
        self.workflow = add_feature.build(
            lambda: self.board, self.github, self.project, lambda: self.branches
        )
        self.requests = []
        self.reviewed, self.reviews = [], []
        self.replies = [AgentReply("done", "ok", PROPOSAL), SPLIT, *replies]
        self.last_step = None
        self.id = create_run(
            self.workflow.name, "RSE-1", SPEC, first_step(self.workflow), "contador"
        ).id

    def to_the_parts(self):
        self.run()
        self.answer("approve")
        return self.answer("1")


@pytest.fixture
def start(tmp_path):
    return lambda *replies, **options: ExistingSession(tmp_path, *replies, **options)


def writes_tests(number):
    return writes(
        f"tests/acceptance/test_rse_1_1_part_{number}.py",
        f"def test_criterion_{number}_works():\n    assert True\n",
    )


def part(number, file):
    return [writes_tests(number), writes(file)]


def test_the_user_sees_how_the_project_is_checked_before_anything_changes(start):
    session = start()
    session.github.private = False
    data = session.run()
    text = data["question"]["text"]
    assert (data["status"], data["step"]) == ("waiting", "approve-spec")
    for expected in (
        "me/contador, which already exists",
        "It is public",
        "`ruff check .`",
        "12 that pass today",
        "`mypy .` (Found 3 errors)",
        "tests/test_net.py::test_it",
    ):
        assert expected in text
    assert (session.board.states, session.requests, session.github.pulls) == ([], [], [])


def test_there_is_no_base_and_the_agents_see_the_project(start):
    session = start(*part(1, "one.py"))
    data = session.to_the_parts()
    assert (data["status"], data["step"]) == ("waiting", "part-1-merge")
    design, split, tests, work = session.requests
    assert design.workspace.name == split.workspace.name == work.workspace.name == "project"
    assert (design.can_edit, split.can_edit) == (False, False)
    assert tests.workspace != work.workspace
    for request in session.requests:
        assert "# This project already exists" in request.prompt
        assert "12 that pass today" in request.prompt
    (pull,) = session.github.pulls
    assert "`ruff check`, the old tests and these criteria" in pull["body"]
    file = "tests/acceptance/test_rse_1_1_part_1.py"
    assert session.github.files(pull["branch"]) == sorted([*OLD, "one.py", file])
    assert session.github._git("show", f"{pull['branch']}:{file}").startswith("# fmt: off\n")
    assert session.github.files() == sorted(OLD)


def test_the_whole_feature(start):
    session = start(*part(1, "one.py"), *part(2, "two.py"))
    session.to_the_parts()
    session.github.merge()
    session.answer("merged")
    data = session.merge()
    assert data["step"] == "merge-feature"
    assert session.github.files() == sorted(OLD)
    data = session.merge()
    assert data["status"] == "done"
    assert session.board.saved.state == "finished"
    assert "https://github.com/me/contador" in data["history"][-1]["summary"]
    assert {*OLD, "one.py", "two.py"} < set(session.github.files())


def changes_old_test(text="def test_x():\n    assert 1\n"):
    return writes("tests/test_app.py", text)


def test_an_old_test_only_changes_after_the_user_accepts(start):
    session = start(writes_tests(1), changes_old_test())
    data = session.to_the_parts()
    assert (data["status"], data["step"]) == ("waiting", "part-1-check")
    assert "tests/test_app.py" in data["question"]["text"]
    assert "+    assert 1" in data["question"]["text"]
    assert session.project.extras == []
    assert session.board.saved.state == "waiting"

    data = session.answer("allow")
    assert data["step"] == "part-1-merge"
    (pull,) = session.github.pulls
    assert "as you approved\n\n- `tests/test_app.py`" in pull["body"]


def test_a_refused_change_is_put_back_and_the_agent_tries_again(start):
    def again(request):
        assert (request.workspace / "tests/test_app.py").read_text() == OLD["tests/test_app.py"]
        assert not (request.workspace / "conftest.py").exists()
        return writes("one.py")(request)

    def both(request):
        writes("conftest.py", "")(request)
        return changes_old_test()(request)

    session = start(writes_tests(1), both, again)
    data = session.to_the_parts()
    assert "conftest.py, tests/test_app.py" in data["question"]["text"]
    data = session.answer("refuse", "keep the old behavior")
    assert data["step"] == "part-1-merge"
    assert "keep the old behavior" in session.requests[-1].feedback
    assert "as you approved" not in session.github.pulls[0]["body"]


def test_an_approval_is_only_for_that_change(start):
    same, other = changes_old_test(), changes_old_test("def test_x():\n    pass\n")
    project = FakeExisting("error 1", "error 2")
    session = start(writes_tests(1), same, same, other, project=project)
    session.to_the_parts()
    data = session.answer("allow")
    assert data["step"] == "part-1-check"
    assert "+    pass" in data["question"]["text"]
    assert len(session.project.extras) == 2


def test_the_user_can_end_the_run_when_an_old_test_changes(start):
    session = start(writes_tests(1), changes_old_test())
    session.to_the_parts()
    assert session.answer("stop")["status"] == "stopped"
    assert session.github.pulls == []


def test_the_libraries_of_the_design_need_no_second_approval(start):
    design = {**PROPOSAL, "options": [option("One"), option("Two")]}
    design["options"][0]["libraries"] = [{"name": "rich", "reason": "x"}]
    session = start(*part(1, "one.py"))
    session.replies[0] = AgentReply("done", "ok", design)
    data = session.to_the_parts()
    assert data["step"] == "part-1-merge"
    branch = session.github.pulls[0]["branch"]
    assert session.github._git("show", f"{branch}:requirements.txt") == "rich"


@pytest.mark.parametrize(
    ("name", "change", "expected"),
    [
        ("tests/test_app.py", "M", True),
        ("tests/data/a.json", "D", True),
        ("src/app/test_x.py", "M", True),
        ("tests/test_new.py", "A", False),
        ("tests/conftest.py", "A", True),
        ("pytest.ini", "A", True),
        ("sub/pyproject.toml", "M", True),
        (".github/workflows/ci.yml", "M", True),
        ("requirements/dev.txt", "M", True),
        ("app.py", "M", False),
        ("README.md", "M", False),
        ("contest.py", "M", False),
    ],
)
def test_what_needs_approval(name, change, expected):
    assert add_feature.needs_approval(name, change) is expected


@pytest.mark.parametrize("repository", [None, "", "a/b/c", "-x", "a b"])
def test_the_repository_is_required(repository):
    with pytest.raises(FlowError, match="--repository"):
        add_feature.check(SPEC, repository)


def test_the_repository_may_have_an_owner():
    add_feature.check(SPEC, "contador")
    add_feature.check(SPEC, "me/contador")


def test_no_step_creates_anything_twice_after_a_crash(start):
    """Each step is done, its result is lost, and it runs again."""
    session = start()
    replies = [session.replies[0], SPLIT, *part(1, "one.py"), *part(2, "two.py")]
    session.replies = [reply for reply in replies for _ in range(2)]
    while (data := load_run(session.id).data)["status"] != "done":
        run = load_run(session.id)
        if data["status"] == "waiting":
            choice = {"approve-spec": "approve", "choose-design": "1"}.get(data["step"], "merged")
            if choice == "merged":
                session.github.merge()
            answer(run, session.workflow, choice)
            continue
        steps = {step.name: step for step in session.workflow.steps(data["results"])}
        if data["step"] not in ("approve-spec", "choose-design"):
            steps[data["step"]].action(Context(run, data["step"], FakeAgent(session._reply)))
        advance(load_run(session.id), session.workflow, FakeAgent(session._reply))
        assert load_run(session.id).data["status"] != "error", load_run(session.id).data["message"]
    assert [pull["state"] for pull in session.github.pulls] == ["merged"] * 3
    assert len(session.board.cards) == 3


@pytest.mark.parametrize(
    ("tests", "files", "level"),
    [
        ("12", ["app.py"], "simple"),
        ("12", ["app.py", "tests/test_new.py"], "simple"),
        ("12", ["app.py", "tests/test_app.py"], "medium"),
        ("12", ["app.py", "pyproject.toml"], "complex"),
        ("12", ["app.py", "pyproject.toml (muda)"], "complex"),
        ("0", ["app.py"], "medium"),
    ],
)
def test_what_protects_the_project_raises_the_level(start, tests, files, level):
    class Project(FakeExisting):
        def study(self, folder, acceptance):
            return {**super().study(folder, acceptance), "tests": tests}

    session = start(*part(1, "one.py"), project=Project())
    parts = [{**PARTS[0], "modules": files}, PARTS[1]]
    session.replies[1] = AgentReply("done", "ok", {"parts": parts})
    data = session.to_the_parts()
    assert data["results"]["split"]["parts"][0]["level"] == level


def branches(session):
    return session.github._git("branch", "--format=%(refname:short)").splitlines()


def test_the_branch_of_the_feature_is_only_created_after_the_design(start):
    session = start(*part(1, "one.py"))
    assert "go to the branch feature/rse-1-1" in session.run()["question"]["text"]
    session.answer("approve")
    assert branches(session) == ["main"]
    session.last_step = "split"
    session.answer("1")
    assert branches(session) == ["feature/rse-1-1", "main"]


def test_other_work_in_the_main_branch_is_kept_and_checked(start):
    """The main branch moves during the feature, and can have any name."""
    session = start(*part(1, "one.py"), *part(2, "two.py"))
    github = session.github
    github.rename_main("trunk")
    session.to_the_parts()
    blob = github._git("hash-object", "-w", str(github.remote / "HEAD"))
    made = subprocess.run(
        ["git", "-C", github.remote, "mktree"],
        input=github._git("ls-tree", "trunk") + f"\n100644 blob {blob}\tother.py\n",
        check=True,
        capture_output=True,
        text=True,
    )
    commit = github._git("commit-tree", made.stdout.strip(), "-p", "trunk", "-m", "other")
    github._git("update-ref", "refs/heads/trunk", commit)
    session.merge()
    assert session.merge()["step"] == "merge-feature"
    assert "other.py" not in github.files("feature/rse-1-1")
    data = session.merge()
    assert data["status"] == "done"
    assert {"one.py", "two.py", "other.py"} <= set(github.files("trunk"))
    project = load_run(session.id).path / "work" / "project"
    assert (project / "other.py").is_file()
    assert session.targets()[-1] == ("feature/rse-1-1", "trunk")


def test_without_the_branch_each_part_goes_to_main(start, monkeypatch):
    monkeypatch.setattr(ExistingSession, "branches", Branches(False, False))
    session = start(*part(1, "one.py"), *part(2, "two.py"))
    session.to_the_parts()
    session.merge()
    assert session.merge()["status"] == "done"
    assert session.targets() == [("feat/rse-2-part-1", "main"), ("feat/rse-3-part-2", "main")]


def test_the_script_merges_the_parts_but_still_asks_about_an_old_test(start, monkeypatch):
    monkeypatch.setattr(ExistingSession, "branches", Branches(True, True))
    session = start(writes_tests(1), changes_old_test(), *part(2, "two.py"))
    data = session.to_the_parts()
    assert (data["status"], data["step"]) == ("waiting", "part-1-check")
    data = session.answer("allow")
    assert (data["status"], data["step"]) == ("waiting", "merge-feature")
    assert session.github.files() == sorted(OLD)
    assert session.merge()["status"] == "done"
