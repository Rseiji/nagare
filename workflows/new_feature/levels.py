"""How hard a part of a feature is, and so which agent builds it.

The agent that splits the feature says which modules each part has and answers questions of yes or
no. The level comes from here, so that no agent chooses a model.
"""

import re
from pathlib import PurePosixPath
from typing import Any

from workflows.engine.agent import Level
from workflows.engine.roster import LEVELS

HARD = "hard_algorithm"
RISKS = {
    "concurrency": "concurrency",
    "security": "security",
    "user_data": "data of the user",
}
"""What can go wrong without anyone seeing it. The answers of the agent, and how to name them."""

QUESTIONS = (HARD, *RISKS)
MAX_SIMPLE_CRITERIA = 3


def modules(part: dict[str, Any]) -> set[str]:
    """The modules of a part, or of a design, without the tests and the documents."""
    return {name for name in paths(part["modules"]) if not is_test(name) and not is_document(name)}


def paths(names: list[str]) -> set[str]:
    """Only the files and packages, without what an agent wrote around them.

    A name can come as `app.py (new)`, or with two files, as `app.py and core/data.py`.
    """
    found = set()
    for name in names:
        text = re.sub(r"\([^)]*\)", " ", name).replace("`", " ").strip()
        files = [word for word in re.split(r"[\s,;]+", text) if re.search(r"[./]", word)]
        found |= {path.removeprefix("./").rstrip("/") for path in files or [text]}
    return found - {"", "."}


def is_test(name: str) -> bool:
    path = PurePosixPath(name)
    return (
        bool({"test", "tests"} & set(path.parts))
        or path.match("test_*.py")
        or path.match("*_test.py")
    )


def is_document(name: str) -> bool:
    path = PurePosixPath(name)
    return path.suffix.lower() in (".md", ".rst") or path.parts[:1] == ("docs",)


def classify(part: dict[str, Any], risks: list[str]) -> tuple[Level, str]:
    """The level of a part, and why. `risks` are the ones that the script found by itself."""
    many, criteria = len(modules(part)), len(part["criteria"])
    why = [_count(many, "module", "modules"), _count(criteria, "criterion", "criteria")]
    level = 1 if many > 1 or criteria > MAX_SIMPLE_CRITERIA else 0
    if part[HARD]:
        level = 2
        why.append("a hard algorithm")
    risks = [name for question, name in RISKS.items() if part[question]] + risks
    if risks:
        # Many risks still raise only one level.
        level = min(level + 1, len(LEVELS) - 1)
        why.append(f"risk: {', '.join(risks)}")
    return LEVELS[level], "; ".join(why)


def _count(number: int, one: str, many: str) -> str:
    return f"{number} {one if number == 1 else many}"
