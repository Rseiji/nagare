"""Linear with a small server on this machine. It checks the script, not the real API."""

import json
import threading
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from workflows.engine.linear import Linear, LinearError, key_file, read_key


def card(**values):
    return {
        "id": "parent-id",
        "identifier": "RSE-1",
        "title": "Feature",
        "description": None,
        "url": "url",
        "trashed": None,
        "state": {"name": "Todo"},
        "team": {"id": "team-id"},
        "project": None,
        **values,
    }


STATES = [{"id": "s1", "name": "Todo"}, {"id": "s2", "name": "In Review"}]


class Server:
    def __init__(self):
        self.cards = {"parent-id": card()}
        self.comments = {}
        self.keys = []
        self.created = 0
        self.broken = None

    def answer(self, query, variables):
        if "issueCreate" in query:
            values = variables["input"]
            self.created += 1
            new = card(
                id=values["id"],
                identifier=f"RSE-{self.created + 1}",
                title=values["title"],
                description=values["description"],
            )
            self.cards[new["id"]] = new
            return {"issueCreate": {"success": True, "issue": new}}
        if "issueUpdate" in query:
            found = self.cards[variables["id"]]
            changes = variables["input"]
            if "stateId" in changes:
                name = next(item["name"] for item in STATES if item["id"] == changes["stateId"])
                found["state"] = {"name": name}
            if "description" in changes:
                found["description"] = changes["description"]
            return {"issueUpdate": {"success": True, "issue": found}}
        if "commentCreate" in query:
            self.created += 1
            self.comments[variables["input"]["id"]] = variables["input"]
            return {"commentCreate": {"success": True}}
        if "comments(" in query:
            found = self.comments.get(variables["filter"]["id"]["eq"])
            return {"comments": {"nodes": [found] if found else []}}
        if "issues(" in query:
            found = self.cards.get(variables["filter"]["id"]["eq"])
            return {"issues": {"nodes": [found] if found else []}}
        if "team(" in query:
            return {"team": {"states": {"nodes": STATES}}}
        found = [item for item in self.cards.values() if item["identifier"] == variables["id"]]
        return {"issue": found[0]}


@pytest.fixture
def server():
    state = Server()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            state.keys.append(self.headers["Authorization"])
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            code, headers, answer = state.broken or (200, {}, None)
            self.send_response(code)
            for name, value in headers.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(
                json.dumps(
                    answer or {"data": state.answer(body["query"], body["variables"])}
                ).encode()
            )

        def log_message(self, *_):
            pass

    http = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    state.url = f"http://127.0.0.1:{http.server_port}/"
    yield state
    http.shutdown()
    http.server_close()


@pytest.fixture
def linear(server):
    return Linear("the-key", server.url)


def test_a_card_can_be_read_described_and_moved(server, linear):
    found = linear.card("RSE-1")
    assert (found.state, found.description, found.project_id) == ("Todo", "", None)
    assert linear.describe(found, "the spec").description == "the spec"
    assert linear.move(found, "In Review").state == "In Review"
    assert set(server.keys) == {"the-key"}


def test_an_unknown_state_is_reported(linear):
    with pytest.raises(LinearError, match="It has: Todo, In Review"):
        linear.move(linear.card("RSE-1"), "Doing")


def subtask(linear, run_id="rse-1-1", name="part-1"):
    return linear.create_subtask(linear.card("RSE-1"), run_id, name, "Part", "Text")


def test_a_subtask_is_created_once(server, linear):
    first = subtask(linear)
    assert subtask(linear) == first
    assert server.created == 1
    assert uuid.UUID(first.id).version == 4
    assert subtask(linear, name="part-2").id != first.id
    assert subtask(linear, run_id="rse-1-2").id != first.id


def test_a_subtask_the_user_deleted_does_not_come_back(server, linear):
    server.cards[subtask(linear).id]["trashed"] = True
    with pytest.raises(LinearError, match="was deleted"):
        subtask(linear)
    assert server.created == 1


def test_a_comment_is_written_once(server, linear):
    found = linear.card("RSE-1")
    for _ in range(2):
        linear.comment(found, "rse-1-1", "ignored-1", "Ignored by the user.")
    linear.comment(found, "rse-1-1", "ignored-2", "Ignored by the user.")
    assert len(server.comments) == 2


@pytest.mark.parametrize(
    ("broken", "message"),
    [
        ((200, {}, {"errors": [{"message": "no access"}]}), "no access"),
        ((401, {}, {"errors": [{"message": "bad key"}]}), "401"),
        ((302, {"Location": "http://127.0.0.1:1/"}, {"x": 1}), "302"),
    ],
)
def test_a_refusal_is_reported_without_the_key(server, linear, broken, message):
    server.broken = broken
    with pytest.raises(LinearError, match=message) as caught:
        linear.card("RSE-1")
    assert "the-key" not in str(caught.value)


def test_no_connection_is_reported():
    with pytest.raises(LinearError, match="could not be reached"):
        Linear("the-key", "http://127.0.0.1:1/").card("RSE-1")


def test_the_key_must_exist_and_be_private(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    with pytest.raises(LinearError, match="no Linear key"):
        read_key()
    key_file().parent.mkdir()
    key_file().write_text("abc\n")
    key_file().chmod(0o644)
    with pytest.raises(LinearError, match="chmod 600"):
        read_key()
    key_file().chmod(0o600)
    assert read_key() == "abc"
    key_file().write_text("")
    with pytest.raises(LinearError, match="empty"):
        read_key()
