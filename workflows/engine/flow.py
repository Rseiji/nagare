"""The engine: it runs one step at a time and saves the state around each one.

A step that was interrupted runs again from the start. So a step that creates
something outside the run folder must first check whether it already exists.
"""

import json
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from workflows.engine import verify
from workflows.engine.agent import (
    Agent,
    AgentError,
    AgentPaused,
    AgentReply,
    AgentRequest,
    BudgetReached,
    Level,
    Usage,
)
from workflows.engine.config import Limits
from workflows.engine.config import limits as load_limits
from workflows.engine.gate import NeedsApproval, approve
from workflows.engine.roster import WITH_LEVELS, Member, Roster, load
from workflows.engine.state import FINISHED, Run


class FlowError(Exception):
    """The command does not fit the current state of the run."""


# What a step can return.


@dataclass(frozen=True)
class Done:
    """The step finished. `data` must be JSON and is available to later steps."""

    data: dict[str, Any] = field(default_factory=dict)
    summary: str = ""
    """What to tell the user. Nothing is decided by it."""


@dataclass(frozen=True)
class Ask:
    """Only the user can decide. The step runs again with the answer."""

    question: str
    options: dict[str, str]
    subject: str = ""
    """What is being decided, kept with the answer so later steps can use it."""


@dataclass(frozen=True)
class Failed:
    """A check did not pass. The engine decides whether there is another correction."""

    error: str


@dataclass(frozen=True)
class Pause:
    """Nothing is wrong, but the step cannot run now. It does not use a correction."""

    reason: str


@dataclass(frozen=True)
class Stop:
    """The run ends here, by the user's choice."""

    reason: str


@dataclass(frozen=True)
class Redo:
    """The user wants an earlier step done again. It does not use a correction."""

    request: str
    step: str | None = None
    """Which step. Without it, the one that corrects the current step."""
    summary: str = ""
    """What to tell the user. Nothing is decided by it."""


@dataclass(frozen=True)
class Back:
    """A reviewer found problems in the document of an earlier step, which runs again.

    The step that returns it counts the rounds, apart from the corrections of a check.
    """

    reason: str
    step: str


Outcome = Done | Ask | Failed | Redo | Back | Pause | Stop


@dataclass(frozen=True)
class Answer:
    choice: str
    note: str | None = None


