"""A new feature in a new repository. For now it ends once the feature is split into parts."""

import re
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol

from workflows import spec
from workflows.engine import git
from workflows.engine.agent import MODELS, AgentReply, Level
from workflows.engine.flow import (
    Ask,
    Context,
    Done,
    Failed,
    FlowError,
    Outcome,
    Redo,
    Step,
    Stop,
    Workflow,
)
from workflows.engine.github import GitHub, PullRequest
from workflows.engine.linear import Card, Linear, read_key
from workflows.python_project import PythonProject, bad_library

SKILLS = Path(__file__).resolve().parent.parent / "skills"

WORKING = "In Progress"
WAITING = "In Review"

MAX_ROUNDS = 3
"""How often the user can ask for changes in the same pull request."""
MAX_PARTS = 10

_TEXT = {"type": "string", "minLength": 1}


def _list_of(*names: str) -> dict[str, Any]:
    item = {"type": "object", "properties": dict.fromkeys(names, _TEXT), "required": [*names]}
    return {"type": "array", "items": item}


_OPTION = {
    "name": _TEXT,
    "summary": _TEXT,
    "modules": _list_of("name", "responsibility"),
    "data": _TEXT,
    "libraries": _list_of("name", "reason"),
    "strengths": _TEXT,
    "weaknesses": _TEXT,
}
DESIGN_SCHEMA = {
    "type": "object",
    "properties": {
        "options": {
            "type": "array",
            "minItems": 2,
            "maxItems": 2,
            "items": {"type": "object", "properties": _OPTION, "required": list(_OPTION)},
        },
        "recommended": {"enum": [1, 2]},
        "reason": _TEXT,
    },
    "required": ["options", "recommended", "reason"],
}

SPLIT_SCHEMA = {
    "type": "object",
    "properties": {
        "parts": {
            "type": "array",
            "minItems": 1,
            "maxItems": MAX_PARTS,
            "items": {
                "type": "object",
                "properties": {
                    "title": _TEXT,
                    "description": _TEXT,
                    "criteria": {"type": "array", "minItems": 1, "items": {"type": "integer"}},
                    "level": {"enum": list(MODELS)},
                    "reason": _TEXT,
                },
                "required": ["title", "description", "criteria", "level", "reason"],
            },
        }
    },
    "required": ["parts"],
}


class Project(Protocol):
    """What the workflow needs to know about the kind of project it creates."""

    command: str
    protected: tuple[str, ...]

    def set_up(self, folder: Path, name: str, libraries: list[str]) -> None: ...

    def check(self, folder: Path, extra: dict[str, str] | None = None) -> str | None: ...


def skill(name: str) -> str:
    """The text of a skill, without the header that only the chat uses."""
    text = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
    return re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.DOTALL).strip()


def check(text: str, repository: str | None) -> None:
    """Refuse a bad start before anything is created."""
    try:
        spec.parse(text)
    except spec.SpecError as error:
        raise FlowError(str(error)) from error
    if not repository or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}", repository):
        raise FlowError("Give the name of the new repository with --repository.")


