"""What the script reads and writes in Linear, through its official MCP server.

New cards and comments end with a mark calculated from the run. The script looks for
the mark first, so repeating an action creates nothing.
There is no way here to delete anything.
"""

import hashlib
from collections.abc import Iterator
from dataclasses import dataclass
from functools import cache
from typing import Any, Protocol

from workflows.engine.mcp import Access, Mcp, McpError

SERVER = "https://mcp.linear.app"
PAGE = 50

CARD_FIELDS = {
    "identifier": True,
    "title": True,
    "description": True,
    "url": True,
    "trashed": True,
    "status": True,
    "team": True,
    "project": True,
}


class LinearError(McpError):
    """Linear did not have what the script needs."""


@dataclass(frozen=True)
class Card:
    id: str
    code: str
    title: str
    description: str
    state: str
    url: str
    team_id: str
    project_id: str | None


class Actions(Protocol):
    def call(self, action: str, arguments: dict[str, Any]) -> dict[str, Any]: ...


def access() -> Access:
    return Access("Linear", SERVER)


@cache
def connect() -> "Linear":
    """One connection for the whole command."""
    return Linear(Mcp("Linear", SERVER, access()))


class Linear:
    def __init__(self, mcp: Actions):
        self._mcp = mcp

    def card(self, code: str) -> Card:
        """Find a card by its code, such as RSE-1, or by its id."""
        return _card(self._read("Issue", code, CARD_FIELDS))

    def describe(self, card: Card, description: str) -> Card:
        return self._update(card, {"description": description})

    def move(self, card: Card, state: str) -> Card:
        """Put the card in a state of its team, such as In Review."""
        states = self._read("Team", card.team_id, {"issueStates": True})["issueStates"]
        found = [item["id"] for item in states if item["name"] == state]
        if not found:
            names = ", ".join(item["name"] for item in states)
            raise LinearError(f"The team of {card.code} has no state '{state}'. It has: {names}.")
        return self._update(card, {"state": {"id": found[0]}})

    def create_subtask(
        self, parent: Card, run_id: str, name: str, title: str, description: str
    ) -> Card:
        """Create a card under another. `name` identifies it inside the run."""
        mark = _mark("subtask", parent.id, run_id, name)
        for where in ("all", "trashed"):
            values = {
                "view": {"type": "All"},
                "archiveMode": where,
                "filter": {"description": {"$contains": mark}},
                "select": CARD_FIELDS,
            }
            found = self._mcp.call("ListIssues", values)["issues"]
            if found:
                return _card(found[0])
        values = {
            "title": title,
            "description": _marked(description, mark),
            "team": {"id": parent.team_id},
            "parent": {"id": parent.id},
        }
        if parent.project_id:
            values["project"] = {"id": parent.project_id}
        return self.card(self._mcp.call("CreateIssue", values)["issue"]["id"])

    def comment(self, card: Card, run_id: str, name: str, body: str) -> None:
        """Comment on a card. `name` identifies the comment inside the run."""
        mark = _mark("comment", card.id, run_id, name)
        if any(mark in text for text in self._comments(card)):
            return
        target = {"type": "Issue", "id": card.id}
        self._mcp.call("PostComment", {"target": target, "body": _marked(body, mark)})

    def _comments(self, card: Card) -> Iterator[str]:
        offset = 0
        while True:
            window = {"select": {"body": True}, "offset": offset, "limit": PAGE}
            found = self._read("Issue", card.id, {"comments": window})["comments"]
            yield from (item["body"] for item in found["items"])
            if not found["page"]["hasMore"]:
                return
            offset += PAGE

    def _update(self, card: Card, changes: dict[str, Any]) -> Card:
        self._mcp.call("UpdateIssue", {"issue": {"id": card.id}, **changes})
        return self.card(card.id)

    def _read(self, kind: str, name: str, fields: dict[str, Any]) -> dict[str, Any]:
        values = {"entities": [{"type": kind, "id": name}], "selectByType": {kind: fields}}
        found = self._mcp.call("RetrieveEntities", values)["entities"]
        if not found:
            raise LinearError(f"Linear did not find {name}.")
        return found[0]


def _mark(*parts: str) -> str:
    """The same parts always give the same mark."""
    return "nagare-" + hashlib.sha256("\n".join(parts).encode()).hexdigest()[:24]


def _marked(text: str, mark: str) -> str:
    return f"{text.rstrip()}\n\nCreated by Nagare: {mark}"


def _card(data: dict[str, Any]) -> Card:
    if data.get("trashed"):
        raise LinearError(f"{data['identifier']} was deleted in Linear.")
    return Card(
        id=data["id"],
        code=data["identifier"],
        title=data["title"],
        description=data.get("description") or "",
        state=data["status"],
        url=data["url"],
        team_id=data["team"]["id"],
        project_id=data["project"]["id"] if data.get("project") else None,
    )
