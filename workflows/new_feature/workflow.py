"""A new feature in a new repository, from the card to the last merge."""

import ast
import re
import shutil
from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import Any, Protocol

from workflows.engine import board_factory, config, git, review, verify
from workflows.engine.agent import AgentReply, Level
from workflows.engine.board import Board, Stage
from workflows.engine.config import Branches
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
from workflows.engine.github import CREATES, FEATURE, MERGES, GitHub, GitHubError, PullRequest
from workflows.engine.github import NEEDS as GITHUB_NEEDS
from workflows.engine.review import Document
from workflows.new_feature import levels, spec, usage
from workflows.new_feature.python_project import PythonProject, bad_library

ROOT = Path(__file__).resolve().parents[2]
# In the repository the skills are beside the workflows. Installed, they are in the folder above.
SKILLS = next(path for path in (ROOT / "skills", ROOT.parent / "skills") if path.is_dir())


MAX_TITLE = 60
"""Of a part. It is also the title of its card and of its pull request."""

DECISIONS = {"include": "Accepted", "ignore": "Do not do", "later": "Left for later, do not do"}

AUTHORS = ("design", "split", "build")
"""The tasks that write what a reviewer reads. Who builds can write a change to the spec."""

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
            "items": {
                "type": "object",
                "properties": {
                    "title": _TEXT,
                    "description": _TEXT,
                    "criteria": {"type": "array", "minItems": 1, "items": {"type": "integer"}},
                    "modules": {"type": "array", "minItems": 1, "items": _TEXT},
                    **{name: {"type": "boolean"} for name in levels.QUESTIONS},
                    "reason": _TEXT,
                },
                "required": [
                    *("title", "description", "criteria", "modules"),
                    *levels.QUESTIONS,
                    "reason",
                ],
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
    """The steps, in order. Each one checks what exists before it creates something.

    The workflow for a project that already exists changes some of them, in `add_feature`.
    """

    def __init__(
        self,
        board: Callable[[], Board],
        github: GitHub,
        project: Project,
        branches: Callable[[], Branches] = lambda: Branches(False, False),
    ):
        self._board = board
        self._github = github
        self._project = project
        self._branches = branches

    def workflow(self) -> Workflow:
        return Workflow("new-feature", self._steps, check, self._needs, AUTHORS)

    def _needs(self) -> tuple[tuple[str, str], ...]:
        """What it does outside. The names of the board depend on the one that is configured."""
        return (*board_factory.needs(), *GITHUB_NEEDS, *CREATES, *self._merges())

    def _merges(self) -> tuple[tuple[str, str], ...]:
        return MERGES if self._branches().merge_parts else ()

    def _steps(self, results: dict[str, Any]) -> list[Step]:
        return [
            Step("read-card", "Read the card", "the script checks the card", self.read_card),
            *self._step_of_review(results, "spec"),
            *self._steps_to_design(results),
            *self._steps_of_base(results),
            *self._steps_to_build(results),
        ]

    def _step_of_review(self, results: dict[str, Any], name: str) -> list[Step]:
        """A run that started before the reviewer existed ends without it."""
        if "read-card" in results and not results["read-card"].get("verify"):
            return []
        what = {
            "spec": f"the {self._spec_name}, before you read it",
            "design": "the two designs, before you choose",
            "split": "the parts, before they become cards",
        }[name]
        return [
            Step(
                f"verify-{name}",
                f"Verify the {self._spec_name if name == 'spec' else name}",
                f"another agent looks for mistakes in {what}",
                partial(self.verify_document, name),
            )
        ]

    def _steps_to_design(self, results: dict[str, Any]) -> list[Step]:
        return [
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
            *self._step_of_review(results, "design"),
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
        ]

    def _steps_of_base(self, results: dict[str, Any]) -> list[Step]:
        return [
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
                *_merge_text("the base", results),
                self.merge_base,
                corrected_by="base",
            ),
        ]

    def _steps_to_build(self, results: dict[str, Any]) -> list[Step]:
        steps = [
            Step(
                "split",
                "Split the feature",
                "an agent splits the spec into parts",
                self.split,
                corrected_by="split",
            ),
            *self._step_of_review(results, "split"),
            Step(
                "publish-parts",
                "Save the parts",
                "the script creates a subtask for each part",
                self.publish_parts,
            ),
        ]
        # The parts are only known after the split.
        for number, part in enumerate(results.get("split", {}).get("parts", []), start=1):
            steps += self._steps_of_part(number, part["title"], results)
        return [
            *steps,
            Step(
                "final-check",
                "Check the whole feature",
                "the script tests every criterion in what you merged",
                self.final_check,
            ),
            *(self._steps_of_feature() if _feature_branch(results.get("read-card", {})) else []),
            Step("finish", "Finish", "the script closes the card", self.finish),
        ]

    def _steps_of_feature(self) -> list[Step]:
        return [
            Step(
                "publish-feature",
                "Open the pull request of the feature",
                "the script opens one pull request with all the parts",
                self.publish_feature,
            ),
            Step(
                "merge-feature",
                "Review the feature",
                "you merge the whole feature",
                self.merge_feature,
            ),
            Step(
                "check-main",
                "Check the main branch",
                "the script tests every criterion again, with the other work that is there",
                self.check_main,
            ),
        ]

    def _steps_of_part(self, number: int, title: str, results: dict[str, Any]) -> list[Step]:
        name = f"part-{number}"
        return [
            Step(
                f"{name}-start",
                f"Start part {number}",
                f"the script prepares: {title}",
                partial(self.start_part, number),
            ),
            Step(
                f"{name}-tests",
                f"Write the tests of part {number}",
                "an agent turns the criteria into tests",
                partial(self.write_tests, number),
                corrected_by=f"{name}-tests",
            ),
            Step(
                f"{name}-work",
                f"Build part {number}",
                "another agent implements it, without seeing those tests",
                partial(self.build_part, number),
            ),
            Step(
                f"{name}-check",
                f"Check part {number}",
                "the script runs style, types, tests and the criteria",
                partial(self.check_part, number),
                corrected_by=f"{name}-work",
            ),
            Step(
                f"{name}-publish",
                f"Open the pull request of part {number}",
                "the script sends the work to GitHub",
                partial(self.publish_part, number),
            ),
            Step(
                f"{name}-merge",
                *_merge_text(f"part {number}", results),
                partial(self.merge_part, number),
                corrected_by=f"{name}-work",
            ),
        ]

    # From the card to the approved design.

    def read_card(self, context: Context) -> Outcome:
        card = self._board().card(context.card)
        # Saved here, so a change in the settings does not move a run that already started.
        branches = self._branches()
        branch = f"{FEATURE}{context.run_id}" if branches.feature else None
        return Done(
            {
                "title": card.title,
                "original": spec.original_request(card.description),
                "feature_branch": branch,
                "merge_parts": branches.merge_parts,
                "verify": True,
            }
        )

    def verify_document(self, name: str, context: Context) -> Outcome:
        if name != "spec" and context.answer:
            self._move(context.card, Stage.WORKING)
        outcome = review.check(context, self._document(context, name), skill("nagare-verify"))
        # Nothing is written in the board before the user approves the spec.
        if name != "spec" and isinstance(outcome, Ask):
            self._move(context.card, Stage.WAITING)
        return outcome

    _spec_name = "spec"
    _spec_kind = "spec"

    def _document(self, context: Context, name: str) -> Document:
        """What the reviewer receives. It is never the conversation of who wrote it."""
        text = self._document_text(context, name)
        project = self._copy_to_verify(context, name)
        if name == "spec":
            card = context.result("read-card")
            request = card["original"] or "The card has only a title. The user said the rest."
            attachments = {"The original request": f"{card['title']}\n\n{request}"}
            return Document(
                name, self._spec_kind, text, attachments, context.author_model, project=project
            )
        attachments = {"The approved spec": context.spec}
        if name == "split":
            attachments["The chosen design"] = _design(context)
        decided = [*review.decided(context), *self._requests(context, name)]
        if decided:
            attachments["What the user decided"] = "\n".join(f"- {line}" for line in decided)
        return Document(name, name, text, attachments, context.model_of(name), name, project)

    def _document_text(self, context: Context, name: str) -> str:
        if name == "spec":
            return context.spec
        if name == "design":
            return spec.proposal_text(context.result("design"))
        return spec.split_text(context.result("split")["parts"], spec.parse(context.spec).criteria)

    def _copy_to_verify(self, context: Context, name: str) -> Path | None:
        """A new project has nothing to show before its base."""
        return context.folder("project") if name == "split" else None

    def _requests(self, context: Context, name: str) -> list[str]:
        """What the user asked while the document was written, outside the decisions."""
        steps = (name, "choose-design") if name == "design" else (name,)
        return [f"The user asked: {' '.join(note.split())}" for note in context.notes(*steps)]

    def _to_correct(self, context: Context, name: str) -> str:
        text = review.to_correct(context, name)
        asked = self._requests(context, name) if text else []
        if asked:
            text += "\n\n# What the user asked before\n\n" + "\n".join(f"- {x}" for x in asked)
        return f"\n\n{text}" if text else ""

    def _require(self, context: Context, *names: str) -> None:
        """The lock. What is created from here on comes from texts that were verified."""
        if not _verifies(context):
            return
        for name in names:
            review.require(context, name, self._document_text(context, name))
        if "design" in names and (
            context.result("choose-design") not in context.result("design")["options"]
        ):
            raise FlowError("The design in use is not one of the two that were verified.")
        for decision in _decisions(context):
            if decision["choice"] == "include":
                review.require_change(context, _describe_decision(decision))

    def approve_spec(self, context: Context) -> Outcome:
        if context.answer is None:
            return Ask(
                f"Do you approve this spec for {context.card.upper()}?\n"
                f"{self._place(context)}\n\n"
                f"{review.left(context, 'spec')}"
                f"{context.spec.strip()}",
                {"approve": "Write it in the card and start", "reject": "End the run"},
            )
        if context.answer.choice == "reject":
            return Stop(context.answer.note or "The spec was rejected.")
        return Done()

    def _place(self, context: Context) -> str:
        """Where the code goes, for the user to approve."""
        text = f"The code will go to a new private repository called {context.repository}."
        return text + self._about_branch(context)

    def _about_branch(self, context: Context) -> str:
        branch = _feature_branch(context.result("read-card"))
        if not branch:
            return ""
        who = "the script merges them" if _merges_parts(context) else "you merge each one"
        return (
            f" The pull requests of the parts go to the branch {branch}, and {who}. The last one "
            "takes the whole feature to the main branch, and only you merge it."
        )

    def publish_spec(self, context: Context) -> Outcome:
        self._require(context, "spec")
        original = context.result("read-card")["original"]
        board = self._board()
        card = board.card(context.card)
        board.describe(card, spec.card_text(context.spec, original, changes=_changes(context)))
        board.move(card, Stage.WORKING)
        return Done()

    def design(self, context: Context) -> Outcome:
        prompt = (
            f"{self._skill(context, 'nagare-design')}\n\n# The approved spec\n\n{context.spec}"
            f"{decided_text(context)}{self._to_correct(context, 'design')}"
        )
        folder = self._design_folder(context)
        reply = ask_agent(
            context,
            prompt,
            "design",
            folder,
            data_schema=review.schema(context, "design", DESIGN_SCHEMA),
            reviewed=review.correction(context, "design"),
        )
        if not isinstance(reply, AgentReply):
            return reply
        if len(reply.data["options"]) != 2 or reply.data["recommended"] not in (1, 2):
            return Failed("It needs two options and a recommendation.")
        names = [item["name"] for option in reply.data["options"] for item in option["libraries"]]
        bad = [name for name in names if bad_library(name)]
        if bad:
            return Failed(f"These are not plain package names, as PyPI writes them: {bad}.")
        error = review.take_answers(context, "design", reply.data)
        return Failed(error) if error else Done(reply.data)

    def _design_folder(self, context: Context) -> str:
        """What the agent sees while it designs. A new project has nothing to see."""
        return "design"

    def choose_design(self, context: Context) -> Outcome:
        proposal = context.result("design")
        board = self._board()
        card = board.card(context.card)
        if context.answer is None:
            board.move(card, Stage.WAITING)
            return _ask_for_design(proposal, review.left(context, "design"))
        board.move(card, Stage.WORKING)
        if context.answer.choice == "redo":
            review.restart(context, "design")
            return Redo(context.answer.note or "The user wants two different options.")
        return Done(proposal["options"][int(context.answer.choice) - 1])

    def publish_design(self, context: Context) -> Outcome:
        board = self._board()
        board.describe(board.card(context.card), self._card_text(context))
        return Done()

    def _card_text(self, context: Context) -> str:
        """What the card should say now, with the changes the user agreed to."""
        original = context.result("read-card")["original"]
        return spec.card_text(context.spec, original, _design(context), _changes(context))

    # The base of the project.

    def create_repository(self, context: Context) -> Outcome:
        self._require(context, "spec", "design")
        repository = self._github.create_repository(context.repository, context.run_id)
        folder = context.folder("project")
        git.clone(repository.clone_url, folder)
        name, main = repository.full_name, repository.default_branch
        base = self._open_feature_branch(context, name, main)
        git.start_branch(folder, _base_branch(context), base)
        libraries = [item["name"] for item in context.result("choose-design")["libraries"]]
        self._project.set_up(folder, context.repository, libraries)
        git.commit(folder, "chore: add the check and its settings")
        return Done(
            {"name": name, "main": main},
            f"Created https://github.com/{name}",
        )

    def _open_feature_branch(self, context: Context, name: str, main: str) -> str:
        """Create the branch of the feature, if the run has one. Return where the work goes."""
        branch = _feature_branch(context.result("read-card"))
        if not branch:
            return main
        folder = context.folder("project")
        git.open_base(folder, main)
        self._github.create_branch(name, branch, git.current_commit(folder))
        return branch

    def base(self, context: Context) -> Outcome:
        self._start_branch(context, _base_branch(context))
        prompt = self._task(context, "nagare-base")
        reply = self._ask_to_edit(context, prompt, "base")
        if not isinstance(reply, AgentReply):
            return reply
        return Done({"notes": reply.summary}, reply.summary)

    def check_base(self, context: Context) -> Outcome:
        error = self._check(context)
        return Failed(error) if error else Done(summary="Style, types and tests passed.")

    def publish_base(self, context: Context) -> Outcome:
        card = self._board().card(context.card)
        body = (
            f"The minimal project for [{card.code}]({card.url}), before the feature itself.\n\n"
            "The script checked style, types and tests.\n\n"
            f"## Notes of the agent, not checked\n\n{context.result('base')['notes']}\n"
        )
        return self._publish(context, _base_branch(context), "chore: set up the project", body)

    def merge_base(self, context: Context) -> Outcome:
        return self._wait_for_merge(context, context.result("publish-base"))

    # The parts.

    def split(self, context: Context) -> Outcome:
        prompt = self._task(context, "nagare-split") + self._to_correct(context, "split")
        self._show_base(context)
        reply = ask_agent(
            context,
            prompt,
            "split",
            "project",
            data_schema=review.schema(context, "split", _split_schema(context.limits.parts)),
            reviewed=review.correction(context, "split"),
        )
        if not isinstance(reply, AgentReply):
            return reply
        parts = reply.data["parts"]
        error = _wrong_split(parts, len(spec.parse(context.spec).criteria))
        error = error or _without_module(parts, context.result("choose-design"))
        error = error or review.take_answers(context, "split", reply.data)
        if error:
            return Failed(error)
        lines, leveled = [], []
        for number, part in enumerate(parts, start=1):
            level, why = levels.classify(part, self._risks(context, part))
            leveled.append({**part, "level": level, "reason": f"{why}. {part['reason']}"})
            model = context.agent_for("build", level).model
            lines.append(f"{number}. {part['title']} ({level}, {model}): {why}")
        return Done({"parts": leveled}, "The parts:\n      " + "\n      ".join(lines))

    def _risks(self, context: Context, part: dict[str, Any]) -> list[str]:
        """What the script can see by itself that makes a part risky."""
        return []

    def _show_base(self, context: Context) -> None:
        self._start_branch(context, _base_branch(context))

    def publish_parts(self, context: Context) -> Outcome:
        self._require(context, "spec", "design", "split")
        board = self._board()
        feature = board.card(context.card)
        if context.documents.get("split", {}).get("decisions"):
            # The user decided something after the design was saved there.
            board.describe(feature, self._card_text(context))
        criteria = spec.parse(context.spec).criteria
        cards = []
        for number, part in enumerate(context.result("split")["parts"], start=1):
            card = board.create_subtask(
                feature,
                context.run_id,
                f"part-{number}",
                part["title"],
                spec.part_text(part, criteria, context.agent_for("build", part["level"]).model),
            )
            cards.append({"code": card.code, "url": card.url})
        return Done({"cards": cards}, "Created " + ", ".join(card["code"] for card in cards))

    # Each part, from its tests to the merge.

    def start_part(self, number: int, context: Context) -> Outcome:
        self._require(context, "spec", "design", "split")
        board = self._board()
        feature = board.card(context.card)
        if context.answer and context.answer.choice == "stop":
            return Stop(context.answer.note or "Stopped because the card changed.")
        if not context.answer and not spec.same_text(feature.description, self._card_text(context)):
            board.move(feature, Stage.WAITING)
            return Ask(
                f"The text of {feature.code} changed in the board after you approved it. "
                "The agents only follow the approved one.",
                {"keep": "Continue with what was approved", "stop": "End the run"},
            )
        board.move(feature, Stage.WORKING)
        board.move(board.card(_part_card(context, number)["code"]), Stage.WORKING)
        self._start_branch(context, _part_branch(context, number))
        return Done(self._prepare_part(context))

    def _prepare_part(self, context: Context) -> dict[str, Any]:
        """What is left to do in the branch of a part before the agents work in it."""
        return {}

    def write_tests(self, number: int, context: Context) -> Outcome:
        """The agent works on another copy, and only its file of tests is kept."""
        part = _part(context, number)
        file = self._tests_file(context, number)
        copy = context.folder(f"tests-{number}")
        shutil.rmtree(copy)
        project = context.folder("project")
        for name in git.files(project):
            (copy / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(project / name, copy / name, follow_symlinks=False)
        numbers = ", ".join(str(criterion) for criterion in sorted(part["criteria"]))
        prompt = (
            f"{self._task(context, 'nagare-acceptance')}\n\n{_part_text(context, number)}\n\n"
            f"Write the tests of the criteria {numbers} in `{file}`."
        )
        reply = ask_agent(context, prompt, "tests", copy.name, part["level"], can_edit=True)
        if not isinstance(reply, AgentReply):
            return reply
        path = copy / file
        text = path.read_text(encoding="utf-8") if path.is_file() else ""
        error = wrong_tests(text, part["criteria"])
        return (
            Failed(f"{file}: {error}")
            if error
            else Done({"text": self._header + text}, reply.summary)
        )

    def build_part(self, number: int, context: Context) -> Outcome:
        answer = context.answer
        if answer and answer.choice in ("ignore", "later", "drop"):
            self._record_decision(context, number)
        elif answer and answer.choice in ("include", "rewrite", "anyway"):
            return self._accept_change(context, number)
        self._start_branch(context, _part_branch(context, number))
        prompt = f"{self._task(context, 'nagare-implement')}\n\n{_part_text(context, number)}"
        reply = self._ask_to_edit(
            context, prompt, "build", _part(context, number)["level"], building=True
        )
        if not isinstance(reply, AgentReply):
            return reply
        return Done({"notes": reply.summary}, reply.summary)

    def _accept_change(self, context: Context, number: int) -> Outcome:
        """The reviewer reads the change before it goes to the card and to new tests."""
        change = _describe_decision(_decisions(context)[-1])
        warnings = ""
        if _verifies(context):
            if context.answer.choice != "anyway":
                # What was decided before, without the change itself.
                earlier = [*review.decided(context), *_describe_decisions(context)[:-1]]
                attachments = {"The approved spec": context.spec}
                if earlier:
                    attachments["What the user decided"] = "\n".join(f"- {x}" for x in earlier)
                problems = review.check_change(
                    context,
                    change,
                    attachments,
                    context.model_of(f"part-{number}-work"),
                    context.folder("project"),
                    skill("nagare-verify"),
                )
                if review.blocks(problems):
                    return _ask_about_change(change, problems)
                warnings = verify.describe_problems(problems)
            review.accept_change(context, change)
        self._record_decision(context, number)
        # The tests were written before this change, so they come again.
        return Redo(f"The user accepted a change: {change}", f"part-{number}-tests", warnings)

    def check_part(self, number: int, context: Context) -> Outcome:
        tests = context.result(f"part-{number}-tests")["text"]
        error = self._check(context, {self._tests_file(context, number): tests})
        if error:
            return Failed(error)
        return Done(summary="Style, types, tests and the criteria of this part passed.")

    def publish_part(self, number: int, context: Context) -> Outcome:
        part = _part(context, number)
        path = context.folder("project") / self._tests_file(context, number)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(context.result(f"part-{number}-tests")["text"], encoding="utf-8")
        card = _part_card(context, number)
        criteria = spec.parse(context.spec).criteria
        lines = [f"- [x] {i}. {criteria[i - 1]}" for i in sorted(part["criteria"])]
        notes = context.result(f"part-{number}-work")["notes"]
        body = (
            f"Part {number} of {len(context.result('split')['parts'])} of the feature, from "
            f"[{card['code']}]({card['url']}).\n\n{part['description']}\n\n"
            f"## Acceptance criteria\n\n" + "\n".join(lines) + "\n\n"
            f"The script checked {self._checked(context)} and these criteria. Another agent wrote "
            f"their tests from the spec, in `{self._tests_file(context, number)}`, before the code."
            f"\n\n{self._notes_of_part(context, number)}"
            f"## Notes of the agent, not checked\n\n{notes}\n"
        )
        return self._publish(context, _part_branch(context, number), f"feat: {part['title']}", body)

    def _checked(self, context: Context) -> str:
        return "style, types, tests"

    def _notes_of_part(self, context: Context, number: int) -> str:
        """What else the pull request of a part must say."""
        return ""

    def merge_part(self, number: int, context: Context) -> Outcome:
        published = context.result(f"part-{number}-publish")
        code = _part_card(context, number)["code"]
        outcome = self._wait_for_merge(context, published, code)
        if isinstance(outcome, Done):
            usage.comment_part(self._board(), context, code, number)
        return outcome

    # The end.

    def final_check(self, context: Context) -> Outcome:
        return self._check_merged(context, self._base(context))

    def check_main(self, context: Context) -> Outcome:
        return self._check_merged(context, self._repository(context)["main"])

    def _check_merged(self, context: Context, branch: str) -> Outcome:
        """Check what is on GitHub now. If it fails, the user fixes it there and tries again."""
        folder = context.folder("project")
        git.open_base(folder, branch)
        count = len(context.result("split")["parts"])
        files = [self._tests_file(context, number) for number in range(1, count + 1)]
        missing = [file for file in files if not (folder / file).is_file()]
        if missing:
            return Failed(f"These acceptance tests are not in {branch}: {', '.join(missing)}.")
        error = self._check(context)
        if error:
            return Failed(error)
        total = len(spec.parse(context.spec).criteria)
        checked = f"The {total} criteria and {self._checked(context)} passed in {branch}"
        return Done(summary=f"{checked}, after the merge.")

    def publish_feature(self, context: Context) -> Outcome:
        card = self._board().card(context.card)
        approved = spec.parse(context.spec)
        cards = context.result("publish-parts")["cards"]
        parts = [
            f"- [{card['code']}]({card['url']}), {part['title']}: "
            f"{context.result(f'part-{number}-publish')['url']}"
            for number, (part, card) in enumerate(
                zip(context.result("split")["parts"], cards, strict=True), start=1
            )
        ]
        criteria = [f"- [x] {i}. {text}" for i, text in enumerate(approved.criteria, start=1)]
        body = "\n".join(
            [
                f"The whole feature of [{card.code}]({card.url}). {_reviewed(context)}",
                "",
                "## Parts",
                "",
                *parts,
                "",
                "## Acceptance criteria",
                "",
                *criteria,
                "",
                f"The script checked {self._checked(context)} and these criteria with all the "
                "parts together. It checks them again in the main branch after the merge.",
                "",
            ]
        )
        title = f"feat: {context.result('read-card')['title']}"
        return self._open_pull_request(
            context, self._base(context), self._repository(context)["main"], title, body
        )

    def merge_feature(self, context: Context) -> Outcome:
        outcome = self._wait_for_merge(context, context.result("publish-feature"), whole=True)
        if isinstance(outcome, Redo):
            # The last part started after all the others, so its branch has the whole feature.
            return Redo(outcome.request, f"part-{len(context.result('split')['parts'])}-work")
        return outcome

    def finish(self, context: Context) -> Outcome:
        self._move(context.card, Stage.FINISHED)
        cards = context.result("publish-parts")["cards"]
        usage.comment_total(self._board(), context, [card["code"] for card in cards])
        totals = context.totals
        later = sum(decision["choice"] == "later" for decision in _decisions(context))
        lines = [
            f"{context.card.upper()} is done: https://github.com/"
            f"{self._repository(context)['name']}",
            f"Parts merged: {len(context.result('split')['parts'])}",
            f"Time, with the waiting: {totals['hours']:.1f} hours",
            f"Agents: {totals['calls']} calls, about US$ {totals['cost_usd']:.2f}",
            f"Checks that failed: {totals['failed_checks']}",
            f"Times you asked for changes: {totals['redone']}",
            f"Cards left for later: {later}",
        ]
        return Done(summary="\n      ".join(lines))

    # What several steps share.

    _header = ""
    """Goes before the acceptance tests that an agent wrote."""

    def _repository(self, context: Context) -> dict[str, Any]:
        """Its full name and its main branch."""
        return context.result("create-repository")

    def _base(self, context: Context) -> str:
        """Where each part starts, and where its pull request goes."""
        branch = _feature_branch(context.result("read-card"))
        return branch or self._repository(context)["main"]

    def _tests_file(self, context: Context, number: int) -> str:
        return f"tests/acceptance/test_part_{number}.py"

    def _skill(self, context: Context, name: str) -> str:
        return skill(name)

    def _task(self, context: Context, name: str) -> str:
        """What every agent after the design receives."""
        return (
            f"{self._skill(context, name)}\n\n# The approved spec\n\n{context.spec}"
            f"{decided_text(context)}\n\n{_design(context)}"
        )

    def _record_decision(self, context: Context, number: int) -> None:
        """Write in the board what the user decided about work outside the plan."""
        board = self._board()
        feature = board.card(context.card)
        decision = _decisions(context)[-1]
        text = _describe_decision(decision)
        name = f"part-{number}-decision-{len(context.decisions)}"
        if decision["choice"] == "include":
            board.describe(feature, self._card_text(context))
        elif decision["choice"] == "ignore":
            board.comment(feature, context.run_id, name, f"Left out by the user: {text}")
        else:
            title = decision["subject"].splitlines()[0][:80]
            board.create_subtask(feature, context.run_id, name, title, text)
        board.move(feature, Stage.WORKING)
        board.move(board.card(_part_card(context, number)["code"]), Stage.WORKING)

    def _start_branch(self, context: Context, branch: str) -> None:
        git.start_branch(context.folder("project"), branch, self._base(context))

    def _ask_to_edit(
        self,
        context: Context,
        prompt: str,
        task: str,
        level: Level = "medium",
        building: bool = False,
    ) -> AgentReply | Outcome:
        return ask_agent(
            context,
            prompt,
            task,
            "project",
            level,
            building=building,
            can_edit=True,
            check_command=self._project.command,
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
        commit = git.current_commit(folder)
        return self._open_pull_request(context, branch, self._base(context), title, body, commit)

    def _open_pull_request(
        self,
        context: Context,
        branch: str,
        base: str,
        title: str,
        body: str,
        commit: str | None = None,
    ) -> Outcome:
        name = self._repository(context)["name"]
        pull = self._github.open_pull_request(name, branch, base, title, body, commit)
        data = {"number": pull.number, "url": pull.url, "commit": commit}
        return Done(data, f"Opened {pull.url}")

    def _wait_for_merge(
        self,
        context: Context,
        published: dict[str, Any],
        part: str | None = None,
        whole: bool = False,
    ) -> Outcome:
        """Only GitHub says that it was merged. The answer just makes the script look.

        `whole` is for the pull request with all the parts, which only the user merges.
        """
        answer = context.answer
        if answer and answer.choice == "stop":
            return Stop(answer.note or "Stopped during the review.")
        name = self._repository(context)["name"]
        pull = self._github.pull_request(name, published["number"])
        problem = ""
        if pull.state == "open" and not answer and not whole and _merges_parts(context):
            try:
                pull = self._github.merge_part(
                    name, pull.number, published["commit"], self._base(context)
                )
            except GitHubError as error:
                problem = f"The script could not merge it: {error}\n"
        if pull.state == "merged":
            self._move(context.card, Stage.WORKING)
            if part:
                self._move(part, Stage.FINISHED)
            return Done(summary=f"{pull.url} was merged.")
        changes = answer and answer.choice == "changes" and answer.note
        for code in [context.card, part]:
            if code:
                self._move(code, Stage.WORKING if changes else Stage.WAITING)
        return Redo(answer.note) if changes else _ask_for_review(pull, context, whole, problem)

    def _move(self, code: str, stage: Stage) -> None:
        board = self._board()
        board.move(board.card(code), stage)


def build(
    board: Callable[[], Board],
    github: GitHub,
    project: Project,
    branches: Callable[[], Branches] = config.branches,
) -> Workflow:
    """Create the workflow. `board` opens the connection when a step needs it.

    `branches` says, when a run starts, where its parts go and who merges them.
    """
    return NewFeature(board, github, project, branches).workflow()


def user_branches() -> Branches:
    return config.branches(config.load())


def _feature_branch(card: dict[str, Any]) -> str | None:
    """The branch of the feature. A run from before this choice has nothing about it."""
    return card.get("feature_branch")


def _verifies(context: Context) -> bool:
    """If a reviewer reads the documents of this run."""
    return context.result("read-card").get("verify", False)


def _merges_parts(context: Context) -> bool:
    return context.result("read-card").get("merge_parts", False)


def _merge_text(name: str, results: dict[str, Any]) -> tuple[str, str]:
    """The title and the description of the step that ends with a merge."""
    if results.get("read-card", {}).get("merge_parts"):
        return f"Merge {name}", "the script merges it in the branch of the feature"
    return f"Review {name}", "you review and merge the pull request"


def _reviewed(context: Context) -> str:
    if _merges_parts(context):
        return "The script merged the parts, so this is the place to review them."
    return "You already reviewed each part."


def _base_branch(context: Context) -> str:
    return f"chore/{context.card}-base"


def _design(context: Context) -> str:
    return spec.design_text(context.result("choose-design"))


def _describe_decision(decision: dict[str, Any]) -> str:
    text = " ".join(decision["subject"].split())
    return f"{text} (note of the user: {decision['note']})" if decision["note"] else text


def _decisions(context: Context) -> list[dict[str, Any]]:
    """What the user decided about work outside the spec, with the last word on each one."""
    found: list[dict[str, Any]] = []
    for decision in context.decisions:
        if decision["choice"] in DECISIONS:
            found.append(decision)
        elif decision["choice"] == "rewrite" and decision["note"]:
            found[-1] = {**found[-1], "subject": decision["note"], "note": None}
        elif decision["choice"] == "drop":
            found[-1] = {**found[-1], "choice": "ignore"}
    return found


def _describe_decisions(context: Context) -> list[str]:
    return [
        f"{DECISIONS[decision['choice']]}: {_describe_decision(decision)}"
        for decision in _decisions(context)
    ]


def decided_text(context: Context) -> str:
    """For the prompt of an agent."""
    lines = [f"- {line}" for line in [*review.decided(context), *_describe_decisions(context)]]
    return "\n\n# What the user decided during the work\n\n" + "\n".join(lines) if lines else ""


def _changes(context: Context) -> str:
    """For the card."""
    decided = [f"- {line}" for line in review.decided(context)]
    accepted = [
        f"- {_describe_decision(decision)}"
        for decision in _decisions(context)
        if decision["choice"] == "include"
    ]
    texts = []
    if decided:
        texts.append("\n".join(["## Decided after the review", "", *decided]))
    if accepted:
        texts.append("\n".join(["## Changes accepted during the work", "", *accepted]))
    return "\n\n".join(texts)


def _part(context: Context, number: int) -> dict[str, Any]:
    return context.result("split")["parts"][number - 1]


def _part_card(context: Context, number: int) -> dict[str, str]:
    return context.result("publish-parts")["cards"][number - 1]


def _part_branch(context: Context, number: int) -> str:
    return f"feat/{_part_card(context, number)['code'].lower()}-part-{number}"


def _part_text(context: Context, number: int) -> str:
    """The part to build, and the others only by their titles."""
    part = _part(context, number)
    criteria = spec.parse(context.spec).criteria
    others = [
        f"- part {i}, {'done' if i < number else 'later'}: {other['title']}"
        for i, other in enumerate(context.result("split")["parts"], start=1)
        if i != number
    ]
    lines = [f"# Your part: {part['title']}", "", part["description"], "", "Criteria:", ""]
    lines += [f"{i}. {criteria[i - 1]}" for i in sorted(part["criteria"])]
    if others:
        lines += ["", "The other parts, which are not yours:", "", *others]
    return "\n".join(lines)


def wrong_tests(text: str, criteria: list[int]) -> str | None:
    """Each criterion needs a test with its number. Running them comes later."""
    if not text.strip():
        return "the file was not written."
    try:
        tree = ast.parse(text)
    except SyntaxError as error:
        return f"it is not valid Python: {error}."
    names = [node.name for node in tree.body if isinstance(node, ast.FunctionDef)]
    missing = [
        number
        for number in sorted(criteria)
        if not any(name.startswith(f"test_criterion_{number}_") for name in names)
    ]
    if missing:
        return f"there is no function test_criterion_<number>_... for the criteria {missing}."
    if re.search(r"\b(skip|skipif|xfail|importorskip)\b", text):
        return "a test cannot be skipped or expected to fail."
    return None


def ask_agent(
    context: Context,
    prompt: str,
    task: str,
    folder: str,
    level: Level = "medium",
    building: bool = False,
    **options: Any,
) -> AgentReply | Outcome:
    """Call an agent. If it did not finish, return the question or the end instead."""
    if context.answer:
        if context.answer.choice == "stop":
            return Stop(context.answer.note or "Stopped by the user.")
        if context.answer.note:
            prompt += f"\n\n# The user answered\n\n{context.answer.note}"
    reply = context.ask_agent(prompt, task, level, context.folder(folder), **options)
    return reply if reply.status == "done" else _ask_about(reply, building)


def _split_schema(most: int) -> dict[str, Any]:
    parts = SPLIT_SCHEMA["properties"]["parts"]
    return {**SPLIT_SCHEMA, "properties": {"parts": {**parts, "maxItems": most}}}


def _wrong_split(parts: list[dict[str, Any]], total: int) -> str | None:
    """Every criterion must be completed by exactly one part, and the titles must be short."""
    long = [part["title"] for part in parts if len(part["title"]) > MAX_TITLE]
    if long:
        return f"These titles have more than {MAX_TITLE} characters: {'; '.join(long)}."
    used = sorted(number for part in parts for number in part["criteria"])
    expected = list(range(1, total + 1))
    if used == expected and all(part["criteria"] for part in parts):
        return None
    return (
        f"Each criterion, from 1 to {total}, must be in exactly one part, and each part needs "
        f"at least one. The parts have: {[part['criteria'] for part in parts]}."
    )


def _without_module(parts: list[dict[str, Any]], design: dict[str, Any]) -> str | None:
    """A module of the design that is in no part was forgotten, or has another name there."""
    planned = levels.modules({"modules": [item["name"] for item in design["modules"]]})
    missing = sorted(planned - {name for part in parts for name in levels.modules(part)})
    if not missing:
        return None
    return (
        f"These modules of the design are in no part: {', '.join(missing)}. "
        "Put each one in the parts that create or change it, with the same name."
    )


def _ask_for_review(pull: PullRequest, context: Context, whole: bool, problem: str) -> Ask:
    text = f"{problem}Review the pull request and merge it on GitHub: {pull.url}"
    if pull.state == "closed":
        text += "\nIt was closed without a merge. Reopen it on GitHub to continue."
    elif context.answer and context.answer.choice == "merged":
        text += "\nGitHub says it was not merged yet."
    elif context.answer and context.answer.choice == "changes":
        text += "\nTo ask for changes, say what has to change in the note."
    options = {"merged": "I merged it"}
    if whole:
        text += f"\nIt has the whole feature. {_reviewed(context)}"
    if whole and not _merges_parts(context):
        text += " To change something, send it to the same branch before the merge."
        return Ask(text, options | {"stop": "End the run"})
    if context.rounds < context.limits.review_rounds:
        options["changes"] = "Ask for changes, described in your note"
    else:
        text += (
            f"\nIt already had {context.limits.review_rounds} rounds of changes. That usually "
            "means a problem in the spec or in the design. Merge it, change the branch "
            "yourself or end the run."
        )
    return Ask(text, options | {"stop": "End the run"})


def _ask_about(reply: AgentReply, building: bool = False) -> Ask:
    if building and reply.status == "off_script":
        return Ask(
            f"The agent says the work has to go beyond what you approved:\n{reply.summary}",
            {
                "include": "Add it to the spec in the card, and do it now",
                "ignore": "Do not do it, and leave a comment in the card",
                "later": "Create a card for it, and continue without it",
                "stop": "End the run",
            },
            subject=reply.summary.strip() or "a change that was not described",
        )
    problem = "cannot finish" if reply.status == "stuck" else "needs to go beyond the spec"
    return Ask(
        f"The agent says it {problem}:\n{reply.summary}",
        {"retry": "Try again, with your note", "stop": "End the run"},
    )


def _ask_about_change(change: str, problems: list[verify.Problem]) -> Ask:
    return Ask(
        f"The reviewer found problems in the change that you accepted:\n{change}\n\n"
        f"{verify.describe_problems(problems)}",
        {
            "rewrite": "Write the whole change again, in the note. The reviewer reads it too",
            "anyway": "Do the change as it is",
            "drop": "Do not do it, and leave a comment in the card",
            "stop": "End the run",
        },
        subject=change,
    )


def _ask_for_design(proposal: dict[str, Any], problems: str) -> Ask:
    first, second = proposal["options"]
    return Ask(
        f"Which design do you choose?\n\n{problems}{spec.proposal_text(proposal)}",
        {"1": first["name"], "2": second["name"], "redo": "Ask for other options, with your note"},
    )


WORKFLOW = build(board_factory.connect, GitHub(), PythonProject(), user_branches)
