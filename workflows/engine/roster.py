"""Which agent does each kind of task.

The table is in `agents` and `tasks` of the settings. It is checked before anything is spent.
"""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, get_args

from workflows.engine import config
from workflows.engine.agent import Level
from workflows.engine.config import SettingsError

LEVELS: tuple[Level, ...] = get_args(Level)
TASKS = ("design", "base", "split", "tests", "build", "reproduce", "fix")
WITH_LEVELS = ("tests", "build")
"""These happen once for each part, and each part has a level."""

REVIEWERS = ("reviewer", "reviewer-alternative")
"""Who verifies a document, in order of preference. The author decides which one is used."""

FAMILIES = ("haiku", "sonnet", "opus", "fable")

Line = tuple[str, Level | None]
"""A task and its level. The level is None in a task that has none."""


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
            raise SettingsError(
                f"There is no agent for the task '{task}' with the level '{level}'."
            )
        agent = self._agents[self._tasks[line]]
        return self._agents[agent.stronger] if correction >= 2 and agent.stronger else agent

    def reviewer(self, author_model: str | None) -> Member:
        """The first one with another model than the author. It may be unknown."""
        reviewers = [self._agents[name] for name in REVIEWERS]
        for member in reviewers:
            if not author_model or family(member.model) != family(author_model):
                return member
        raise SettingsError(
            f"The author used '{author_model}', and every reviewer uses the same model. "
            f"Change the model of {' or '.join(REVIEWERS)} in the settings."
        )

    def refuse_without_reviewer(self, tasks: tuple[str, ...], author_model: str | None) -> None:
        """Every possible author needs a reviewer, also the one of the second correction."""
        rows = [row for row in self.rows() if row.task in tasks]
        models = {member.model for row in rows for member in (row.agent, row.second)}
        for model in sorted(models | ({author_model} if author_model else set())):
            self.reviewer(model)

    def reviewers(self) -> list[Row]:
        return [
            Row("verify", None, member, member, (name, None) in self._changed)
            for name, member in ((name, self._agents[name]) for name in REVIEWERS)
        ]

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


def load(settings: dict[str, Any] | None = None, path: Path | None = None) -> Roster:
    """The table of these settings, which came from `path`. Without them, the defaults."""
    agents, tasks = _table(config.read(config.DEFAULTS), config.DEFAULTS)
    if settings is None:
        return Roster(agents, tasks, set())
    mine, chosen = _table(settings, path or config.user_file())
    changed = {
        line
        for line, name in chosen.items()
        if (name, mine[name]) != (tasks[line], agents.get(tasks[line]))
    }
    changed |= {(name, None) for name in REVIEWERS if mine[name] != agents[name]}
    return Roster(mine, chosen, changed)


def family(model: str) -> str:
    """`opus` and `claude-opus-5-6` are the same. An unknown name is compared as it is."""
    name = model.strip().lower()
    return next((known for known in FAMILIES if known in name), name)


def _lines() -> list[Line]:
    return [
        (task, level) for task in TASKS for level in (LEVELS if task in WITH_LEVELS else (None,))
    ]


def _name(line: Line) -> str:
    return ".".join(part for part in line if part)


def _table(data: dict[str, Any], path: Path) -> tuple[dict[str, Member], dict[Line, str]]:
    def wrong(message: str) -> SettingsError:
        return SettingsError(f"{path}: {message}")

    agents = {}
    for name, value in data["agents"].items():
        if not isinstance(value, dict) or value.keys() != {"model", "stronger"}:
            raise wrong(f"the agent '{name}' needs 'model' and 'stronger', and nothing else.")
        model, stronger = value["model"], value["stronger"]
        # It becomes an argument of a command, so it cannot look like an option.
        if not isinstance(model, str) or not re.fullmatch(r"[A-Za-z0-9][\w.:/@\[\]-]*", model):
            raise wrong(f"the model of '{name}' is not a valid name.")
        if stronger is not None and not isinstance(stronger, str):
            raise wrong(f"'stronger' of '{name}' must be the name of an agent, or null.")
        agents[name] = Member(name, model, stronger)

    for name in REVIEWERS:
        if name not in agents:
            raise wrong(f"there is no agent '{name}', which verifies documents.")
        if agents[name].stronger:
            raise wrong(f"'{name}' verifies documents, so its 'stronger' must be null.")

    tasks: dict[Line, str] = {}
    for task, value in data["tasks"].items():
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

    missing = [_name(line) for line in _lines() if line not in tasks]
    if missing:
        raise wrong(f"there is no agent for {', '.join(missing)}.")
    for line, name in tasks.items():
        if name not in agents:
            raise wrong(
                f"'{_name(line)}' uses the agent '{name}', which does not exist. "
                f"The agents are: {', '.join(agents)}."
            )
    for first in agents.values():
        seen, agent = {first.name}, first
        while agent.stronger:
            if agent.stronger not in agents:
                raise wrong(
                    f"the agent '{agent.name}' has '{agent.stronger}' as the stronger one, "
                    "which does not exist."
                )
            if agent.stronger in seen:
                raise wrong(f"'{first.name}' ends up stronger than itself.")
            seen.add(agent.stronger)
            agent = agents[agent.stronger]
    return agents, tasks