class NewFeature:
    """The steps, in order. Each one checks what exists before it creates something."""

    def __init__(self, linear: Callable[[], Linear], github: GitHub, project: Project):
        self._linear = linear
        self._github = github
        self._project = project

    def workflow(self) -> Workflow:
        return Workflow("new-feature", lambda results: self._steps(), check)

    def _steps(self) -> list[Step]:
        return [
            Step("read-card", "Read the card", "the script checks the card", self.read_card),
            Step(
                "approve-spec",
                "Approve the spec",
                "you decide if the work starts",
                self.approve_spec,
            ),
            Step(
                "publish-spec",
                "Save the spec",
                "the script writes the spec in the card",
                self.publish_spec,
            ),
            Step(
                "design",
                "Design",
                "an agent proposes two designs",
                self.design,
                corrected_by="design",
            ),
            Step(
                "choose-design",
                "Choose the design",
                "you pick one of the two",
                self.choose_design,
                corrected_by="design",
            ),
            Step(
                "publish-design",
                "Save the design",
                "the script writes your choice in the card",
                self.publish_design,
            ),
            Step(
                "create-repository",
                "Create the repository",
                "the script creates it, private, and installs the libraries",
                self.create_repository,
            ),
            Step("base", "Build the base", "an agent sets up the minimal project", self.base),
            Step(
                "check-base",
                "Check the base",
                "the script runs style, types and tests",
                self.check_base,
                corrected_by="base",
            ),
            Step(
                "publish-base",
                "Open the pull request of the base",
                "the script sends the work to GitHub",
                self.publish_base,
            ),
            Step(
                "merge-base",
                "Review the base",
                "you review and merge the pull request",
                self.merge_base,
                corrected_by="base",
            ),
            Step(
                "split",
                "Split the feature",
                "an agent splits the spec into parts",
                self.split,
                corrected_by="split",
            ),
            Step(
                "publish-parts",
                "Save the parts",
                "the script creates a subtask for each part",
                self.publish_parts,
            ),
        ]

    # From the card to the approved design.

    def read_card(self, context: Context) -> Outcome:
        card = self._linear().card(context.card)
        return Done({"title": card.title, "original": spec.original_request(card.description)})

    def approve_spec(self, context: Context) -> Outcome:
        if context.answer is None:
            return Ask(
                f"Do you approve this spec for {context.card.upper()}?\n"
                f"The code will go to a new private repository called {context.repository}.\n\n"
                f"{context.spec.strip()}",
                {"approve": "Write it in the card and start", "reject": "End the run"},
            )
        if context.answer.choice == "reject":
            return Stop(context.answer.note or "The spec was rejected.")
        return Done()

    def publish_spec(self, context: Context) -> Outcome:
        original = context.result("read-card")["original"]
        linear = self._linear()
        card = linear.card(context.card)
        linear.describe(card, spec.card_text(context.spec, original))
        linear.move(card, WORKING)
        return Done()

    def design(self, context: Context) -> Outcome:
        prompt = f"{skill('nagare-design')}\n\n# The approved spec\n\n{context.spec}"
        reply = _ask_agent(context, prompt, "complex", "design", data_schema=DESIGN_SCHEMA)
        if not isinstance(reply, AgentReply):
            return reply
        if len(reply.data["options"]) != 2 or reply.data["recommended"] not in (1, 2):
            return Failed("It needs two options and a recommendation.")
        names = [item["name"] for option in reply.data["options"] for item in option["libraries"]]
        bad = [name for name in names if bad_library(name)]
        if bad:
            return Failed(f"These are not plain package names, as PyPI writes them: {bad}.")
        return Done(reply.data)

    def choose_design(self, context: Context) -> Outcome:
        proposal = context.result("design")
        linear = self._linear()
        card = linear.card(context.card)
        if context.answer is None:
            linear.move(card, WAITING)
            return _ask_for_design(proposal)
        linear.move(card, WORKING)
        if context.answer.choice == "redo":
            return Redo(context.answer.note or "The user wants two different options.")
        return Done(proposal["options"][int(context.answer.choice) - 1])

    def publish_design(self, context: Context) -> Outcome:
        text = spec.card_text(
            context.spec, context.result("read-card")["original"], _design(context)
        )
        linear = self._linear()
        linear.describe(linear.card(context.card), text)
        return Done()

    # The base of the project.

    def create_repository(self, context: Context) -> Outcome:
        repository = self._github.create_repository(context.repository, context.run_id)
        folder = context.folder("project")
        git.clone(repository.clone_url, folder)
        git.start_branch(folder, _base_branch(context), repository.default_branch)
        libraries = [item["name"] for item in context.result("choose-design")["libraries"]]
        self._project.set_up(folder, context.repository, libraries)
        git.commit(folder, "chore: add the check and its settings")
        return Done(
            {"name": repository.full_name, "main": repository.default_branch},
            f"Created https://github.com/{repository.full_name}",
        )

    def base(self, context: Context) -> Outcome:
        self._start_branch(context, _base_branch(context))
        prompt = _task(context, "nagare-base")
        reply = self._ask_to_edit(context, prompt, "medium")
        if not isinstance(reply, AgentReply):
            return reply
        return Done({"notes": reply.summary}, reply.summary)

    def check_base(self, context: Context) -> Outcome:
        error = self._check(context)
        return Failed(error) if error else Done(summary="Style, types and tests passed.")

    def publish_base(self, context: Context) -> Outcome:
        card = self._linear().card(context.card)
        body = (
            f"The minimal project for [{card.code}]({card.url}), before the feature itself.\n\n"
            "The script checked style, types and tests.\n\n"
            f"## Notes of the agent, not checked\n\n{context.result('base')['notes']}\n"
        )
        return self._publish(context, _base_branch(context), "chore: set up the project", body)

    def merge_base(self, context: Context) -> Outcome:
        return self._wait_for_merge(
            context, context.result("publish-base"), self._linear().card(context.card)
        )

    # The parts.

    def split(self, context: Context) -> Outcome:
        prompt = _task(context, "nagare-split")
        self._start_branch(context, _base_branch(context))
        reply = _ask_agent(context, prompt, "complex", "project", data_schema=SPLIT_SCHEMA)
        if not isinstance(reply, AgentReply):
            return reply
        parts = reply.data["parts"]
        error = _wrong_split(parts, len(spec.parse(context.spec).criteria))
        if error:
            return Failed(error)
        lines = [
            f"{number}. {part['title']} ({part['level']}, {MODELS[part['level']]})"
            for number, part in enumerate(parts, start=1)
        ]
        return Done({"parts": parts}, "The parts:\n      " + "\n      ".join(lines))

    def publish_parts(self, context: Context) -> Outcome:
        linear = self._linear()
        feature = linear.card(context.card)
        criteria = spec.parse(context.spec).criteria
        cards = []
        for number, part in enumerate(context.result("split")["parts"], start=1):
            card = linear.create_subtask(
                feature,
                context.run_id,
                f"part-{number}",
                part["title"],
                spec.part_text(part, criteria, MODELS[part["level"]]),
            )
            cards.append({"code": card.code, "url": card.url})
        return Done({"cards": cards}, "Created " + ", ".join(card["code"] for card in cards))

    # What several steps share.

    def _start_branch(self, context: Context, branch: str) -> None:
        main = context.result("create-repository")["main"]
        git.start_branch(context.folder("project"), branch, main)

    def _ask_to_edit(self, context: Context, prompt: str, level: Level) -> AgentReply | Outcome:
        return _ask_agent(
            context, prompt, level, "project", can_edit=True, check_command=self._project.command
        )

    def _check(self, context: Context, extra: dict[str, str] | None = None) -> str | None:
        folder = context.folder("project")
        changed = git.restore(folder, self._project.protected)
        if changed:
            return f"These files cannot change, and were put back: {', '.join(changed)}."
        return self._project.check(folder, extra)

    def _publish(self, context: Context, branch: str, title: str, body: str) -> Outcome:
        folder = context.folder("project")
        git.commit(folder, title)
        git.push(folder, branch)
        repository = context.result("create-repository")
        pull = self._github.open_pull_request(
            repository["name"], branch, repository["main"], title, body
        )
        return Done({"number": pull.number, "url": pull.url}, f"Opened {pull.url}")

    def _wait_for_merge(self, context: Context, published: dict[str, Any], card: Card) -> Outcome:
        """Only GitHub says that the user approved. Their answer just makes the script look."""
        answer = context.answer
        if answer and answer.choice == "stop":
            return Stop(answer.note or "Stopped during the review.")
        name = context.result("create-repository")["name"]
        pull = self._github.pull_request(name, published["number"])
        linear = self._linear()
        if pull.state == "merged":
            linear.move(card, WORKING)
            return Done(summary=f"{pull.url} was merged.")
        if answer and answer.choice == "changes" and answer.note:
            linear.move(card, WORKING)
            return Redo(answer.note)
        linear.move(card, WAITING)
        return _ask_for_review(pull, context)


