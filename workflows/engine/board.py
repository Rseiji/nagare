"""What a workflow can do with the cards, whatever the service that keeps them.

Nothing here knows Linear or Jira. Each service has a module that follows `Board` and gives a
`Provider`. `board_factory.py` picks the one that is in the settings.
"""

from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Protocol

from workflows.engine.mcp import Access


class Stage(Enum):
    """Where the work is. The settings have the name that the board gives to each one."""

    WORKING = "working"
    WAITING = "waiting"
    FINISHED = "finished"


@dataclass(frozen=True)
class Card:
    id: str
    code: str
    title: str
    description: str
    state: str
    """The name that the board gives to it."""
    url: str
    details: dict[str, Any] = field(default_factory=dict)
    """What only the module of the board uses."""


@dataclass(frozen=True)
class Found:
    """A card in the results of a search."""

    code: str
    title: str
    state: str


class Board(Protocol):
    def card(self, code: str) -> Card: ...

    def search(self, text: str) -> list[Found]: ...

    def describe(self, card: Card, description: str) -> Card: ...

    def edit(self, card: Card, title: str | None, description: str | None) -> Card:
        """Change what was given. The rest of the card stays."""
        ...

    def move(self, card: Card, state: Stage | str) -> Card:
        """A workflow gives a stage. The user can also give the name of a state of the board."""
        ...

    def create(self, project: str, title: str, description: str) -> Card:
        """Create a card in a project. The same card is not created twice."""
        ...

    def create_subtask(
        self, parent: Card, run_id: str, name: str, title: str, description: str
    ) -> Card:
        """Create a card under another. Repeating it with the same `name` creates nothing."""
        ...

    def comment(self, card: Card, run_id: str, name: str, body: str) -> None:
        """Comment on a card. Repeating it with the same `name` creates nothing."""
        ...

    def comments(self, card: Card) -> Iterator[str]: ...


@dataclass(frozen=True)
class Provider:
    """One service that can be the board."""

    name: str
    """The same as in its manifest, in `hooks/integrations/`."""
    title: str
    needs: tuple[tuple[str, str], ...]
    """Every action that a workflow uses. It does not start if one is blocked."""
    connect: Callable[[Mapping[Stage, str]], Board]
    access: Callable[[], Access]
