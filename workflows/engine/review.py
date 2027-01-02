"""A document goes between its author and a reviewer until nothing grave is left.

The script counts the rounds and decides what comes next. The reviewer can only block a document,
and never approve it. Only the user can accept a problem that is left.

The record of each document is in `documents`, in the state of the run:

- `rounds`: the versions that were sent back, each with its problems and the answers of the author;
- `used`: how many corrections were used. It is apart from the ones of the format;
- `stops`: how many times the run stopped for a decision of the user;
- `checked`: what the reviewer found in the version of now, so that no answer pays for it again;
- `open`: what the chat has to do before a new version is accepted, when the chat is the author;
- `verified`: the fingerprint of the version that passed, or that the user accepted.
"""

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from workflows.engine import verify
from workflows.engine.flow import Ask, Back, Context, Done, FlowError, Outcome, Stop
from workflows.engine.state import Run
from workflows.engine.verify import Problem

MAX_STOPS = 2
"""How often a document stops the run for decisions. After that, they go to the last question."""

SPEC_STEP = "verify-spec"
ANSWERS = ("corrected", "disagree")

_ANSWERS_SCHEMA = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {
            "problem": {"type": "integer"},
            "answer": {"enum": list(ANSWERS)},
            "reason": {"type": "string", "minLength": 1},
        },
        "required": ["problem", "answer", "reason"],
    },
}


@dataclass(frozen=True)
class Document:
    name: str
    """How the run calls it: `spec`, `design` or `split`."""
    kind: str
    text: str
    """What the user reads, and what the next steps follow."""
    attachments: dict[str, str]
    author_model: str | None
    author: str | None = None
    """The step that writes it. Without one, the chat does."""
    project: Path | None = None


# The verification.


def check(context: Context, document: Document, instructions: str) -> Outcome:
    """Verify the version of now, and say what happens to it."""
    record = _record(context, document.name)
    if context.answer and context.answer.choice == "stop":
        return Stop(context.answer.note or "Stopped because of what the reviewer found.")
    problems = _checked(context, document, record, instructions)
    if context.answer:
        outcome = _answered(context, document, record, problems)
        if outcome:
            return outcome
    return _next(context, document, record, problems)


def _checked(
    context: Context, document: Document, record: dict[str, Any], instructions: str
) -> list[Problem]:
    mark = fingerprint(document.text)
    if not record["checked"] or record["checked"]["sha256"] != mark:
        found = context.verify(
            instructions,
            document.kind,
            document.text,
            document.attachments,
            document.author_model,
            document.project,
            _earlier(record),
        )
        # Saved before any question, so the same text is never verified twice.
        record["checked"] = {"sha256": mark, **found.saved}
        context.save()
    return _problems(record)


def _answered(
    context: Context, document: Document, record: dict[str, Any], problems: list[Problem]
) -> Outcome | None:
    """Follow the answer of the user. None when it is not complete, to ask again."""
    answer = context.answer
    note = (answer.note or "").strip()
    about = [problem.title for problem in problems if problem.severity != "warning"]
    if answer.choice == "proceed":
        record["decisions"].append({"kind": "accepted", "about": about, "note": note})
        return _pass(record, problems)
    if document.author is None:
        # The chat writes this one, and sends it with `revise`.
        record["open"] = "correction"
        return _ask_the_chat(context, document, record, problems, note)
    if note:
        record["decisions"].append({"kind": "decided", "about": about, "note": note})
    elif any(problem.severity == "user_decision" for problem in problems):
        return None
    return _send_back(document, record, problems, "used" if answer.choice == "correct" else "stops")


def _next(
    context: Context, document: Document, record: dict[str, Any], problems: list[Problem]
) -> Outcome:
    grave = any(problem.severity == "grave" for problem in problems)
    decisions = [problem for problem in problems if problem.severity == "user_decision"]
    if not grave and not decisions:
        return _pass(record, problems)
    asks = bool(decisions) and record["stops"] < MAX_STOPS
    corrects = grave and record["used"] < context.limits.corrections
    if not asks and not corrects:
        record["open"] = None
        return _ask_what_to_do(document, problems)
    if document.author is None:
        record["open"] = "decision" if asks else "correction"
        return _ask_the_chat(context, document, record, problems)
    if asks:
        return _ask_for_decisions(document, problems)
    return _send_back(document, record, problems, "used")


def _pass(record: dict[str, Any], problems: list[Problem]) -> Done:
    record["verified"] = record["checked"]["sha256"]
    record["open"] = None
    if not problems:
        return Done(summary="The reviewer found no problems. This does not prove there are none.")
    return Done(summary=verify.describe_problems(problems))


def _send_back(
    document: Document, record: dict[str, Any], problems: list[Problem], counter: str
) -> Back:
    _close_round(record, document.text, counter, answers=None)
    count = sum(problem.severity != "warning" for problem in problems)
    return Back(f"the reviewer found {_count(count)}", document.author)


