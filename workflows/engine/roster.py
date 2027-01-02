"""Which agent does each kind of task.

The defaults are in `agents/agents.json`. The user changes them in a file of their own, with only
the lines that are different. Both are checked before anything is spent.
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, get_args

from workflows.engine.agent import Level
from workflows.engine.mcp import config_folder

DEFAULTS = Path(__file__).resolve().parents[2] / "agents" / "agents.json"
VERSION = 1

LEVELS: tuple[Level, ...] = get_args(Level)
TASKS = ("design", "base", "split", "tests", "build", "reproduce", "fix")
WITH_LEVELS = ("tests", "build")
"""These happen once for each part, and each part has a level."""

Line = tuple[str, Level | None]
"""A task and its level. The level is None in a task that has none."""


class RosterError(Exception):
    """One of the files cannot be used as it is."""


@dataclass(frozen=True)
class Member:
    name: str
    model: str
    stronger: str | None
    """Who takes over in the second correction."""


@dataclass(frozen=True)
class Row:
    """One line of the table, to show to the user."""

    task: str
    level: Level | None
    agent: Member
    second: Member
    changed: bool


class Roster:
    def __init__(self, agents: dict[str, Member], tasks: dict[Line, str], changed: set[Line]):
        self._agents = agents
        self._tasks = tasks
        self._changed = changed

    def choose(self, task: str, level: Level = "medium", correction: int = 0) -> Member:
        """Who does the task. The second correction goes to a more capable agent."""
        line = (task, level if task in WITH_LEVELS else None)
        if line not in self._tasks:
            raise RosterError(f"There is no agent for the task '{task}' with the level '{level}'.")
        agent = self._agents[self._tasks[line]]
        return self._agents[agent.stronger] if correction >= 2 and agent.stronger else agent

    def rows(self) -> list[Row]:
        return [
            Row(
                task,
                level,
                self.choose(task, level or "medium"),
                self.choose(task, level or "medium", 2),
                (task, level) in self._changed,
            )
            for task, level in _lines()
        ]


def user_file() -> Path:
    return config_folder() / "agents.json"


def load(user: Path | None = None) -> Roster:
    """Read the defaults and, if it exists, the file of the user."""
    agents, tasks = _read(DEFAULTS)
    mine: set[Line] = set()
    if user and user.exists():
        new_agents, new_tasks = _read(user)
        agents |= new_agents
        tasks |= new_tasks
        mine = {line for line, name in tasks.items() if line in new_tasks or name in new_agents}
    missing = [_name(line) for line in _lines() if line not in tasks]
    if missing:
        raise RosterError(f"{DEFAULTS} has no agent for {', '.join(missing)}.")
    where = user if user and user.exists() else DEFAULTS
    for line, name in tasks.items():
        if name not in agents:
            raise RosterError(
                f"{where}: '{_name(line)}' uses the agent '{name}', which does not exist. "
                f"The agents are: {', '.join(agents)}."
            )
    _check_stronger(agents, where)
    return Roster(agents, tasks, mine)


def _lines() -> list[Line]:
    return [
        (task, level) for task in TASKS for level in (LEVELS if task in WITH_LEVELS else (None,))
    ]


def _name(line: Line) -> str:
    return ".".join(part for part in line if part)


def _check_stronger(agents: dict[str, Member], where: Path | None) -> None:
    for first in agents.values():
        seen, agent = {first.name}, first
        while agent.stronger:
            if agent.stronger not in agents:
                raise RosterError(
                    f"{where}: the agent '{agent.name}' has '{agent.stronger}' as the stronger "
                    "one, which does not exist."
                )
            if agent.stronger in seen:
                raise RosterError(f"{where}: '{first.name}' ends up stronger than itself.")
            seen.add(agent.stronger)
            agent = agents[agent.stronger]


def _read(path: Path) -> tuple[dict[str, Member], dict[Line, str]]:
    def wrong(message: str) -> RosterError:
        return RosterError(f"{path}: {message}")

    def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        found = dict(pairs)
        if len(found) != len(pairs):
            raise wrong("the same name appears twice in one place.")
        return found

    try:
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    except (OSError, ValueError) as error:
        raise wrong(f"it cannot be read as JSON: {error}") from error
    if not isinstance(data, dict) or data.get("schemaVersion") != VERSION:
        raise wrong(f'it must be an object with "schemaVersion": {VERSION}.')
    unknown = data.keys() - {"schemaVersion", "agents", "tasks"}
    if unknown:
        raise wrong(f"unknown field: {', '.join(sorted(unknown))}.")
    for field in ("agents", "tasks"):
        if not isinstance(data.get(field, {}), dict):
            raise wrong(f"'{field}' must be an object.")

    agents = {}
    for name, value in data.get("agents", {}).items():
        if not isinstance(value, dict) or value.keys() != {"model", "stronger"}:
            raise wrong(f"the agent '{name}' needs 'model' and 'stronger', and nothing else.")
        model, stronger = value["model"], value["stronger"]
        # It becomes an argument of a command, so it cannot look like an option.
        if not isinstance(model, str) or not re.fullmatch(r"[A-Za-z0-9][\w.:/@\[\]-]*", model):
            raise wrong(f"the model of '{name}' is not a valid name.")
        if stronger is not None and not isinstance(stronger, str):
            raise wrong(f"'stronger' of '{name}' must be the name of an agent, or null.")
        agents[name] = Member(name, model, stronger)

    tasks: dict[Line, str] = {}
    for task, value in data.get("tasks", {}).items():
        if task not in TASKS:
            raise wrong(f"there is no task '{task}'. The tasks are: {', '.join(TASKS)}.")
        levels: tuple[Level | None, ...] = LEVELS if task in WITH_LEVELS else (None,)
        if isinstance(value, str):
            tasks |= {(task, level): value for level in levels}
        elif not isinstance(value, dict):
            raise wrong(f"the task '{task}' needs the name of an agent.")
        elif task not in WITH_LEVELS:
            raise wrong(f"the task '{task}' has no levels. Give it one agent.")
        else:
            for level, name in value.items():
                if level not in LEVELS:
                    raise wrong(
                        f"'{task}' has no level '{level}'. The levels are: {', '.join(LEVELS)}."
                    )
                if not isinstance(name, str):
                    raise wrong(f"'{task}.{level}' needs the name of an agent.")
                tasks[task, level] = name
    return agents, tasks
