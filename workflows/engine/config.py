"""The settings of Nagare, all in one file of the user: `~/.config/nagare/settings.json`.

The defaults are in `config/settings.json`, which says which fields exist. The installation creates
the file of the user from it, and an update brings what is new without losing their choices.
"""

import copy
import json
import math
import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from adapters import claude_code
from adapters.claude_hooks import Choice
from adapters.manifests import DECISIONS, GROUPS
from workflows.engine.mcp import config_folder

DEFAULTS = Path(__file__).resolve().parents[2] / "config" / "settings.json"
VERSION = 1
CONNECTION = re.compile(r"[A-Za-z0-9_-]+")
TYPES = {
    dict: "an object",
    list: "a list",
    str: "a text",
    bool: "true or false",
    int: "a whole number",
    float: "a number",
}
FREE = ("agents", "tasks")
"""The user can add names here. `roster.py` checks what is inside."""


class SettingsError(Exception):
    """The file cannot be used as it is. The message says which field is wrong."""


@dataclass(frozen=True)
class Limits:
    budget_usd: float
    """Estimated spending allowed per run. The user can allow the same amount again."""
    corrections: int
    review_rounds: int
    """How often the user can ask for changes in the same pull request."""
    reproduce_tries: int
    """How often the user can give more details of a bug that did not appear."""
    parts: int
    """The most parts that a feature can have."""


@dataclass(frozen=True)
class Branches:
    feature: bool
    """A feature has its own branch, which gathers the pull requests of its parts."""
    merge_parts: bool
    """The script merges those pull requests. Without that branch, it never does."""


def user_file() -> Path:
    return config_folder() / "settings.json"


def load(path: Path | None = None) -> dict[str, Any]:
    """Every setting. A field that is not in the file has its default.

    Without a path, it is the file of the user, which may not exist.
    """
    defaults = read(DEFAULTS)
    if path is None:
        path = user_file()
        if not path.exists():
            return defaults
    mine = read(path)
    _check(defaults, mine, path)
    return _fill(defaults, mine)


def read(path: Path) -> dict[str, Any]:
    def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        found = dict(pairs)
        if len(found) != len(pairs):
            raise SettingsError(f"{path}: the same name appears twice in one place.")
        return found

    try:
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    except (OSError, ValueError) as error:
        raise SettingsError(f"{path} cannot be read as JSON: {error}") from error
    if not isinstance(data, dict) or data.get("schemaVersion") != VERSION:
        raise SettingsError(f'{path} must be an object with "schemaVersion": {VERSION}.')
    return data


def save(data: dict[str, Any]) -> Path | None:
    """Write the file of the user. Return the backup of what was there, if there was something."""
    path, backup = user_file(), None
    if path.exists():
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        backup = path.parent / "backups" / stamp / path.name
        claude_code.write(backup, path.read_bytes())
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    claude_code.write(path.resolve(), text.encode())
    return backup


def limits(data: dict[str, Any] | None = None) -> Limits:
    """The limits of these settings. Without them, the defaults."""
    values = (data or read(DEFAULTS))["limits"]
    return Limits(
        values["budgetUsd"],
        values["corrections"],
        values["reviewRounds"],
        values["reproduceTries"],
        values["parts"],
    )


def branches(data: dict[str, Any] | None = None) -> Branches:
    """How the work goes to GitHub with these settings. Without them, the defaults."""
    values = (data or read(DEFAULTS))["git"]
    return Branches(values["featureBranch"], values["featureBranch"] and values["mergeParts"])


def rows(data: dict[str, Any]) -> list[tuple[str, str, bool]]:
    """Every setting to show to the user: its place, its value and if it is not the default."""
    defaults = dict(_leaves(read(DEFAULTS), ""))
    return [
        (
            place,
            json.dumps(value, ensure_ascii=False),
            place not in defaults or value != defaults[place],
        )
        for place, value in _leaves(data, "")
        if place != "schemaVersion"
    ]


def _leaves(data: dict[str, Any], place: str) -> Iterator[tuple[str, Any]]:
    for name, value in data.items():
        if isinstance(value, dict):
            yield from _leaves(value, f"{place}{name}.")
        else:
            yield f"{place}{name}", value


# The access rules.