def build(linear: Callable[[], Linear], github: GitHub, project: Project) -> Workflow:
    """Create the workflow. `linear` opens the connection when a step needs it."""
    return NewFeature(linear, github, project).workflow()


def _base_branch(context: Context) -> str:
    return f"chore/{context.card}-base"


def _design(context: Context) -> str:
    return spec.design_text(context.result("choose-design"))


def _task(context: Context, name: str) -> str:
    return f"{skill(name)}\n\n# The approved spec\n\n{context.spec}\n\n{_design(context)}"


def _ask_agent(
    context: Context, prompt: str, level: Level, folder: str, **options: Any
) -> AgentReply | Outcome:
    """Call an agent. If it did not finish, return the question or the end instead."""
    if context.answer:
        if context.answer.choice == "stop":
            return Stop(context.answer.note or "Stopped by the user.")
        if context.answer.note:
            prompt += f"\n\n# The user answered\n\n{context.answer.note}"
    reply = context.ask_agent(prompt, level, context.folder(folder), **options)
    return reply if reply.status == "done" else _ask_about(reply)


def _wrong_split(parts: list[dict[str, Any]], total: int) -> str | None:
    """Every criterion must be completed by exactly one part."""
    used = sorted(number for part in parts for number in part["criteria"])
    expected = list(range(1, total + 1))
    if used == expected and all(part["criteria"] for part in parts):
        return None
    return (
        f"Each criterion, from 1 to {total}, must be in exactly one part, and each part needs "
        f"at least one. The parts have: {[part['criteria'] for part in parts]}."
    )


