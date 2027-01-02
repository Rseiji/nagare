"""A bug fixed in a project that already exists, from the card to the merge.

What it shares with a feature comes from `add_feature` and `new_feature`.
"""

from collections.abc import Callable
from dataclasses import replace
from typing import Any

from workflows.add_feature import workflow as add_feature
from workflows.add_feature.existing_python import ExistingPython
from workflows.add_feature.workflow import AddFeature, describe_check
from workflows.engine import board_factory, git
from workflows.engine.agent import AgentReply
from workflows.engine.board import Board, Stage
from workflows.engine.flow import Ask, Context, Done, Failed, Outcome, Redo, Step, Stop, Workflow
from workflows.engine.github import GitHub
from workflows.new_feature import spec, usage
from workflows.new_feature.workflow import DEVELOP, ask_agent, wrong_tests

MAX_OUTPUT = 3000

FIX_SCHEMA = {
    "type": "object",
    "properties": {"cause": {"type": "string", "minLength": 1}},
    "required": ["cause"],
}


class Project(add_feature.Project):
    def run_tests(self, folder: Any, file: str, text: str) -> tuple[list[str], str]: ...


class Bugfix(AddFeature):
    _project: Project

    def workflow(self) -> Workflow:
        return Workflow("bugfix", self._steps, add_feature.check, self._needs)

    def _steps(self, results: dict[str, Any]) -> list[Step]:
        return [
            Step("read-card", "Read the card", "the script checks the card", self.read_card),
            Step(
                "study",
                "Study the project",
                "the script copies it, installs it and finds out how to check it",
                self.study,
            ),
            Step(
                "approve-spec",
                "Approve the report",
                "you decide if the bug is described well",
                self.approve_spec,
            ),
            *self._steps_of_develop(results),
            Step(
                "publish-spec",
                "Save the report",
                "the script writes the report in the card",
                self.publish_spec,
            ),
            Step("start", "Start the fix", "the script prepares a branch", self.start),
            Step(
                "reproduce",
                "Reproduce the bug",
                "an agent writes a test, and the script sees that it fails",
                self.reproduce,
                corrected_by="reproduce",
            ),
            Step(
                "confirm-bug",
                "Confirm the bug",
                "you decide if this is the right bug",
                self.confirm_bug,
                corrected_by="reproduce",
            ),
            Step("fix", "Fix the bug", "an agent finds the cause and fixes it", self.fix),
            Step(
                "check",
                "Check the fix",
                "the script runs that test and everything that worked before",
                self.check_fix,
                corrected_by="fix",
            ),
            Step(
                "publish",
                "Open the pull request",
                "the script sends the work to GitHub",
                self.publish,
            ),
            Step(
                "merge",
                "Review the fix",
                "you review and merge the pull request",
                self.merge,
                corrected_by="fix",
            ),
            Step(
                "final-check",
                "Check what you merged",
                "the script tests the bug again in the project",
                self.final_check,
            ),
            *(self._steps_of_hotfix() if _is_hotfix(results.get("approve-spec", {})) else []),
            Step("finish", "Finish", "the script closes the card", self.finish),
        ]

    def _steps_of_hotfix(self) -> list[Step]:
        return [
            Step(
                "publish-develop",
                "Open the pull request to develop",
                "the script takes the same fix to develop",
                self.publish_develop,
            ),
            Step(
                "merge-develop",
                "Review the fix in develop",
                "you merge the second pull request",
                self.merge_develop,
            ),
            Step(
                "check-develop",
                "Check develop",
                "the script tests the bug again there",
                self.check_develop,
            ),
        ]

    # Before the fix.

    def approve_spec(self, context: Context) -> Outcome:
        """Also where the fix goes, because it changes the branch and the pull requests."""
        outcome = super().approve_spec(context)
        repository = self._repository(context)
        if "develop" not in repository:
            return outcome
        if isinstance(outcome, Ask):
            main = repository["main"]
            options = {
                "approve": f"Normal fix, in develop. It reaches {main} with the next release",
                "hotfix": f"Urgent fix, in {main} first. A second pull request takes it to develop",
                "reject": outcome.options["reject"],
            }
            return replace(outcome, options=options)
        if isinstance(outcome, Done):
            return Done({"hotfix": context.answer.choice == "hotfix"})
        return outcome

    def _way_to_main(self, main: str) -> str:
        return (
            f"You also choose where the fix goes: to develop, or as a hotfix to {main} and then "
            "to develop."
        )

    def start(self, context: Context) -> Outcome:
        folder = context.folder("project")
        self._start_branch(context, self._branch(context))
        commit = git.current_commit(folder)
        if _is_hotfix(context.result("approve-spec")):
            # The study was of develop, and other checks may pass in the main branch.
            facts = self._project.study(folder, self._tests_file(context, "*"))
            return Done({"commit": commit, "check": facts}, describe_check(facts))
        self._project.install(folder, self._facts(context))
        return Done({"commit": commit})

    def reproduce(self, context: Context) -> Outcome:
        """Only the file of tests is kept. It must fail on the code as it is now."""
        folder = context.folder("project")
        file = self._file(context)
        since = context.result("start")["commit"]
        prompt = (
            f"{self._task(context, 'nagare-reproduce')}\n\n"
            f"# Your work\n\nWrite the tests of every criterion in `{file}`."
        )
        reply = ask_agent(
            context,
            prompt,
            "reproduce",
            "project",
            can_edit=True,
            check_command=self._project.command,
        )
        if isinstance(reply, Ask):
            return self._not_reproduced(context, reply.question)
        if not isinstance(reply, AgentReply):
            return reply
        path = folder / file
        text = path.read_text(encoding="utf-8") if path.is_file() else ""
        # Nothing else the agent did here may reach the fix.
        git.put_back(folder, since, [name for name in git.changes(folder, since) if name != file])
        total = len(spec.parse(context.spec).criteria)
        error = wrong_tests(text, list(range(1, total + 1)))
        if error:
            return self._wrong_reproduction(context, f"{file}: {error}")
        text = self._header + text.removeprefix(self._header)
        failing, output = self._project.run_tests(folder, file, text)
        # Twice, because a test that fails only sometimes proves nothing.
        again, _ = self._project.run_tests(folder, file, text)
        broken = [name for name in failing if "::" not in name]
        if broken or not failing:
            reason = "could not run" if broken else "passed, so they do not show the bug"
            return self._wrong_reproduction(context, f"The tests {reason}:\n{output}")
        if set(again) != set(failing):
            return self._wrong_reproduction(
                context, "The tests gave different results when they ran twice."
            )
        return Done(
            {"text": text, "failing": failing, "output": output, "notes": reply.summary},
            f"Reproduced: {len(failing)} tests fail because of it.",
        )

    def _wrong_reproduction(self, context: Context, error: str) -> Outcome:
        """The agent corrects it twice. After that, only more details can help."""
        return Failed(error) if context.correction < 2 else self._not_reproduced(context, error)

    def _not_reproduced(self, context: Context, reason: str) -> Outcome:
        answers = [item for item in context.decisions if item["step"] == "reproduce"]
        if len(answers) < context.limits.reproduce_tries:
            return Ask(
                f"The bug could not be reproduced yet.\n{reason}\n\n"
                "Give more details in the note, such as the exact data, the command or the "
                f"version. Tries left: {context.limits.reproduce_tries - len(answers)}.",
                {"retry": "Try again, with your note", "stop": "End the run"},
                subject=reason,
            )
        tried = "\n\n".join(
            f"- {text.strip()}" for text in [*(item["subject"] for item in answers), reason]
        )
        board = self._board()
        board.comment(
            board.card(context.card),
            context.run_id,
            "not-reproduced",
            f"The bug could not be reproduced. What was tried:\n\n{tried}",
        )
        return Stop(f"The bug could not be reproduced. What was tried is in the card.\n{reason}")

    def confirm_bug(self, context: Context) -> Outcome:
        found = context.result("reproduce")
        answer = context.answer
        if answer is None:
            self._move(context.card, Stage.WAITING)
            code = found["text"].removeprefix(self._header).strip()
            names = "\n".join(f"- `{name.split('::', 1)[1]}`" for name in found["failing"])
            return Ask(
                "Is this the bug you want to fix?\n\n"
                f"The agent says, and nobody checked: {found['notes']}\n\n"
                f"These tests fail today, and the fix has to make them pass:\n\n{names}\n\n"
                f"```python\n{code}\n```\n\nWhat they show now:\n\n"
                f"```\n{found['output'].strip()[-MAX_OUTPUT:]}\n```",
                {
                    "yes": "Fix it",
                    "no": "It is another problem. Reproduce it again, with your note",
                    "stop": "End the run",
                },
            )
        if answer.choice == "stop":
            return Stop(answer.note or "Stopped when the bug was shown.")
        self._move(context.card, Stage.WORKING)
        if answer.choice == "no":
            return Redo(answer.note or "The user says that this is not the bug of the report.")
        return Done()

    # The fix.

    def fix(self, context: Context) -> Outcome:
        self._start_branch(context, self._branch(context))
        found = context.result("reproduce")
        self._write_tests(context)
        names = "\n".join(f"- `{name}`" for name in found["failing"])
        prompt = (
            f"{self._task(context, 'nagare-fix')}\n\n# The tests that show the bug\n\n"
            f"They are in `{self._file(context)}`, and the user confirmed them. "
            f"These fail today:\n\n{names}\n\n```\n{found['output'].strip()[-MAX_OUTPUT:]}\n```"
        )
        reply = ask_agent(
            context,
            prompt,
            "fix",
            "project",
            can_edit=True,
            check_command=self._project.command,
            data_schema=FIX_SCHEMA,
        )
        if not isinstance(reply, AgentReply):
            return reply
        return Done({"notes": reply.summary, "cause": reply.data["cause"]}, reply.data["cause"])

    def check_fix(self, context: Context) -> Outcome:
        since = context.result("start")["commit"]
        outcome = self._guard(context, since)
        if outcome:
            return outcome
        # The script uses its own copy of the tests, whatever the agent did with the file.
        self._write_tests(context)
        found = git.changes(context.folder("project"), since)
        if set(found) <= {self._file(context)}:
            return Failed("Nothing in the project changed, so the bug is still there.")
        error = self._check(context)
        if error:
            return Failed(error)
        return Done(summary="The bug is gone, and what worked before still works.")

    def publish(self, context: Context) -> Outcome:
        card = self._board().card(context.card)
        report = spec.parse(context.spec)
        work = context.result("fix")
        criteria = "\n".join(f"- [x] {i}. {text}" for i, text in enumerate(report.criteria, 1))
        failing = len(context.result("reproduce")["failing"])
        body = (
            f"Fixes the bug of [{card.code}]({card.url}).\n\n"
            f"## Cause, by the agent\n\n{work['cause']}\n\n"
            f"## What should happen\n\n{criteria}\n\n"
            f"Before the fix, {failing} tests in `{self._file(context)}` failed because of the "
            f"bug, and you confirmed them. Now the script checked them and "
            f"{self._checked(context)}.\n\n"
            f"{self._approved_changes(context, context.result('start')['commit'])}"
            f"## Notes of the agent, not checked\n\n{work['notes']}\n"
        )
        return self._publish(context, self._branch(context), f"fix: {report.title}", body)

    def merge(self, context: Context) -> Outcome:
        return self._wait_for_merge(context, context.result("publish"))

    # The end.

    def final_check(self, context: Context) -> Outcome:
        return self._check_merged(context, self._base(context), self._facts(context))

    def _check_merged(self, context: Context, branch: str, facts: dict[str, Any]) -> Outcome:
        folder = context.folder("project")
        git.open_base(folder, branch)
        self._project.install(folder, facts)
        if not (folder / self._file(context)).is_file():
            return Failed(f"The tests of the bug are not in {branch}: {self._file(context)}.")
        error = self._project.check(folder, facts)
        if error:
            return Failed(error)
        return Done(
            {"commit": git.current_commit(folder)}, f"The bug is gone in {branch}, after the merge."
        )

    def publish_develop(self, context: Context) -> Outcome:
        """From what the user merged, so develop also gets the commits of the main branch."""
        card = self._board().card(context.card)
        main = self._repository(context)["main"]
        body = (
            f"The hotfix of [{card.code}]({card.url}) is in `{main}`, from "
            f"{context.result('publish')['url']}. This takes `{main}` to `{DEVELOP}`, so the next "
            "release keeps the fix."
        )
        title = f"fix: {spec.parse(context.spec).title} (to develop)"
        branch = f"{self._branch(context)}-develop"
        return self._open_checked(context, branch, DEVELOP, title, body)

    def merge_develop(self, context: Context) -> Outcome:
        return self._wait_for_merge(context, context.result("publish-develop"), long_lived=True)

    def check_develop(self, context: Context) -> Outcome:
        return self._check_merged(context, DEVELOP, self._repository(context)["check"])

    def finish(self, context: Context) -> Outcome:
        self._move(context.card, Stage.FINISHED)
        usage.comment_total(self._board(), context)
        totals = context.totals
        lines = [
            f"{context.card.upper()} is fixed: {context.result('publish')['url']}",
            f"Cause: {context.result('fix')['cause']}",
            f"Time, with the waiting: {totals['hours']:.1f} hours",
            f"Agents: {totals['calls']} calls, about US$ {totals['cost_usd']:.2f}",
            f"Checks that failed: {totals['failed_checks']}",
            f"Times you asked for changes: {totals['redone']}",
        ]
        repository = self._repository(context)
        if self._base(context) != repository["main"]:
            lines.insert(1, f"It is in develop, and reaches {repository['main']} with a release.")
        return Done(summary="\n      ".join(lines))

    # What the steps share.

    def _base(self, context: Context) -> str:
        if _is_hotfix(context.result("approve-spec")):
            return self._repository(context)["main"]
        return super()._base(context)

    def _branch(self, context: Context) -> str:
        kind = "hotfix" if _is_hotfix(context.result("approve-spec")) else "fix"
        return f"{kind}/{context.run_id}"

    def _facts(self, context: Context) -> dict[str, Any]:
        if _is_hotfix(context.result("approve-spec")):
            return context.result("start")["check"]
        return super()._facts(context)

    def _file(self, context: Context) -> str:
        return self._tests_file(context, 1)

    def _write_tests(self, context: Context) -> None:
        path = context.folder("project") / self._file(context)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(context.result("reproduce")["text"], encoding="utf-8")

    def _task(self, context: Context, name: str) -> str:
        return f"{self._skill(context, name)}\n\n# The approved report\n\n{context.spec}"


def build(board: Callable[[], Board], github: GitHub, project: Project) -> Workflow:
    """Create the workflow. `board` opens the connection when a step needs it."""
    return Bugfix(board, github, project).workflow()


def _is_hotfix(approval: dict[str, Any]) -> bool:
    """A run from before this choice has nothing in its approval."""
    return approval.get("hotfix", False)


WORKFLOW = build(board_factory.connect, GitHub(), ExistingPython())
