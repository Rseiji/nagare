"""The services that Nagare knows, one file for each in hooks/integrations."""

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

FOLDER = Path(__file__).resolve().parent.parent / "hooks" / "integrations"
GROUPS = ("read", "write", "delete")
DECISIONS = ("allow", "ask", "deny")
NAME = re.compile(r"[a-z0-9-]+")
ACTION = re.compile(r"[A-Za-z0-9_-]+")
ADDRESS = re.compile(r"[a-z0-9-]+(\.[a-z0-9-]+)+")


class ManifestError(Exception):
    """A file does not follow hooks/template.json."""


@dataclass(frozen=True)
class Manifest:
    name: str
    title: str
    server: str
    required: tuple[str, ...]
    """Actions that only this service has. They help to find its connection."""
    actions: dict[str, tuple[str, ...]]
    defaults: dict[str, str]
    enabled: bool
    programs: tuple[str, ...]
    """Commands of the terminal that reach the service without Nagare, such as gh."""
    addresses: tuple[str, ...]


def load(folder: Path = FOLDER) -> list[Manifest]:
    found = []
    for path in sorted(folder.glob("*.json")):
        try:
            found.append(_manifest(json.loads(path.read_text(encoding="utf-8"))))
        except KeyError as error:
            raise ManifestError(f"{path.name}: {error} is missing.") from error
        except (ValueError, TypeError, AttributeError) as error:
            raise ManifestError(f"{path.name}: {error}") from error
    names = [manifest.name for manifest in found]
    if len(names) != len(set(names)):
        raise ManifestError("Two files have the same name of service.")
    return found


def _manifest(data: dict[str, Any]) -> Manifest:
    if data["schemaVersion"] != 1:
        raise ValueError("schemaVersion has to be 1")
    if not NAME.fullmatch(data["name"]):
        raise ValueError("name can only have small letters, numbers and hyphens")
    if not isinstance(data["title"], str) or not data["title"].strip():
        raise ValueError("title has to be a text")
    if not data["detect"]["server"].startswith("https://"):
        raise ValueError("detect.server has to start with https://")
    actions = {group: tuple(data["actions"][group]) for group in GROUPS}
    every = [action for group in GROUPS for action in actions[group]]
    for action in every:
        # The names go inside a regular expression and a command.
        if not ACTION.fullmatch(action):
            raise ValueError(f"'{action}' is not the name of an action")
    repeated = {action for action in every if every.count(action) > 1}
    if repeated:
        raise ValueError(f"{', '.join(sorted(repeated))} is in more than one place")
    if not every:
        raise ValueError("there are no actions")
    unknown = set(data["detect"]["requiredTools"]) - set(every)
    if unknown:
        raise ValueError(f"{', '.join(sorted(unknown))} is not in actions")
    defaults = {group: data["defaults"][group] for group in GROUPS}
    for group, decision in defaults.items():
        if decision not in DECISIONS:
            raise ValueError(f"defaults.{group} has to be allow, ask or deny")
    if not isinstance(data["defaults"]["enabled"], bool):
        raise ValueError("defaults.enabled has to be true or false")
    programs, addresses = (tuple(data["terminal"][key]) for key in ("programs", "addresses"))
    if not all(NAME.fullmatch(program) for program in programs):
        raise ValueError("terminal.programs can only have names of commands")
    if not all(ADDRESS.fullmatch(address) for address in addresses):
        raise ValueError("terminal.addresses can only have addresses, without https://")
    return Manifest(
        data["name"],
        data["title"],
        data["detect"]["server"],
        tuple(data["detect"]["requiredTools"]),
        actions,
        defaults,
        data["defaults"]["enabled"],
        programs,
        addresses,
    )