def _close_round(
    record: dict[str, Any], text: str, counter: str, answers: list[dict[str, Any]] | None
) -> None:
    record["rounds"].append(
        {"text": text, "problems": record["checked"]["problems"], "answers": answers}
    )
    record[counter] += 1
    record["checked"] = record["open"] = None


# The questions.


def _ask_for_decisions(document: Document, problems: list[Problem]) -> Ask:
    return Ask(
        f"The reviewer read the {document.name}. Some problems need a choice that only you can "
        f"make:\n\n{verify.describe_problems(problems)}\n\n"
        "Answer every line marked with YOUR DECISION, in one note. The author corrects the "
        "others.",
        {
            "decide": "Your answers, in the note. The author redoes the document with them",
            "stop": "End the run",
        },
    )


def _ask_the_chat(
    context: Context,
    document: Document,
    record: dict[str, Any],
    problems: list[Problem],
    note: str = "",
) -> Ask:
    if record["open"] == "decision":
        what = "Answer every line marked with YOUR DECISION. The chat writes the answers in the"
    else:
        what = "The chat corrects the"
    left = max(context.limits.corrections - record["used"], 0)
    text = (
        f"The reviewer read the text, before you approve it, and found problems:\n\n"
        f"{verify.describe_problems(problems)}\n\n"
        f"{what} text, and sends it with an answer to each problem: "
        f"nagare revise {context.run_id} --spec <file> --answers <file>\n"
        f"Corrections left: {left}."
    )
    if note:
        text += f"\n\nFrom the user: {note}"
    return Ask(text, {"stop": "End the run"})


def _ask_what_to_do(document: Document, problems: list[Problem]) -> Ask:
    note = (
        "One more correction. The note can say what to do"
        if document.author is None
        else "One more correction, with what you want in the note"
    )
    return Ask(
        f"The corrections of the {document.name} ended, and the reviewer still finds this:\n\n"
        f"{verify.describe_problems(problems)}",
        {
            "correct": note,
            "proceed": "Continue with these problems. They are recorded as accepted by you",
            "stop": "End the run",
        },
    )


# The author.


def corrects(context: Context, name: str) -> bool:
    """If the author has a version to correct, and not one to write from nothing."""
    rounds = _record(context, name)["rounds"]
    return bool(rounds) and rounds[-1]["answers"] is None


def correction(context: Context, name: str) -> int:
    """How many corrections the reviewer already asked for. The second needs a better agent."""
    return _record(context, name)["used"] if corrects(context, name) else 0


def schema(context: Context, name: str, data: dict[str, Any]) -> dict[str, Any]:
    """In a correction, the author also answers each problem."""
    if not corrects(context, name):
        return data
    return {
        **data,
        "properties": {**data["properties"], "answers": _ANSWERS_SCHEMA},
        "required": [*data["required"], "answers"],
    }


def to_correct(context: Context, name: str) -> str:
    """What the author receives to correct the last version, or nothing in the first one."""
    if not corrects(context, name):
        return ""
    last = _record(context, name)["rounds"][-1]
    problems = [Problem(**problem) for problem in last["problems"]]
    return (
        "# The version to correct\n\n"
        "Someone read this version and found the problems below. Write the whole document again, "
        "and keep what nobody complained about. In `answers`, answer each problem by its number, "
        "except the warnings, which you may leave out:\n\n"
        "- `corrected`, and say what you changed;\n"
        "- `disagree`, if it is not a problem, and say why. Then do not change it.\n\n"
        f"What the user decided is not open to discussion.\n\n{last['text'].strip()}\n\n"
        f"# The problems\n\n{verify.describe_problems(problems)}"
    )


def take_answers(context: Context, name: str, data: dict[str, Any]) -> str | None:
    """Keep the answers of the author apart from the document, or say what is missing."""
    answers = data.pop("answers", [])
    if not corrects(context, name):
        return None
    last = _record(context, name)["rounds"][-1]
    error = wrong_answers(answers, last["problems"])
    if not error:
        last["answers"] = answers
    return error


def wrong_answers(answers: list[dict[str, Any]], problems: list[dict[str, Any]]) -> str | None:
    """Every problem that blocks the document needs one answer."""
    numbers = [answer["problem"] for answer in answers]
    blocking = {i for i, item in enumerate(problems, 1) if item["severity"] != "warning"}
    if len(set(numbers)) != len(numbers):
        return "A problem has two answers."
    unknown = sorted(set(numbers) - set(range(1, len(problems) + 1)))
    if unknown:
        return f"There is no problem with these numbers: {unknown}."
    missing = sorted(blocking - set(numbers))
    return f"These problems have no answer: {missing}." if missing else None


