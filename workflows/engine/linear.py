"""What the script reads and writes in Linear, with the user's own key.

New cards and comments get an id calculated from the run, and Linear accepts it.
So the script can look for the id first, and repeating an action creates nothing.
There is no way here to delete anything.
"""

import hashlib
import json
import os
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ENDPOINT = "https://api.linear.app/graphql"

CARD_FIELDS = """
id identifier title description url trashed
state { name }
team { id }
project { id }
"""


class LinearError(Exception):
    """Linear refused the action or could not be reached."""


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


def key_file() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(base) / "nagare" / "linear.key"


def read_key() -> str:
    path = key_file()
    try:
        if path.stat().st_mode & 0o077:
            raise LinearError(f"Other users can read {path}. Run: chmod 600 {path}")
        key = path.read_text(encoding="utf-8").strip()
    except FileNotFoundError as error:
        raise LinearError(f"There is no Linear key in {path}.") from error
    if not key or not key.isascii() or not key.isprintable():
        raise LinearError(f"The Linear key in {path} is empty or has invalid characters.")
    return key


class Linear:
    def __init__(self, key: str, endpoint: str = ENDPOINT):
        self._key = key
        self._endpoint = endpoint

    def card(self, code: str) -> Card:
        query = f"query($id: String!) {{ issue(id: $id) {{ {CARD_FIELDS} }} }}"
        return _card(self._call(query, {"id": code})["issue"])

    def describe(self, card: Card, description: str) -> Card:
        return self._update(card, {"description": description})

    def move(self, card: Card, state: str) -> Card:
        """Put the card in a state of its team, such as In Review."""
        query = "query($id: String!) { team(id: $id) { states { nodes { id name } } } }"
        states = self._call(query, {"id": card.team_id})["team"]["states"]["nodes"]
        found = [item["id"] for item in states if item["name"] == state]
        if not found:
            names = ", ".join(item["name"] for item in states)
            raise LinearError(f"The team of {card.code} has no state '{state}'. It has: {names}.")
        return self._update(card, {"stateId": found[0]})

    def create_subtask(
        self, parent: Card, run_id: str, name: str, title: str, description: str
    ) -> Card:
        """Create a card under another. `name` identifies it inside the run."""
        new_id = _stable_id("subtask", parent.id, run_id, name)
        query = (
            "query($filter: IssueFilter) { issues(filter: $filter, includeArchived: true) "
            f"{{ nodes {{ {CARD_FIELDS} }} }} }}"
        )
        found = self._call(query, {"filter": {"id": {"eq": new_id}}})["issues"]["nodes"]
        if found:
            return _card(found[0])
        query = (
            "mutation($input: IssueCreateInput!) { issueCreate(input: $input) "
            f"{{ success issue {{ {CARD_FIELDS} }} }} }}"
        )
        values = {
            "id": new_id,
            "teamId": parent.team_id,
            "projectId": parent.project_id,
            "parentId": parent.id,
            "title": title,
            "description": description,
        }
        return _card(_done(self._call(query, {"input": values})["issueCreate"])["issue"])

    def comment(self, card: Card, run_id: str, name: str, body: str) -> None:
        """Comment on a card. `name` identifies the comment inside the run."""
        new_id = _stable_id("comment", card.id, run_id, name)
        query = "query($filter: CommentFilter) { comments(filter: $filter) { nodes { id } } }"
        if self._call(query, {"filter": {"id": {"eq": new_id}}})["comments"]["nodes"]:
            return
        query = "mutation($input: CommentCreateInput!) { commentCreate(input: $input) { success } }"
        values = {"id": new_id, "issueId": card.id, "body": body}
        _done(self._call(query, {"input": values})["commentCreate"])

    def _update(self, card: Card, changes: dict[str, str]) -> Card:
        query = (
            "mutation($id: String!, $input: IssueUpdateInput!) "
            "{ issueUpdate(id: $id, input: $input) "
            f"{{ success issue {{ {CARD_FIELDS} }} }} }}"
        )
        result = self._call(query, {"id": card.id, "input": changes})["issueUpdate"]
        return _card(_done(result)["issue"])

    def _call(self, query: str, variables: dict[str, Any]) -> dict[str, Any]:
        request = urllib.request.Request(
            self._endpoint,
            json.dumps({"query": query, "variables": variables}).encode(),
            {"Authorization": self._key, "Content-Type": "application/json"},
        )
        try:
            with _OPENER.open(request, timeout=30) as response:
                answer = json.load(response)
        except urllib.error.HTTPError as error:
            with error:
                detail = error.read(500).decode("utf-8", "replace")
            raise LinearError(f"Linear answered {error.code}: {detail}") from None
        except (OSError, ValueError) as error:
            raise LinearError(f"Linear could not be reached: {error}") from error
        if answer.get("errors"):
            messages = "; ".join(str(item.get("message")) for item in answer["errors"])
            raise LinearError(f"Linear refused the action: {messages[:500]}")
        return answer["data"]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect would send the key to another address."""

    def redirect_request(self, *_: Any) -> None:
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def _stable_id(*parts: str) -> str:
    """The same parts always give the same id, in the UUID v4 format Linear asks for."""
    digest = hashlib.sha256("\n".join(parts).encode()).digest()
    return str(uuid.UUID(bytes=digest[:16], version=4))


def _card(data: dict[str, Any]) -> Card:
    if data.get("trashed"):
        raise LinearError(f"{data['identifier']} was deleted in Linear.")
    return Card(
        id=data["id"],
        code=data["identifier"],
        title=data["title"],
        description=data["description"] or "",
        state=data["state"]["name"],
        url=data["url"],
        team_id=data["team"]["id"],
        project_id=data["project"]["id"] if data["project"] else None,
    )


def _done(payload: dict[str, Any]) -> dict[str, Any]:
    if not payload["success"]:
        raise LinearError("Linear did not complete the action.")
    return payload
