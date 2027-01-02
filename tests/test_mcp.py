"""The login and the connection, with a small server on this machine."""

import base64
import hashlib
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from workflows.engine.mcp import Access, Mcp, McpError


class Server:
    def __init__(self):
        self.challenge = None
        self.tokens = []
        self.refresh = None
        self.renewals = 0
        self.calls = []
        self.events = False
        self.broken = None
        self.result = {"content": [{"type": "text", "text": '{"ok": true}'}]}

    def token(self, values):
        assert values["resource"] == f"{self.url}/mcp"
        if values["grant_type"] == "authorization_code":
            digest = hashlib.sha256(values["code_verifier"].encode()).digest()
            assert base64.urlsafe_b64encode(digest).rstrip(b"=").decode() == self.challenge
            assert values["code"] == "the-code"
        elif values["refresh_token"] != self.refresh:
            return 400, {"error": "invalid_grant"}
        else:
            self.renewals += 1
        number = len(self.tokens) + 1
        self.tokens.append(f"token-{number}")
        self.refresh = f"refresh-{number}"
        answer = {"access_token": self.tokens[-1], "refresh_token": self.refresh}
        return 200, {**answer, "expires_in": 3600}

    def message(self, body, headers):
        if headers["Authorization"] != f"Bearer {self.tokens[-1]}":
            return 401, {"error": "invalid_token"}
        if body["method"] == "initialize":
            return 200, {"jsonrpc": "2.0", "id": body["id"], "result": {}}
        assert headers["Mcp-Session-Id"] == "the-session"
        if "id" not in body:
            return 202, None
        self.calls.append(body["params"])
        return 200, {"jsonrpc": "2.0", "id": body["id"], "result": self.result}


@pytest.fixture
def server():
    state = Server()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"])).decode()
            kind = "application/json"
            extra = {}
            if self.path == "/register":
                assert json.loads(body)["token_endpoint_auth_method"] == "none"
                code, answer = 201, {"client_id": "the-client"}
            elif self.path == "/token":
                code, answer = state.token(dict(urllib.parse.parse_qsl(body)))
            elif state.broken:
                code, extra, answer = state.broken
            else:
                code, answer = state.message(json.loads(body), self.headers)
                extra = {"Mcp-Session-Id": "the-session"}
            text = "" if answer is None else json.dumps(answer)
            if state.events and self.path == "/mcp" and text:
                kind = "text/event-stream"
                other = json.dumps({"jsonrpc": "2.0", "method": "notifications/message"})
                text = f": hello\r\n\r\ndata: {other}\r\n\r\nevent: message\r\ndata: {text}\r\n\r\n"
            self.send_response(code)
            self.send_header("Content-Type", kind)
            for name, value in extra.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(text.encode())

        def log_message(self, *_):
            pass

    http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    state.url = f"http://127.0.0.1:{http.server_port}"
    yield state
    http.shutdown()
    http.server_close()


class Browser:
    """Approves the access as the user would."""

    def __init__(self, server, **changes):
        self.server = server
        self.changes = changes
        self.pages = []

    def __call__(self, address):
        query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(address).query))
        self.server.challenge = query["code_challenge"]
        assert query["code_challenge_method"] == "S256"
        good = {"code": "the-code", "state": query["state"], "iss": self.server.url}
        wrong = {**good, "code": "stolen", "state": "another"}
        answers = [wrong, {**good, **self.changes}]
        threading.Thread(target=self.visit, args=(query["redirect_uri"], answers)).start()

    def visit(self, page, answers):
        for answer in answers:
            try:
                with urllib.request.urlopen(f"{page}?{urllib.parse.urlencode(answer)}") as reply:
                    self.pages.append(reply.read().decode())
            except urllib.error.HTTPError as error:
                self.pages.append(error.code)


@pytest.fixture
def file(tmp_path):
    return tmp_path / "config" / "linear.json"


@pytest.fixture
def access(server, file):
    access = Access("Linear", server.url, file)
    access.log_in(Browser(server), seconds=10)
    return access


@pytest.fixture
def mcp(server, access):
    return Mcp("Linear", server.url, access)