def read_answers(text: str) -> list[dict[str, Any]]:
    """The answers that the chat writes, one in each line: `2. disagree: the reason`."""
    found = []
    for line in filter(None, map(str.strip, text.splitlines())):
        match = re.fullmatch(rf"(\d+)\. +({'|'.join(ANSWERS)}): *(\S.*)", line)
        if not match:
            raise FlowError(
                f"This line is not an answer: '{line}'. Use one line for each problem, such as "
                "'1. corrected: what changed' or '2. disagree: the reason'."
            )
        found.append({"problem": int(match[1]), "answer": match[2], "reason": match[3]})
    return found


def revise(run: Run, text: str, answers: str, author_model: str | None) -> None:
    """Receive a new version from the chat. It approves nothing: the reviewer reads it again."""
    record = run.data.get("documents", {}).get("spec")
    if run.data["status"] != "waiting" or run.data["step"] != SPEC_STEP or not record:
        raise FlowError(f"{run.id} is not waiting for a new version of the spec.")
    if not record["open"]:
        raise FlowError("The corrections ended. The user has to answer the question first.")
    given = read_answers(answers)
    error = wrong_answers(given, record["checked"]["problems"])
    if error:
        raise FlowError(error)
    _close_round(record, run.spec, "stops" if record["open"] == "decision" else "used", given)
    if author_model:
        run.data["author_model"] = author_model
    run.data.update(status="ready", question=None, answer=None)
    run.log("revised", step=SPEC_STEP)
    run.write_spec(text)
    run.save()


def restart(context: Context, name: str) -> None:
    """The user asked for another document, so the count starts again. The decisions stay."""
    record = _record(context, name)
    record.update(_new(), decisions=record["decisions"])


# A change that the user accepts during the work.


def check_change(
    context: Context,
    text: str,
    attachments: dict[str, str],
    author_model: str | None,
    project: Path,
    instructions: str,
) -> list[Problem]:
    """What the reviewer says of it. There is no loop, because the user decides each time."""
    document = Document("changes", verify.CHANGE, text, attachments, author_model, project=project)
    return _checked(context, document, _record(context, "changes"), instructions)


def accept_change(context: Context, text: str) -> None:
    """It passed, or the user wants it anyway."""
    _record(context, "changes").setdefault("passed", []).append(fingerprint(text))


def require_change(context: Context, text: str) -> None:
    if fingerprint(text) not in _record(context, "changes").get("passed", []):
        raise FlowError("A change to the spec was not verified, so nothing was created from it.")


def blocks(problems: list[Problem]) -> bool:
    return any(problem.severity != "warning" for problem in problems)


# What the user decided, and the lock.


def decided(context: Context) -> list[str]:
    """What the user answered to the reviewer. It goes to the card and to every later agent."""
    lines = []
    for name, record in context.documents.items():
        for item in record["decisions"]:
            about = "; ".join(item["about"])
            note = " ".join(item["note"].split())
            if item["kind"] == "accepted":
                text = f"Accepted as it is in the {name}: {about}"
                lines.append(f"{text} (note of the user: {note})" if note else text)
            else:
                lines.append(f"About the {name}, to '{about}' the user answered: {note}")
    return lines


def left(context: Context, name: str) -> str:
    """What the reviewer still says of a document that passed, for who approves it."""
    record = context.documents.get(name)
    problems = _problems(record) if record and record["checked"] else []
    if not problems:
        return ""
    return f"What the reviewer still says about it:\n\n{verify.describe_problems(problems)}\n\n"


def require(context: Context, name: str, text: str) -> None:
    """The lock: nothing is created from a text that was neither verified nor accepted."""
    record = context.documents.get(name)
    if not record or record["verified"] != fingerprint(text):
        raise FlowError(
            f"The {name} in use is not the one that was verified, so nothing was created from it."
        )


def fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


# The record.


def _new() -> dict[str, Any]:
    return {
        "rounds": [],
        "used": 0,
        "stops": 0,
        "checked": None,
        "open": None,
        "verified": None,
        "decisions": [],
    }


def _record(context: Context, name: str) -> dict[str, Any]:
    return context.documents.setdefault(name, _new())


def _problems(record: dict[str, Any]) -> list[Problem]:
    return [Problem(**problem) for problem in record["checked"]["problems"]]


def _earlier(record: dict[str, Any]) -> str:
    """The versions that were sent back, so the reviewer does not start the same discussion."""
    texts = []
    for number, past in enumerate(record["rounds"], 1):
        problems = [Problem(**problem) for problem in past["problems"]]
        answers = [
            f"{item['problem']}. {item['answer']}: {item['reason']}"
            for item in past["answers"] or []
        ]
        texts.append(
            f"Round {number}, the problems:\n\n{verify.describe_problems(problems)}\n\n"
            f"Round {number}, the answers of the author:\n\n" + "\n".join(answers)
        )
    return "\n\n".join(texts)


def _count(number: int) -> str:
    return "1 problem" if number == 1 else f"{number} problems"
