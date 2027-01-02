"""A new feature in a new repository. For now it ends once the design is chosen."""

import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from workflows import spec
from workflows.engine.agent import AgentReply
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
from workflows.engine.linear import Linear, read_key

SKILLS = Path(__file__).resolve().parent.parent / "skills"

WORKING = "In Progress"
WAITING = "In Review"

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


def build(linear: Callable[[], Linear]) -> Workflow:
    """Create the workflow. `linear` opens the connection when a step needs it."""

    def read_card(context: Context) -> Outcome:
        card = linear().card(context.card)
        return Done({"title": card.title, "original": spec.original_request(card.description)})

    def approve_spec(context: Context) -> Outcome:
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

    def publish_spec(context: Context) -> Outcome:
        original = context.result("read-card")["original"]
        connection = linear()
        card = connection.card(context.card)
        connection.describe(card, spec.card_text(context.spec, original))
        connection.move(card, WORKING)
        return Done()

    def design(context: Context) -> Outcome:
        prompt = f"{skill('nagare-design')}\n\n# The approved spec\n\n{context.spec}"
        if context.answer:
            if context.answer.choice == "stop":
                return Stop(context.answer.note or "Stopped during the design.")
            if context.answer.note:
                prompt += f"\n\n# The user answered\n\n{context.answer.note}"
        reply = context.ask_agent(
            prompt, "complex", context.folder("design"), data_schema=DESIGN_SCHEMA
        )
        if reply.status != "done":
            return _ask_about(reply)
        if len(reply.data["options"]) != 2 or reply.data["recommended"] not in (1, 2):
            raise ValueError("The agent did not give two options and a recommendation.")
        return Done(reply.data)

    def choose_design(context: Context) -> Outcome:
        proposal = context.result("design")
        connection = linear()
        card = connection.card(context.card)
        if context.answer is None:
            connection.move(card, WAITING)
            return _ask_for_design(proposal)
        connection.move(card, WORKING)
        if context.answer.choice == "redo":
            return Redo(context.answer.note or "The user wants two different options.")
        return Done(proposal["options"][int(context.answer.choice) - 1])

    def publish_design(context: Context) -> Outcome:
        text = spec.card_text(
            context.spec,
            context.result("read-card")["original"],
            spec.design_text(context.result("choose-design")),
        )
        connection = linear()
        connection.describe(connection.card(context.card), text)
        return Done()

    steps = [
        Step("read-card", "Read the card", "the script checks the card in Linear", read_card),
        Step("approve-spec", "Approve the spec", "you decide if the work starts", approve_spec),
        Step(
            "publish-spec", "Save the spec", "the script writes the spec in the card", publish_spec
        ),
        Step("design", "Design", "an agent proposes two designs", design),
        Step(
            "choose-design",
            "Choose the design",
            "you pick one of the two",
            choose_design,
            corrected_by="design",
        ),
        Step(
            "publish-design",
            "Save the design",
            "the script writes your choice in the card",
            publish_design,
        ),
    ]
    return Workflow("new-feature", lambda results: steps, check)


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


WORKFLOW = build(lambda: Linear(read_key()))