def change(file, **values):
    file.write_text(json.dumps({**json.loads(file.read_text()), **values}))


def test_the_login_saves_a_private_file(access, file):
    assert access.token() == "token-1"
    assert file.stat().st_mode & 0o777 == 0o600
    assert [item.name for item in file.parent.iterdir()] == ["linear.json"]


def test_an_answer_of_another_login_is_ignored(server, file):
    browser = Browser(server)
    Access("Linear", server.url, file).log_in(browser, seconds=10)
    assert browser.pages[0] == 404
    assert server.tokens == ["token-1"]


@pytest.mark.parametrize(
    ("changes", "message"),
    [({"code": "", "error": "access_denied"}, "access_denied"), ({"iss": "https://x"}, "in time")],
)
def test_a_login_without_approval_saves_nothing(server, file, changes, message):
    with pytest.raises(McpError, match=message):
        Access("Linear", server.url, file).log_in(Browser(server, **changes), seconds=1)
    assert not file.exists()


def test_an_action_can_be_called(server, mcp):
    assert mcp.call("UpdateIssue", {"a": 1}) == {"ok": True}
    assert server.calls == [{"name": "UpdateIssue", "arguments": {"a": 1}}]


def test_an_answer_may_come_as_events(server, mcp):
    server.events = True
    assert mcp.call("UpdateIssue", {}) == {"ok": True}


def test_an_old_access_is_renewed_before_the_call(server, mcp, file):
    change(file, ends_at=time.time())
    assert mcp.call("UpdateIssue", {}) == {"ok": True}
    assert (server.renewals, len(server.calls)) == (1, 1)
    assert json.loads(file.read_text())["refresh_token"] == "refresh-2"


def test_a_refused_access_is_renewed_once(server, mcp, file):
    change(file, access_token="lost")
    assert mcp.call("UpdateIssue", {}) == {"ok": True}
    assert (server.renewals, len(server.calls)) == (1, 1)


def test_two_commands_renew_the_access_only_once(server, access, file):
    change(file, ends_at=time.time())
    found = []
    threads = [threading.Thread(target=lambda: found.append(access.token())) for _ in range(5)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert (found, server.renewals) == (["token-2"] * 5, 1)


def test_an_access_that_ended_asks_for_a_login(mcp, file):
    change(file, ends_at=0, refresh_token="old")
    with pytest.raises(McpError, match="nagare login"):
        mcp.call("UpdateIssue", {})


def test_the_file_must_exist_and_be_private(access, file, tmp_path):
    with pytest.raises(McpError, match="nagare login"):
        Access("Linear", "http://127.0.0.1:1", tmp_path / "other.json").token()
    file.chmod(0o644)
    with pytest.raises(McpError, match="chmod 600"):
        access.token()
    file.chmod(0o600)
    file.write_text("{")
    with pytest.raises(McpError, match="damaged"):
        access.token()


@pytest.mark.parametrize(
    ("broken", "message"),
    [
        ((500, {}, {"error": "down"}), "500"),
        ((401, {}, {"error": "no"}), "401"),
        ((302, {"Location": "http://127.0.0.1:1/"}, {}), "302"),
        ((200, {}, {"jsonrpc": "2.0", "id": 1, "error": {"message": "bad"}}), "bad"),
        ((200, {}, None), "did not answer"),
    ],
)
def test_a_refusal_is_reported_without_the_token(server, mcp, broken, message):
    server.broken = broken
    with pytest.raises(McpError, match=message) as caught:
        mcp.call("UpdateIssue", {})
    assert "token-" not in str(caught.value)


def test_a_failed_action_is_reported(server, mcp):
    server.result = {"isError": True, "content": [{"type": "text", "text": "no such card"}]}
    with pytest.raises(McpError, match="refused UpdateIssue: no such card"):
        mcp.call("UpdateIssue", {})
    server.result = {"content": [{"type": "text", "text": "hello"}]}
    with pytest.raises(McpError, match="unknown format"):
        mcp.call("UpdateIssue", {})


def test_no_connection_is_reported(access):
    with pytest.raises(McpError, match="could not be reached"):
        Mcp("Linear", "http://127.0.0.1:1", access).call("UpdateIssue", {})
