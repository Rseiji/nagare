"""A new feature in a project that already exists, from the card to the last merge.

Most steps are the ones of `new_feature`. Here is only what changes.
"""

import re
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol

from workflows.add_feature.existing_python import ExistingPython, needs_approval
from workflows.engine import board_factory, git
from workflows.engine.board import Board, Stage
from workflows.engine.flow import (
    Ask,
    Context,
    Done,
    FlowError,
    Outcome,
    Redo,
    Step,
    Stop,
    Workflow,
)
from workflows.engine.github import NEEDS as GITHUB_NEEDS
from workflows.engine.github import GitHub
from workflows.new_feature import levels, spec
from workflows.new_feature.workflow import DEVELOP, NewFeature, main_branch, skill

MAX_DIFF = 6000
"""How much of a change the question shows. The pull request has all of it."""


class Project(Protocol):
    """What the workflow needs to know about the kind of project it changes."""

    command: str

    def study(self, folder: Path, acceptance: str) -> dict[str, Any]: ...

    def install(self, folder: Path, facts: dict[str, Any]) -> None: ...

    def add_libraries(self, folder: Path, libraries: list[str]) -> None: ...

    def check(
        self, folder: Path, facts: dict[str, Any], extra: dict[str, str] | None = None
    ) -> str | None: ...


def check(text: str, repository: str | None) -> None:
    """Refuse a bad start before anything is created."""
    try:
        spec.parse(text)
    except spec.SpecError as error:
        raise FlowError(str(error)) from error
    name = r"([A-Za-z0-9-]+/)?[A-Za-z0-9._][A-Za-z0-9._-]{0,99}"
    if not repository or not re.fullmatch(name, repository):
        raise FlowError(
            "Give the repository that already exists with --repository, such as my-tool or "
            "owner/my-tool."
        )


class AddFeature(NewFeature):
    def workflow(self) -> Workflow:
        return Workflow("add-feature", self._steps, check, self._needs)

    def _needs(self) -> tuple[tuple[str, str], ...]:
        """What it does outside. The names of the board depend on the one that is configured."""
        return (*board_factory.needs(), *GITHUB_NEEDS)

    def _steps(self, results: dict[str, Any]) -> list[Step]:
        approve, *to_design = self._steps_to_design()
        return [
            Step("read-card", "Read the card", "the script checks the card", self.read_card),
            Step(
                "study",
                "Study the project",
                "the script copies it, installs it and finds out how to check it",
                self.study,
            ),
            approve,
            *self._steps_of_develop(results),
            *to_design,
            *self._steps_to_build(results),
        ]

    def _steps_of_develop(self, results: dict[str, Any]) -> list[Step]:
        """After the approval, because it is the first thing that changes on GitHub."""
        if self._before_develop(results):
            return []
        return [
            Step(
                "create-develop",
                "Prepare the branches",
                "the script creates develop, if the project does not have it",
                self.create_develop,
            )
        ]

    def study(self, context: Context) -> Outcome:
        """Everything here stays on this machine, so it can come before the approval."""
        repository = self._github.find_repository(context.repository)
        folder = context.folder("project")
        git.clone(repository.clone_url, folder)
        git.open_base(folder, repository.default_branch)
        main = main_branch(folder, repository.default_branch)
        has_develop = git.has_branch(folder, DEVELOP)
        if has_develop:
            git.open_base(folder, DEVELOP)
        facts = self._project.study(folder, self._tests_file(context, "*"))
        return Done(
            {
                "name": repository.full_name,
                "main": main,
                "develop": DEVELOP,
                "has_develop": has_develop,
                "private": repository.private,
                "check": facts,
            },
            describe_check(facts),
        )

    def _place(self, context: Context) -> str:
        repository = context.result("study")
        text = f"The code will go to pull requests in {repository['name']}, which already exists."
        if not repository["private"]:
            text += " It is public, so anyone can read them."
        if "develop" in repository:
            text += f"\n\n{self._about_branches(repository)}"
        return f"{text}\n\n{describe_check(repository['check'])}"

    def _about_branches(self, repository: dict[str, Any]) -> str:
        """What the approval means for the branches of the project."""
        main = repository["main"]
        if repository["has_develop"]:
            text = "The work starts from the branch develop, which already exists."
        else:
            text = (
                f"The project has no branch develop. If you approve, the script creates it on "
                f"GitHub, from {main}, before the work."
            )
        return f"{text} {self._way_to_main(main)}"

    def _way_to_main(self, main: str) -> str:
        return (
            "The pull requests go to develop, and the last one is the release, which takes "
            f"everything in develop to {main}."
        )

    def create_develop(self, context: Context) -> Outcome:
        repository = self._repository(context)
        if repository["has_develop"]:
            return Done(summary="The project already has develop.")
        folder = context.folder("project")
        git.open_base(folder, repository["main"])
        self._github.create_branch(repository["name"], DEVELOP, git.current_commit(folder))
        return Done(summary=f"The project has develop, created from {repository['main']}.")

    def _design_folder(self, context: Context) -> str:
        self._show_base(context)
        return "project"

    def _show_base(self, context: Context) -> None:
        git.open_base(context.folder("project"), self._base(context))

    def _risks(self, context: Context, part: dict[str, Any]) -> list[str]:
        folder, facts = context.folder("project"), self._facts(context)
        found = []
        if facts["tests"] == "0" or not any(line[0] == "pytest" for line in facts["commands"]):
            found.append("no old test passes")
        names = sorted({levels.clean(name) for name in part["modules"]} - {"", ".", "/"})
        found += [
            f"changes {name}"
            for name in names
            if needs_approval(name, "M" if (folder / name).is_file() else "A")
        ]
        return found

    def _prepare_part(self, context: Context) -> dict[str, Any]:
        """The libraries go in the first part. Later ones find them already there."""
        folder = context.folder("project")
        libraries = [item["name"] for item in context.result("choose-design")["libraries"]]
        self._project.add_libraries(folder, libraries)
        # What the user merged, here or in other work, may need other libraries.
        self._project.install(folder, self._facts(context))
        git.commit(folder, "chore: add the libraries of the design")
        return {"commit": git.current_commit(folder)}

    def check_part(self, number: int, context: Context) -> Outcome:
        outcome = self._guard(context, context.result(f"part-{number}-start")["commit"])
        return outcome or super().check_part(number, context)

    def _guard(self, context: Context, since: str) -> Outcome | None:
        """The user decides before an old test or a setting changes."""
        folder = context.folder("project")
        found = git.changes(folder, since)
        names = sorted(name for name, change in found.items() if needs_approval(name, change))
        answer = context.answer
        if answer and answer.choice == "stop":
            return Stop(answer.note or "Stopped because an old test or a setting changed.")
        if answer:
            self._move(context.card, Stage.WORKING)
        if names:
            change = git.difference(folder, since, names)
            if answer and answer.choice == "refuse":
                git.put_back(folder, since, names)
                note = f"\n\nFrom the user: {answer.note}" if answer.note else ""
                return Redo(
                    "The user did not accept your changes in these files, and they were put back: "
                    f"{', '.join(names)}. Do the work without changing them.{note}"
                )
            if not any(_allows(decision, change) for decision in context.decisions):
                self._move(context.card, Stage.WAITING)
                return _ask_about_change(names, change)
        return None

    def _check(self, context: Context, extra: dict[str, str] | None = None) -> str | None:
        return self._project.check(context.folder("project"), self._facts(context), extra)

    def final_check(self, context: Context) -> Outcome:
        self._show_base(context)
        self._project.install(context.folder("project"), self._facts(context))
        outcome = super().final_check(context)
        if not isinstance(outcome, Done):
            return outcome
        total = len(spec.parse(context.spec).criteria)
        return Done(
            outcome.data,
            f"The {total} criteria and {self._checked(context)} passed after the merge.",
        )

    # What the shared steps ask.

    # The project may check the style of every file, and nobody writes these tests by its rules.
    _header = "# fmt: off\n# ruff: noqa\n# mypy: ignore-errors\n"

    _source = "study"

    def _facts(self, context: Context) -> dict[str, Any]:
        return context.result("study")["check"]

    def _tests_file(self, context: Context, number: int | str) -> str:
        # The name of the run keeps the tests of an earlier feature from being replaced.
        return f"tests/acceptance/test_{context.run_id.replace('-', '_')}_part_{number}.py"

    def _skill(self, context: Context, name: str) -> str:
        facts = describe_check(self._facts(context))
        return f"{skill(name)}\n\n{skill('nagare-existing')}\n\n{facts}"

    def _checked(self, context: Context) -> str:
        names = [" ".join(command[:2]) for command in self._facts(context)["commands"]]
        names = ["the old tests" if name.startswith("pytest") else f"`{name}`" for name in names]
        return ", ".join(names) or "nothing else of the project"

    def _notes_of_part(self, context: Context, number: int) -> str:
        return self._approved_changes(context, context.result(f"part-{number}-start")["commit"])

    def _approved_changes(self, context: Context, since: str) -> str:
        found = git.changes(context.folder("project"), since)
        names = [name for name, change in sorted(found.items()) if needs_approval(name, change)]
        if not names:
            return ""
        lines = "\n".join(f"- `{name}`" for name in names)
        return f"## Old tests and settings that changed, as you approved\n\n{lines}\n\n"


