"""The messages that show where a run is: who acts, a bar, the step and what it does.

The chat reads them, so they have no colors and never move the cursor.
"""

import codecs
import re
from typing import TextIO

from workflows.engine import flow
from workflows.engine.flow import Position, Workflow
from workflows.engine.state import Run

WIDTH = 20
ERROR_LINES = 2

SPLIT = "split"
"""The step that creates other steps. Nobody knows the total before it ends."""

ACTORS = {"script": "🔧", "agent": "🤖", "you": "👤"}
STATES = {
    "waiting": "🙋",
    "paused": "⏸️",
    "interrupted": "⚠️",
    "error": "❌",
    "stopped": "🛑",
    "done": "✅",
}
AGAIN = "🔁"

PLAIN = {"█": "#", "░": "-", "…": "...", "·": "-", "\ufe0f": ""}
PLAIN |= {emoji[0]: "*" for emoji in (*ACTORS.values(), *STATES.values(), AGAIN)}


def actor(description: str) -> str:
    """Who acts, which is the first one that the description of a step names."""
    found = re.search(r"\b(script|agent|you)\b", description)
    return found[1] if found else "script"


def started(run: Run, workflow: Workflow) -> str:
    place = flow.position(run, workflow)
    step = place.step
    return (
        f"\n{ACTORS[actor(step.description)]} {step.title}: {step.description}\n"
        f"   {_where(run, workflow, place)}"
    )


def ended(run: Run, workflow: Workflow, title: str, before: int) -> list[str]:
    """What happened in the step with this title, from the entry `before` of the history.

    A question, a pause or an error is not here, because `status` shows it.
    """
    lines = []
    for entry in run.data["history"][before:]:
        match entry["event"]:
            case "interrupted":
                lines.append(
                    f"{STATES['interrupted']} {title}: it was interrupted before, "
                    "so it ran again from the start"
                )
            case "failed":
                lines.append(f"{STATES['error']} {title} did not pass: {_short(entry['error'])}")
            case "redone":
                target = flow.position(run, workflow).step.title
                lines.append(f"{AGAIN} {title}: back to '{target}', as you asked")
                if entry.get("summary"):
                    lines.append(entry["summary"])
            case "returned":
                target = flow.position(run, workflow).step.title
                lines.append(f"{AGAIN} {title}: back to '{target}', because {entry['reason']}")
            case "finished":
                summary = entry.get("summary")
                lines.append(f"{STATES['done']} {title}" + (f": {summary}" if summary else ""))
    return lines


def status(run: Run, workflow: Workflow | None, state: str) -> str:
    """Where the run is now. A run that ended does not need its workflow."""
    if state == "done":
        count = len(run.data["results"])
        return (
            f"{STATES[state]} {run.id}: {state}\n   {_bar(count, count)}  {count} of {count} steps"
        )
    if state == "stopped":
        return f"{STATES[state]} {run.id}: {state}"
    place = flow.position(run, workflow)
    step = place.step
    emoji = STATES.get(state) or ACTORS[actor(step.description)]
    return (
        f"{emoji} {run.id}: {state}\n"
        f"   {_where(run, workflow, place)}\n"
        f"   {step.title}: {step.description}"
    )


def never_crash(stream: TextIO) -> None:
    """Make an output that cannot write a character use a plain one in its place."""
    if hasattr(stream, "reconfigure"):
        codecs.register_error("nagare", _plain)
        stream.reconfigure(errors="nagare")


def _plain(error: UnicodeError) -> tuple[str, int]:
    if not isinstance(error, UnicodeEncodeError):
        raise error
    text = error.object[error.start : error.end]
    return "".join(PLAIN.get(character, "?") for character in text), error.end


def _where(run: Run, workflow: Workflow, place: Position) -> str:
    finished = place.number - 1
    results = run.data["results"]
    if SPLIT not in results and any(step.name == SPLIT for step in workflow.steps(results)):
        # Without a total, a bar with an end would promise too much, and then go back.
        return f"{'█' * finished}░…  step {place.number} of at least {place.total}"
    return f"{_bar(finished, place.total)}  step {place.number} of {place.total}"


def _bar(finished: int, total: int) -> str:
    """It is only full when everything ended."""
    full = WIDTH * finished // total
    return "█" * full + "░" * (WIDTH - full)


def _short(error: str) -> str:
    lines = error.strip().splitlines()
    left = len(lines) - ERROR_LINES
    if left <= 0:
        return "\n   ".join(lines)
    return "\n   ".join([*lines[:ERROR_LINES], f"… and {left} more lines"])