class Context:
    """What a step can see and use."""

    def __init__(
        self,
        run: Run,
        step: str,
        agent: Agent,
        roster: Roster | None = None,
        limits: Limits | None = None,
    ):
        self._run = run
        self._step = step
        self._agent = agent
        self._roster = roster or load()
        self.limits = limits or load_limits()

    @property
    def card(self) -> str:
        return self._run.data["card"]

    @property
    def repository(self) -> str:
        """The name the user approved for the new repository."""
        return self._run.data["repository"]

    @property
    def run_id(self) -> str:
        return self._run.id

    @property
    def totals(self) -> dict[str, float]:
        """What the run needed until now."""
        data = self._run.data
        events = [entry["event"] for entry in data["history"]]
        started = datetime.fromisoformat(data["created_at"])
        return {
            "hours": (datetime.now(UTC) - started).total_seconds() / 3600,
            "calls": len(data["calls"]),
            "failed_checks": events.count("failed"),
            "redone": events.count("redone"),
            "cost_usd": spent(self._run),
        }

    @property
    def calls(self) -> list[dict[str, Any]]:
        """Every call of an agent in the run, with its step and what it used."""
        return self._run.data["calls"]

    @property
    def decisions(self) -> list[dict[str, Any]]:
        """Every answer of the user that had a subject, in order."""
        return [
            entry
            for entry in self._run.data["history"]
            if entry["event"] == "answered" and entry.get("subject")
        ]

    @property
    def rounds(self) -> int:
        """How many times the user asked, in this step, for the work to be redone."""
        return sum(
            entry["event"] == "redone" and entry["step"] == self._step
            for entry in self._run.data["history"]
        )

    @property
    def documents(self) -> dict[str, Any]:
        """The record of each document that a reviewer verifies. See `review`."""
        return self._run.data.setdefault("documents", {})

    @property
    def author_model(self) -> str | None:
        """Who wrote the spec, if the chat said it."""
        return self._run.data.get("author_model")

    def notes(self, *steps: str) -> list[str]:
        """Every note that the user wrote in these steps, in order."""
        return [
            entry["note"]
            for entry in self._run.data["history"]
            if entry["event"] == "answered" and entry["step"] in steps and entry["note"]
        ]

    def model_of(self, step: str) -> str | None:
        """The model of the last call of a step, which wrote what it has now."""
        return next((call["model"] for call in reversed(self.calls) if call["step"] == step), None)

    def save(self) -> None:
        """Keep what was already paid for, before the step ends."""
        self._run.save()

    def folder(self, name: str) -> Path:
        """A folder of this run where an agent can work."""
        path = self._run.path / "work" / name
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def spec(self) -> str:
        return self._run.spec

    @property
    def answer(self) -> Answer | None:
        answer = self._run.data["answer"]
        return Answer(**answer) if answer else None

    @property
    def correction(self) -> int:
        """0 on the first try, then the number of the correction."""
        return self._run.data["corrections"].get(self._step, {}).get("count", 0)

    @property
    def feedback(self) -> str | None:
        """Why the last try failed, for the step that corrects it."""
        return self._run.data["corrections"].get(self._step, {}).get("feedback")

    def result(self, step: str) -> dict[str, Any]:
        return self._run.data["results"][step]

    def agent_for(self, task: str, level: Level = "medium") -> Member:
        """Who does this kind of task, before any correction."""
        return self._roster.choose(task, level)

    def ask_agent(
        self,
        prompt: str,
        task: str,
        level: Level = "medium",
        workspace: Path | None = None,
        can_edit: bool = False,
        check_command: str | None = None,
        data_schema: dict[str, Any] | None = None,
        reviewed: int = 0,
    ) -> AgentReply:
        """Call the agent of this kind of task. What it used is recorded, even after an error.

        `reviewed` is how many corrections a reviewer asked for. A more capable agent does the
        second one, as in the corrections of a check.
        """
        correction = max(self.correction, reviewed)
        member = self._roster.choose(task, level, correction)
        request = AgentRequest(
            step=self._step,
            prompt=prompt,
            model=member.model,
            workspace=workspace,
            can_edit=can_edit,
            check_command=check_command,
            data_schema=data_schema,
            correction=correction,
            feedback=self.feedback,
            budget_usd=self._left(),
        )
        level_used = level if task in WITH_LEVELS else None
        return self._call(request, {"task": task, "level": level_used, "agent": member.name})

    def verify(
        self,
        instructions: str,
        kind: str,
        document: str,
        attachments: dict[str, str],
        author_model: str | None,
        project: Path | None = None,
        earlier: str = "",
    ) -> verify.Verification:
        """Ask a reviewer of another model than the author. The call is recorded like the others."""
        reviewer = self._roster.reviewer(author_model)
        who = {"task": "verify", "level": None, "agent": reviewer.name}
        return verify.verify(
            _Recorded(lambda request: self._call(replace(request, step=self._step), who)),
            reviewer,
            instructions,
            kind,
            document,
            attachments,
            self._left(),
            author_model,
            project,
            earlier,
        )

    def _left(self) -> float:
        left = budget(self._run, self.limits) - spent(self._run)
        if left <= 0:
            raise BudgetReached("There is nothing left to spend.")
        return left

    def _call(self, request: AgentRequest, who: dict[str, Any]) -> AgentReply:
        started = time.monotonic()
        try:
            reply = self._agent.run(request)
        except AgentError as error:
            who["seconds"] = round(time.monotonic() - started, 1)
            self._record(request, who, error.usage, type(error).__name__, [])
            raise
        who["seconds"] = round(time.monotonic() - started, 1)
        self._record(request, who, reply.usage, reply.status, reply.denied)
        return reply

    def _record(
        self,
        request: AgentRequest,
        who: dict[str, Any],
        usage: Usage,
        outcome: str,
        denied: list[str],
    ) -> None:
        self._run.data["calls"].append(
            {
                **who,
                "step": request.step,
                "correction": request.correction,
                "model": request.model,
                "outcome": outcome,
                "denied": denied,
                **asdict(usage),
            }
        )
        self._run.save()


@dataclass(frozen=True)
class _Recorded:
    """An agent whose calls go to the state of the run."""

    run: Callable[[AgentRequest], AgentReply]