def choices(data: dict[str, Any]) -> dict[str, Choice]:
    return {
        service: Choice(
            item["enabled"],
            {group: item[group] for group in GROUPS},
            tuple(sorted(item["connections"])),
            item["onlyNagare"],
        )
        for service, item in data["access"].items()
    }


def with_choices(data: dict[str, Any], chosen: dict[str, Choice]) -> dict[str, Any]:
    result = copy.deepcopy(data)
    for service, choice in chosen.items():
        result["access"][service] = {
            "enabled": choice.enabled,
            **{group: choice.groups[group] for group in GROUPS},
            "connections": sorted(choice.connections),
            "onlyNagare": choice.only_nagare,
        }
    return result


# An update.


def update(
    before: dict[str, Any], after: dict[str, Any], mine: dict[str, Any] | None
) -> tuple[dict[str, Any], list[str]]:
    """Bring the new defaults to the settings of the user. Also return what to tell them.

    `before` has the defaults of the version that was installed. A value that is different from
    it was chosen by the user, and stays. An access rule always stays.
    """
    if mine is None:
        return copy.deepcopy(after), []
    notes: list[str] = []
    result = _merge(before, after, mine, "", notes)
    _check(after, result, user_file())
    return result, notes


def _merge(
    before: dict[str, Any],
    after: dict[str, Any],
    mine: dict[str, Any],
    place: str,
    notes: list[str],
) -> dict[str, Any]:
    result = {}
    for name, new in after.items():
        where = f"{place}{name}"
        old = before.get(name)
        if name not in mine:
            result[name] = copy.deepcopy(new)
            notes.append(
                f"{where} is new" + ("" if isinstance(new, dict) else f": {json.dumps(new)}")
            )
        elif isinstance(new, dict) and isinstance(mine[name], dict):
            old = old if isinstance(old, dict) else {}
            result[name] = _merge(old, new, mine[name], f"{where}.", notes)
        elif name not in before or new in (old, mine[name]):
            result[name] = mine[name]
        elif mine[name] == old and not where.startswith("access."):
            result[name] = copy.deepcopy(new)
            notes.append(f"{where} follows the new default: {json.dumps(new)}")
        else:
            result[name] = mine[name]
            notes.append(
                f"{where} stays {json.dumps(mine[name])}. The default is now {json.dumps(new)}"
            )
    for name in mine.keys() - after.keys():
        if name in before:
            notes.append(f"{place}{name} does not exist anymore, and was removed")
        else:
            # It was never a setting, so it is probably a mistake in the name.
            result[name] = mine[name]
    return result


def _fill(defaults: dict[str, Any], mine: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(defaults | mine)
    for name, value in defaults.items():
        # In a task, one name can take the place of an object.
        if isinstance(value, dict) and isinstance(result[name], dict):
            result[name] = _fill(value, result[name])
    return result


def _check(defaults: dict[str, Any], mine: dict[str, Any], path: Path) -> None:
    def wrong(where: str, message: str) -> SettingsError:
        return SettingsError(f"{path}: '{where}' {message}.")

    def compare(known: dict[str, Any], given: dict[str, Any], place: str) -> None:
        for name, value in given.items():
            where = f"{place}{name}"
            if name not in known:
                raise wrong(where, f"does not exist. There is: {', '.join(known)}")
            expected = type(known[name])
            if type(value) is not expected and (expected, type(value)) != (float, int):
                raise wrong(where, f"must be {TYPES[expected]}")
            if expected is str and not value.strip():
                raise wrong(where, "is empty")
            if expected is dict and where not in FREE:
                compare(known[name], value, f"{where}.")

    compare(defaults, mine, "")
    for name, value in mine.get("limits", {}).items():
        least = 1 if name == "parts" else 0
        if name == "budgetUsd" and not (math.isfinite(value) and value > 0):
            raise wrong("limits.budgetUsd", "must be more than 0")
        if value < least:
            raise wrong(f"limits.{name}", f"must be {least} or more")
    for service, rules in mine.get("access", {}).items():
        for group in GROUPS:
            if rules.get(group, DECISIONS[0]) not in DECISIONS:
                raise wrong(f"access.{service}.{group}", f"must be one of: {', '.join(DECISIONS)}")
        # The names go inside a regular expression.
        for name in rules.get("connections", []):
            if not isinstance(name, str) or not CONNECTION.fullmatch(name):
                raise wrong(f"access.{service}.connections", f"has {name!r}, which is not a name")
