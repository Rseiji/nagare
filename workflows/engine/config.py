"""The settings of Nagare, all in one file of the user: `~/.config/nagare/settings.json`.

The defaults are in `config/settings.json`, which says which fields exist. The installation creates
the file of the user from it, and an update brings what is new without losing their choices.
"""

import copy
import json
import re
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
TYPES = {dict: "an object", list: "a list", str: "a text", bool: "true or false", int: "a number"}


class SettingsError(Exception):
    """The file cannot be used as it is. The message says which field is wrong."""


def user_file() -> Path:
    return config_folder() / "settings.json"


def load() -> dict[str, Any]:
    """Every setting. A field that is not in the file of the user has its default."""
    defaults, path = read(DEFAULTS), user_file()
    if not path.exists():
        return defaults
    mine = read(path)
    _check(defaults, mine, path)
    return _fill(defaults, mine)


def read(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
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
            notes.append(f"{where} is new: {json.dumps(new)}")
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
    return {
        name: _fill(value, mine.get(name, {}))
        if isinstance(value, dict)
        else copy.deepcopy(mine.get(name, value))
        for name, value in defaults.items()
    }


def _check(defaults: dict[str, Any], mine: dict[str, Any], path: Path) -> None:
    def wrong(where: str, message: str) -> SettingsError:
        return SettingsError(f"{path}: '{where}' {message}.")

    def compare(known: dict[str, Any], given: dict[str, Any], place: str) -> None:
        for name, value in given.items():
            where = f"{place}{name}"
            if name not in known:
                raise wrong(where, f"does not exist. There is: {', '.join(known)}")
            expected = type(known[name])
            if type(value) is not expected:
                raise wrong(where, f"must be {TYPES[expected]}")
            if expected is str and not value.strip():
                raise wrong(where, "is empty")
            if expected is dict:
                compare(known[name], value, f"{where}.")

    compare(defaults, mine, "")
    for service, rules in mine.get("access", {}).items():
        for group in GROUPS:
            if rules.get(group, DECISIONS[0]) not in DECISIONS:
                raise wrong(f"access.{service}.{group}", f"must be one of: {', '.join(DECISIONS)}")
        # The names go inside a regular expression.
        for name in rules.get("connections", []):
            if not isinstance(name, str) or not CONNECTION.fullmatch(name):
                raise wrong(f"access.{service}.connections", f"has {name!r}, which is not a name")