def budget(run: Run, limits: Limits) -> float:
    return run.data.get("budget_usd", limits.budget_usd)


def spent(run: Run) -> float:
    return sum(call["cost_usd"] for call in run.data["calls"])


@dataclass(frozen=True)
class Step:
    name: str
    title: str
    description: str
    """Who acts and what happens. It names the script, an agent or you first."""
    action: Callable[[Context], Outcome]
    corrected_by: str | None = None
    """The earlier step that runs again when this one fails."""


@dataclass(frozen=True)
class Workflow:
    name: str
    steps: Callable[[dict[str, Any]], list[Step]]
    """Receives the results so far, so a step can define the ones after it."""
    check: Callable[[str, str | None], None] = lambda spec, repository: None
    """Refuses a spec or a repository name before the run exists."""
    needs: Callable[[], tuple[tuple[str, str], ...]] = tuple
    """The service and the name of each action it uses outside, with the configuration of now."""
    authors: tuple[str, ...] = ()
    """The tasks whose agents write something that a reviewer verifies."""


@dataclass(frozen=True)
class Position:
    step: Step
    number: int
    total: int


def first_step(workflow: Workflow) -> str:
    return workflow.steps({})[0].name


def position(run: Run, workflow: Workflow) -> Position | None:
    """Where the run is, or None when it is done."""
    if run.data["step"] is None:
        return None
    steps = workflow.steps(run.data["results"])
    index = _index(steps, run.data["step"])
    return Position(steps[index], index + 1, len(steps))


def advance(
    run: Run,
    workflow: Workflow,
    agent: Agent,
    roster: Roster | None = None,
    limits: Limits | None = None,
) -> None:
    """Run the current step once and save what happened.

    Without a `roster` or `limits`, the defaults are used, and not the choices of the user.
    """
    roster, limits = roster or load(), limits or load_limits()
    data = run.data
    if data["status"] in FINISHED:
        raise FlowError(f"{run.id} is already {data['status']}.")
    if data["status"] == "waiting":
        raise FlowError(f"{run.id} is waiting for an answer.")

    steps = workflow.steps(data["results"])
    step = steps[_index(steps, data["step"])]

    if data["running"]:
        run.log("interrupted", step=step.name)
    data.update(status="ready", running=True, message=None)
    run.log("started", step=step.name)
    run.save()

    try:
        with approve(data.get("approved", [])):
            outcome = step.action(Context(run, step.name, agent, roster, limits))
        _check(outcome)
    except AgentPaused as error:
        outcome = Pause(str(error))
    except BudgetReached:
        data["running"] = False
        _ask_for_budget(run, step, limits)
        run.save()
        return
    except NeedsApproval as error:
        data["running"] = False
        _ask_for_access(run, step, error.name)
        run.save()
        return
    except Exception as error:
        data.update(status="error", running=False, message=f"{type(error).__name__}: {error}")
        run.log("error", step=step.name, message=data["message"])
        run.save()
        return

    data["running"] = False
    _apply(run, workflow, steps, step, outcome, limits)
    run.save()


def answer(
    run: Run,
    workflow: Workflow,
    choice: str,
    note: str | None = None,
    limits: Limits | None = None,
) -> None:
    """Record the user's decision. The next `advance` uses it."""
    data = run.data
    question = data["question"]
    if data["status"] != "waiting":
        raise FlowError(f"{run.id} is not waiting for an answer.")
    if choice not in question["options"]:
        options = ", ".join(question["options"])
        raise FlowError(f"'{choice}' is not an option. Use one of: {options}.")

    subject = question.get("subject", "")
    run.log("answered", step=data["step"], choice=choice, note=note, subject=subject)
    data.update(status="ready", question=None)
    if question["kind"] == "step":
        data["answer"] = {"choice": choice, "note": note}
    elif choice == "stop":
        _stop(run, note or "Stopped by the user.")
    elif question["kind"] == "budget":
        data["budget_usd"] = spent(run) + (limits or load_limits()).budget_usd
    elif question["kind"] == "access":
        data["approved"] = [*data.get("approved", []), question["action"]]
    else:
        steps = workflow.steps(data["results"])
        step = steps[_index(steps, data["step"])]
        feedback = question["error"] + (f"\n\nFrom the user: {note}" if note else "")
        _go_back(run, steps, step, count=0, feedback=feedback)
    run.save()