def build(board: Callable[[], Board], github: GitHub, project: Project) -> Workflow:
    """Create the workflow. `board` opens the connection when a step needs it."""
    return AddFeature(board, github, project).workflow()


def _allows(decision: dict[str, Any], change: str) -> bool:
    """An approval is for one exact change. If the agent changes more, the user is asked again."""
    return decision["choice"] == "allow" and decision["subject"] == change


def _ask_about_change(names: list[str], change: str) -> Ask:
    shown = change[:MAX_DIFF]
    if len(change) > MAX_DIFF:
        shown += "\n... (the rest is not shown here)"
    return Ask(
        "The agent changed files that protect what already works: "
        f"{', '.join(names)}.\n\n```diff\n{shown}\n```",
        {
            "allow": "Accept exactly this change, and check the work",
            "refuse": "Put the files back. The agent does it in another way, with your note",
            "stop": "End the run",
        },
        subject=change,
    )


def describe_check(facts: dict[str, Any]) -> str:
    """How the work will be checked, for the user and for the agents."""
    lines = ["How the work is checked in this project:", ""]
    for command in facts["commands"]:
        if command[0] == "pytest":
            continue
        lines.append(f"- `{' '.join(command)}`")
    has_tests = any(command[0] == "pytest" for command in facts["commands"])
    if has_tests and facts["tests"] != "0":
        lines.append(f"- the old tests, with {facts['tests']} that pass today")
    elif has_tests:
        lines.append("- WARNING: no old test passes today, so nothing shows if the work breaks it")
    lines.append("- the tests written for this work")
    for item in facts["left_out"]:
        lines.append(f"- NOT used, because it already fails: `{item['name']}` ({item['reason']})")
    if facts["failing"]:
        lines.append(f"- NOT used, {len(facts['failing'])} old tests that already fail:")
        lines += [f"  - `{name}`" for name in facts["failing"][:20]]
        if len(facts["failing"]) > 20:
            lines.append(f"  - and {len(facts['failing']) - 20} more")
    return "\n".join(lines)


WORKFLOW = build(board_factory.connect, GitHub(), ExistingPython())
