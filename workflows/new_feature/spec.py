"""The format of a spec and of the card that shows it.

The sections are found by their order, so they can be written in any language.
"""

import re
from dataclasses import dataclass
from typing import Any

SECTIONS = ["problem", "what is in", "what is out", "acceptance criteria", "technology and limits"]
CRITERIA = 3
ORIGINAL = "## Original request"


class SpecError(ValueError):
    """The spec does not follow the format."""


@dataclass(frozen=True)
class Spec:
    title: str
    criteria: list[str]


def parse(text: str) -> Spec:
    """Read a spec, or say everything that is wrong with it."""
    lines = text.strip().splitlines()
    problems = []
    title = lines[0].removeprefix("# ").strip() if lines and lines[0].startswith("# ") else ""
    if not title:
        problems.append("the first line must be a title, such as '# Name of the feature'")

    parts = re.split(r"^## +(.+)$", text, flags=re.MULTILINE)
    headings, bodies = parts[1::2], [body.strip() for body in parts[2::2]]
    if len(headings) != len(SECTIONS):
        problems.append(
            f"it needs {len(SECTIONS)} '## ' sections in this order: {', '.join(SECTIONS)}; "
            f"it has {len(headings)}"
        )
        raise SpecError(_explain(problems))
    problems += [
        f"the section '{name}' is empty"
        for name, body in zip(headings, bodies, strict=True)
        if not body
    ]

    found = re.findall(r"^(\d+)\. +(.+)$", bodies[CRITERIA], flags=re.MULTILINE)
    if [int(number) for number, _ in found] != list(range(1, len(found) + 1)) or not found:
        problems.append("the acceptance criteria must be a list numbered 1, 2, 3 and so on")
    if problems:
        raise SpecError(_explain(problems))
    return Spec(title, [criterion.strip() for _, criterion in found])


def _explain(problems: list[str]) -> str:
    return "The spec is not ready: " + "; ".join(problems) + "."


def original_request(description: str) -> str:
    """What the user wrote in the card, even if an earlier run already changed it."""
    return description.split(ORIGINAL)[-1].strip()


def card_text(spec: str, original: str, design: str = "", changes: str = "") -> str:
    """The whole text of the card. It keeps what the user had written."""
    parts = [spec.strip(), changes.strip(), design.strip()]
    if original:
        parts.append(f"{ORIGINAL}\n\n{original}")
    return "\n\n".join(part for part in parts if part)


def same_text(one: str, other: str) -> bool:
    """Compare only words, numbers and signs, because the board may rewrite the Markdown."""

    def content(text: str) -> list[str]:
        text = re.sub(r"\[([^\]]*)\]\(<?https?://([^)>]*)>?\)", without_link, text)
        return re.findall(r"[^\W_]+|[<>=%]", text)

    def without_link(found: re.Match[str]) -> str:
        """The board may make a link of a name such as app.py, which also looks like an address."""
        same = content(found[1]) == content(found[2])
        return found[1] if same else found[0]

    return content(one) == content(other)


def part_text(part: dict[str, Any], criteria: list[str], model: str) -> str:
    """The text of the subtask of one part."""
    lines = [part["description"], "", "**Acceptance criteria**", ""]
    lines += [f"{number}. {criteria[number - 1]}" for number in sorted(part["criteria"])]
    lines += ["", f"**Model:** {model}, level {part['level']}. {part['reason']}"]
    return "\n".join(lines)


def split_text(parts: list[dict[str, Any]], criteria: list[str]) -> str:
    """The whole split, as one document. It has no model, which the settings can change."""
    texts = []
    for number, part in enumerate(parts, 1):
        lines = [f"## Part {number}: {part['title']}", "", part["description"], ""]
        lines += ["**Acceptance criteria**", ""]
        lines += [f"{i}. {criteria[i - 1]}" for i in sorted(part["criteria"])]
        lines += ["", "**Modules:** " + ", ".join(f"`{name}`" for name in part["modules"])]
        lines += ["", f"**Level:** {part['level']}. {part['reason']}"]
        texts.append("\n".join(lines))
    return "\n\n".join(texts)


def proposal_text(proposal: dict[str, Any]) -> str:
    """The two designs, as the user reads them."""
    texts = [
        design_text(option, f"## Option {number}")
        for number, option in enumerate(proposal["options"], start=1)
    ]
    advice = f"The agent recommends option {proposal['recommended']}: {proposal['reason']}"
    return "\n\n".join([*texts, advice])


def design_text(option: dict[str, Any], heading: str = "## Chosen design") -> str:
    """Show one design option in Markdown."""
    lines = [f"{heading}: {option['name']}", "", option["summary"], "", "**Modules**", ""]
    lines += [f"- `{item['name']}`: {item['responsibility']}" for item in option["modules"]]
    lines += ["", f"**Data:** {option['data']}", "", "**Libraries**", ""]
    lines += [f"- `{item['name']}`: {item['reason']}" for item in option["libraries"]] or ["- none"]
    lines += ["", f"**Good at:** {option['strengths']}", "", f"**Weak at:** {option['weaknesses']}"]
    return "\n".join(lines)