def _ask_for_review(pull: PullRequest, context: Context) -> Ask:
    text = f"Review the pull request and merge it on GitHub: {pull.url}"
    if pull.state == "closed":
        text += "\nIt was closed without a merge. Reopen it on GitHub to continue."
    elif context.answer and context.answer.choice == "merged":
        text += "\nGitHub says it was not merged yet."
    elif context.answer and context.answer.choice == "changes":
        text += "\nTo ask for changes, say what has to change in the note."
    options = {"merged": "I merged it"}
    if context.rounds < MAX_ROUNDS:
        options["changes"] = "Ask for changes, described in your note"
    else:
        text += (
            f"\nIt already had {MAX_ROUNDS} rounds of changes. That usually means a problem in the "
            "spec or in the design. Merge it, change the branch yourself or end the run."
        )
    return Ask(text, options | {"stop": "End the run"})


def _ask_about(reply: AgentReply) -> Ask:
    problem = "cannot finish" if reply.status == "stuck" else "needs to go beyond the spec"
    return Ask(
        f"The agent says it {problem}:\n{reply.summary}",
        {"retry": "Try again, with your note", "stop": "End the run"},
    )


def _ask_for_design(proposal: dict[str, Any]) -> Ask:
    first, second = proposal["options"]
    texts = [
        spec.design_text(option, f"## Option {number}")
        for number, option in enumerate(proposal["options"], start=1)
    ]
    return Ask(
        "Which design do you choose?\n\n"
        + "\n\n".join(texts)
        + f"\n\nThe agent recommends option {proposal['recommended']}: {proposal['reason']}",
        {"1": first["name"], "2": second["name"], "redo": "Ask for other options, with your note"},
    )


WORKFLOW = build(lambda: Linear(read_key()), GitHub(), PythonProject())
