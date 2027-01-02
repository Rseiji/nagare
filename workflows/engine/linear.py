"""What the script reads and writes in Linear, through its official MCP server.

New cards and comments end with a mark calculated from the run. The script looks for
the mark first, so repeating an action creates nothing.
There is no way here to delete anything.
"""

import hashlib
from collections.abc import Iterator, Mapping
from typing import Any

from workflows.engine.board import Card, Found, Provider, Stage
from workflows.engine.gate import Actions, Gate
from workflows.engine.mcp import Access, Mcp, McpError

SERVER = "https://mcp.linear.app"
PAGE = 50

NEEDS = tuple(
    ("linear", action)
    for action in ("RetrieveEntities", "ListIssues", "CreateIssue", "UpdateIssue", "PostComment")
)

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


def access() -> Access:
    return Access("Linear", SERVER)


def connect(states: Mapping[Stage, str]) -> "Linear":
    return Linear(Gate("linear", Mcp("Linear", SERVER, access())), states)


class Linear:
    def __init__(self, mcp: Actions, states: Mapping[Stage, str]):
        self._mcp = mcp
        self._states = states

    def card(self, code: str) -> Card:
        """Find a card by its code, such as RSE-1, or by its id."""
        return _card(self._read("Issue", code, CARD_FIELDS))

    def describe(self, card: Card, description: str) -> Card:
        return self._update(card, {"description": description})

    def edit(self, card: Card, title: str | None, description: str | None) -> Card:
        """Change what was given. The rest of the card stays."""
        changes = {"title": title, "description": description}
        return self._update(card, {name: new for name, new in changes.items() if new})

    def move(self, card: Card, state: Stage | str) -> Card:
        """Put the card in a state of its team, such as In Review."""
        state = self._states[state] if isinstance(state, Stage) else state
        states = self._read("Team", card.details["team"], {"issueStates": True})["issueStates"]
        found = [item["id"] for item in states if item["name"] == state]
        if not found:
            names = ", ".join(item["name"] for item in states)
            raise LinearError(f"The team of {card.code} has no state '{state}'. It has: {names}.")
        return self._update(card, {"state": {"id": found[0]}})

    def search(self, text: str) -> list[Found]:
        """The cards that look most like the text."""
        found = self._mcp.call("SearchEntities", {"queries": [text], "entityType": "Issue"})
        return [
            Found(item["identifier"], item["title"], item["status"]) for item in found["results"]
        ]

    def create(self, project: str, title: str, description: str) -> Card:
        """Create a card in a project. The same card is not created twice."""
        values = {"queries": [project], "entityType": "Project"}
        results = self._mcp.call("SearchEntities", values)["results"]
        found = [item for item in results if item["name"] == project and not item.get("trashed")]
        if len(found) != 1:
            names = ", ".join(item["name"] for item in results) or "nothing"
            raise LinearError(f"There is not exactly one project '{project}'. Found: {names}.")
        if not found[0].get("leadTeam"):
            raise LinearError(f"The project '{project}' has no main team.")
        fields = {
            "title": title,
            "team": {"id": found[0]["leadTeam"]["id"]},
            "project": {"id": found[0]["id"]},
        }
        return self._create(_mark("card", found[0]["id"], title, description), description, fields)

    def create_subtask(
        self, parent: Card, run_id: str, name: str, title: str, description: str
    ) -> Card:
        """Create a card under another. `name` identifies it inside the run."""
        fields = {
            "title": title,
            "team": {"id": parent.details["team"]},
            "parent": {"id": parent.id},
        }
        if parent.details["project"]:
            fields["project"] = {"id": parent.details["project"]}
        return self._create(_mark("subtask", parent.id, run_id, name), description, fields)

    def _create(self, mark: str, description: str, fields: dict[str, Any]) -> Card:
        """Create a card with this mark, or return the one that already has it."""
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
        values = {**fields, "description": _marked(description, mark)}
        return self.card(self._mcp.call("CreateIssue", values)["issue"]["id"])

    def comment(self, card: Card, run_id: str, name: str, body: str) -> None:
        """Comment on a card. `name` identifies the comment inside the run."""
        mark = _mark("comment", card.id, run_id, name)
        if any(mark in text for text in self.comments(card)):
            return
        target = {"type": "Issue", "id": card.id}
        self._mcp.call("PostComment", {"target": target, "body": _marked(body, mark)})

    def comments(self, card: Card) -> Iterator[str]:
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
        details={
            "team": data["team"]["id"],
            "project": data["project"]["id"] if data.get("project") else None,
        },
    )


PROVIDER = Provider("linear", "Linear", NEEDS, connect, access)