def _apply(
    run: Run,
    workflow: Workflow,
    steps: list[Step],
    step: Step,
    outcome: Outcome,
    limits: Limits,
) -> None:
    data = run.data
    if isinstance(outcome, Pause):
        data.update(status="paused", message=outcome.reason)
        run.log("paused", step=step.name, reason=outcome.reason)
        return

    data["answer"] = None
    # An approval is only for the step that asked for it.
    data["approved"] = []
    match outcome:
        case Done():
            data["results"][step.name] = outcome.data
            steps = workflow.steps(data["results"])
            following = _index(steps, step.name) + 1
            run.log("finished", step=step.name, summary=outcome.summary)
            if following < len(steps):
                data["step"] = steps[following].name
            else:
                data.update(status="done", step=None)
        case Ask():
            _ask(run, step, "step", outcome.question, outcome.options, subject=outcome.subject)
        case Stop():
            _stop(run, outcome.reason)
        case Redo():
            run.log("redone", step=step.name, request=outcome.request, summary=outcome.summary)
            _go_back(run, steps, step, count=0, feedback=outcome.request, target=outcome.step)
        case Back():
            run.log("returned", step=step.name, reason=outcome.reason)
            _go_back(run, steps, step, count=0, feedback=None, target=outcome.step)
        case Failed():
            run.log("failed", step=step.name, error=outcome.error)
            used = data["corrections"].get(step.corrected_by, {}).get("count", 0)
            if step.corrected_by and used < limits.corrections:
                _go_back(run, steps, step, count=used + 1, feedback=outcome.error)
            else:
                _ask(
                    run,
                    step,
                    "failure",
                    f"{step.title} did not pass:\n{outcome.error}",
                    {"retry": "Try again, with your note if there is one", "stop": "End the run"},
                    error=outcome.error,
                )


def _go_back(
    run: Run,
    steps: list[Step],
    step: Step,
    count: int,
    feedback: str | None,
    target: str | None = None,
) -> None:
    """Return to the step that corrects this one and forget what came after it."""
    target = target or step.corrected_by or step.name
    run.data["corrections"][target] = {"count": count, "feedback": feedback}
    for stale in steps[_index(steps, target) : _index(steps, step.name) + 1]:
        run.data["results"].pop(stale.name, None)
    run.data["step"] = target


def _ask(
    run: Run,
    step: Step,
    kind: str,
    text: str,
    options: dict[str, str],
    error: str | None = None,
    subject: str = "",
) -> None:
    question = {
        "kind": kind,
        "text": text,
        "options": options,
        "error": error,
        "subject": subject,
    }
    run.data.update(status="waiting", question=question)
    run.log("asked", step=step.name, question=text)


def _ask_for_budget(run: Run, step: Step, limits: Limits) -> None:
    _ask(
        run,
        step,
        "budget",
        f"{step.title} reached the spending limit. This run used about US$ {spent(run):.2f} "
        f"of US$ {budget(run, limits):.2f}, by estimate.",
        {"continue": f"Allow about US$ {limits.budget_usd:.2f} more", "stop": "End the run"},
    )


def _ask_for_access(run: Run, step: Step, action: str) -> None:
    _ask(
        run,
        step,
        "access",
        f"{step.title} wants to do this: {action}. Your rules say to ask you first.",
        {"allow": "Allow this action in this step", "stop": "End the run"},
    )
    run.data["question"]["action"] = action


def _stop(run: Run, reason: str) -> None:
    run.data.update(status="stopped", message=reason)
    run.log("stopped", step=run.data["step"], reason=reason)


def _check(outcome: Outcome) -> None:
    if not isinstance(outcome, Outcome):
        raise TypeError(f"A step returned {type(outcome).__name__}, which is not an outcome.")
    if isinstance(outcome, Done):
        json.dumps(outcome.data)
    if isinstance(outcome, Ask) and not outcome.options:
        raise ValueError("A question needs at least one option.")


def _index(steps: list[Step], name: str) -> int:
    names = [step.name for step in steps]
    if len(set(names)) != len(names):
        raise FlowError("The workflow has two steps with the same name.")
    if name not in names:
        raise FlowError(f"The step '{name}' no longer exists in the workflow.")
    return names.index(name)
