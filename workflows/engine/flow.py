"""The engine: it runs one step at a time and saves the state around each one.

A step that was interrupted runs again from the start. So a step that creates
something outside the run folder must first check whether it already exists.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from workflows.engine.agent import Agent, AgentReply, AgentRequest
from workflows.engine.state import FINISHED, Run

MAX_CORRECTIONS = 2


class FlowError(Exception):
    """The command does not fit the current state of the run."""


# What a step can return.


@dataclass(frozen=True)
class Done:
    """The step finished. `data` must be JSON and is available to later steps."""

    data: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Ask:
    """Only the user can decide. The step runs again with the answer."""

    question: str
    options: dict[str, str]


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


Outcome = Done | Ask | Failed | Pause | Stop


@dataclass(frozen=True)
class Answer:
    choice: str
    note: str | None = None


class Context:
    """What a step can see and use."""

    def __init__(self, run: Run, step: str, agent: Agent):
        self._run = run
        self._step = step
        self._agent = agent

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

    def ask_agent(self, prompt: str) -> AgentReply:
        """Call the agent and record what it used, even if the step fails later."""
        request = AgentRequest(self._step, prompt, self.correction, self.feedback)
        reply = self._agent.run(request)
        usage = reply.usage
        self._run.data["calls"].append(
            {
                "step": self._step,
                "correction": self.correction,
                "model": usage.model,
                "input_tokens": usage.input_tokens,
                "output_tokens": usage.output_tokens,
                "cost_usd": usage.cost_usd,
            }
        )
        self._run.save()
        return reply


@dataclass(frozen=True)
class Step:
    name: str
    title: str
    description: str
    action: Callable[[Context], Outcome]
    corrected_by: str | None = None
    """The earlier step that runs again when this one fails."""


@dataclass(frozen=True)
class Workflow:
    name: str
    steps: Callable[[dict[str, Any]], list[Step]]
    """Receives the results so far, so a step can define the ones after it."""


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


def advance(run: Run, workflow: Workflow, agent: Agent) -> None:
    """Run the current step once and save what happened."""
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
        outcome = step.action(Context(run, step.name, agent))
        _check(outcome)
    except Exception as error:
        data.update(status="error", running=False, message=f"{type(error).__name__}: {error}")
        run.log("error", step=step.name, message=data["message"])
        run.save()
        return

    data["running"] = False
    _apply(run, workflow, steps, step, outcome)
    run.save()


def answer(run: Run, workflow: Workflow, choice: str, note: str | None = None) -> None:
    """Record the user's decision. The next `advance` uses it."""
    data = run.data
    question = data["question"]
    if data["status"] != "waiting":
        raise FlowError(f"{run.id} is not waiting for an answer.")
    if choice not in question["options"]:
        options = ", ".join(question["options"])
        raise FlowError(f"'{choice}' is not an option. Use one of: {options}.")

    run.log("answered", step=data["step"], choice=choice, note=note)
    data.update(status="ready", question=None)
    if question["kind"] == "step":
        data["answer"] = {"choice": choice, "note": note}
    elif choice == "stop":
        _stop(run, note or "Stopped after a failed check.")
    else:
        steps = workflow.steps(data["results"])
        step = steps[_index(steps, data["step"])]
        feedback = question["error"] + (f"\n\nFrom the user: {note}" if note else "")
        _go_back(run, steps, step, count=0, feedback=feedback)
    run.save()


def _apply(run: Run, workflow: Workflow, steps: list[Step], step: Step, outcome: Outcome) -> None:
    data = run.data
    if isinstance(outcome, Pause):
        data.update(status="paused", message=outcome.reason)
        run.log("paused", step=step.name, reason=outcome.reason)
        return

    data["answer"] = None
    match outcome:
        case Done():
            data["results"][step.name] = outcome.data
            steps = workflow.steps(data["results"])
            following = _index(steps, step.name) + 1
            run.log("finished", step=step.name)
            if following < len(steps):
                data["step"] = steps[following].name
            else:
                data.update(status="done", step=None)
        case Ask():
            _ask(run, step, "step", outcome.question, outcome.options)
        case Stop():
            _stop(run, outcome.reason)
        case Failed():
            run.log("failed", step=step.name, error=outcome.error)
            used = data["corrections"].get(step.corrected_by, {}).get("count", 0)
            if step.corrected_by and used < MAX_CORRECTIONS:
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


def _go_back(run: Run, steps: list[Step], step: Step, count: int, feedback: str) -> None:
    """Return to the step that corrects this one and forget what came after it."""
    target = step.corrected_by or step.name
    run.data["corrections"][target] = {"count": count, "feedback": feedback}
    for stale in steps[_index(steps, target) : _index(steps, step.name) + 1]:
        run.data["results"].pop(stale.name, None)
    run.data["step"] = target


def _ask(
    run: Run, step: Step, kind: str, text: str, options: dict[str, str], error: str | None = None
) -> None:
    question = {"kind": kind, "text": text, "options": options, "error": error}
    run.data.update(status="waiting", question=question)
    run.log("asked", step=step.name, question=text)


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
