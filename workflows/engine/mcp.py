"""A connection to an MCP server over HTTP, with a login in the browser.

The user approves the access in the browser, and no key is typed or copied.
The access is kept in a file only the user can read, and is renewed when it ends.
"""

import base64
import fcntl
import hashlib
import html
import json
import os
import secrets
import shutil
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

PROTOCOL = "2025-06-18"
LOGIN_SECONDS = 300
LOGIN = f"python3 {Path(__file__).resolve().parents[2] / 'scripts' / 'nagare.py'} login"
LOGIN_AGAIN = f"Log in again with `{LOGIN}`."


class McpError(Exception):
    """The server refused the action or could not be reached."""


class Access:
    """The permission the user gave, in a private file."""

    def __init__(self, name: str, server: str, file: Path | None = None):
        self._name = name
        self._server = server
        self._file = file or _folder() / f"{name.lower()}.json"

    def log_in(self, show: Callable[[str], None], seconds: float = LOGIN_SECONDS) -> None:
        """Wait for the user to approve in the browser. `show` receives the address to open."""
        verifier = secrets.token_urlsafe(64)
        digest = hashlib.sha256(verifier.encode()).digest()
        state = secrets.token_urlsafe(32)
        with _Callback(self._name, self._server, state) as callback:
            client = _post(
                f"{self._server}/register",
                json.dumps(
                    {
                        "client_name": "Nagare",
                        "redirect_uris": [callback.address],
                        "grant_types": ["authorization_code", "refresh_token"],
                        "response_types": ["code"],
                        "token_endpoint_auth_method": "none",
                    }
                ).encode(),
                "application/json",
            )
            query = {
                "response_type": "code",
                "client_id": client["client_id"],
                "redirect_uri": callback.address,
                "scope": "read write",
                "state": state,
                "code_challenge": base64.urlsafe_b64encode(digest).rstrip(b"=").decode(),
                "code_challenge_method": "S256",
                "resource": f"{self._server}/mcp",
            }
            show(f"{self._server}/authorize?{urllib.parse.urlencode(query)}")
            code = callback.wait(seconds)
        answer = self._ask_for_token(
            grant_type="authorization_code",
            code=code,
            redirect_uri=callback.address,
            client_id=client["client_id"],
            code_verifier=verifier,
        )
        self._file.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self._save(client["client_id"], answer, None)

    def token(self, refused: str | None = None) -> str:
        """The token to use now. `refused` is one the server no longer accepts."""
        saved = self._read()
        if not _is_old(saved, refused):
            return saved["access_token"]
        # Two commands may renew at once, and the server accepts each renewal only one time.
        with open(self._file.with_suffix(".lock"), "a", encoding="utf-8") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            saved = self._read()
            if _is_old(saved, refused):
                saved = self._renew(saved)
        return saved["access_token"]

    def _renew(self, saved: dict[str, Any]) -> dict[str, Any]:
        if not saved.get("refresh_token"):
            raise McpError(f"The access to {self._name} ended. {LOGIN_AGAIN}")
        try:
            answer = self._ask_for_token(
                grant_type="refresh_token",
                refresh_token=saved["refresh_token"],
                client_id=saved["client_id"],
            )
        except _Refused as error:
            if error.code not in (400, 401):
                raise
            raise McpError(f"The access to {self._name} ended. {LOGIN_AGAIN}") from None
        return self._save(saved["client_id"], answer, saved["refresh_token"])

    def _ask_for_token(self, **values: str) -> dict[str, Any]:
        values["resource"] = f"{self._server}/mcp"
        body = urllib.parse.urlencode(values).encode()
        return _post(f"{self._server}/token", body, "application/x-www-form-urlencoded")

    def _read(self) -> dict[str, Any]:
        try:
            if self._file.stat().st_mode & 0o077:
                raise McpError(f"Other users can read {self._file}. Run: chmod 600 {self._file}")
            saved = json.loads(self._file.read_text(encoding="utf-8"))
            return {"client_id": saved["client_id"], "access_token": saved["access_token"], **saved}
        except FileNotFoundError:
            text = f"Nagare has no access to {self._name} yet. Log in with `{LOGIN}`."
            raise McpError(text) from None
        except (ValueError, KeyError, TypeError):
            raise McpError(f"{self._file} is damaged. {LOGIN_AGAIN}") from None

    def _save(self, client: str, answer: dict[str, Any], refresh: str | None) -> dict[str, Any]:
        """Replace the file in one move, so a crash never leaves half a file."""
        if not isinstance(answer.get("access_token"), str):
            raise McpError(f"{self._name} did not give an access token.")
        saved = {
            "client_id": client,
            "access_token": answer["access_token"],
            "refresh_token": answer.get("refresh_token") or refresh,
            "ends_at": time.time() + float(answer.get("expires_in") or 3600),
        }
        temporary = self._file.with_suffix(".tmp")
        temporary.unlink(missing_ok=True)
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with open(descriptor, "w", encoding="utf-8") as file:
            json.dump(saved, file)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, self._file)
        return saved


class Mcp:
    """Calls the actions of a server."""

    def __init__(self, name: str, server: str, access: Access):
        self._name = name
        self._address = f"{server}/mcp"
        self._access = access
        self._session: str | None = None
        self._started = False
        self._number = 0

    def call(self, action: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Run an action and return its answer. Nothing is repeated after an unclear failure."""
        if not self._started:
            self._start()
        result = self._request("tools/call", {"name": action, "arguments": arguments})
        texts = [item["text"] for item in result.get("content", []) if item.get("type") == "text"]
        if result.get("isError"):
            raise McpError(f"{self._name} refused {action}: {' '.join(texts)[:500]}")
        if isinstance(result.get("structuredContent"), dict):
            return result["structuredContent"]
        try:
            answer = json.loads("".join(texts))
        except ValueError:
            answer = None
        if not isinstance(answer, dict):
            raise McpError(f"{self._name} answered {action} in an unknown format.")
        return answer

    def actions(self) -> list[str]:
        if not self._started:
            self._start()
        names: list[str] = []
        page: dict[str, Any] = {}
        while True:
            result = self._request("tools/list", page)
            names += [tool["name"] for tool in result["tools"]]
            if not result.get("nextCursor"):
                return names
            page = {"cursor": result["nextCursor"]}

    def _start(self) -> None:
        client = {"name": "nagare", "version": "0"}
        self._request(
            "initialize",
            {"protocolVersion": PROTOCOL, "capabilities": {}, "clientInfo": client},
        )
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        self._started = True

    def _request(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        self._number += 1
        message = {"jsonrpc": "2.0", "id": self._number, "method": method, "params": params}
        for answer in self._send(message):
            if answer.get("id") != self._number:
                continue
            if "error" in answer:
                text = str(answer["error"].get("message"))[:500]
                raise McpError(f"{self._name} refused the request: {text}")
            return answer["result"]
        raise McpError(f"{self._name} did not answer the request.")

    def _send(self, message: dict[str, Any]) -> list[dict[str, Any]]:
        token = self._access.token()
        try:
            return self._post(message, token)
        except _Refused as error:
            # A refused token means that nothing was done, so sending again is safe.
            if error.code != 401:
                raise
            return self._post(message, self._access.token(refused=token))

    def _post(self, message: dict[str, Any], token: str) -> list[dict[str, Any]]:
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "MCP-Protocol-Version": PROTOCOL,
        }
        if self._session:
            headers["Mcp-Session-Id"] = self._session
        answer, text = _open(self._address, json.dumps(message).encode(), headers)
        self._session = answer.get("Mcp-Session-Id") or self._session
        if not text.strip():
            return []
        try:
            if answer.get_content_type() == "text/event-stream":
                return [json.loads(event) for event in _events(text)]
            return [json.loads(text)]
        except ValueError:
            raise McpError(f"{self._name} answered in an unknown format.") from None


class _Refused(McpError):
    def __init__(self, code: int, text: str):
        super().__init__(text)
        self.code = code


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect would send the token to another address."""

    def redirect_request(self, *_: Any) -> None:
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def _open(address: str, body: bytes, headers: dict[str, str]) -> tuple[Any, str]:
    host = urllib.parse.urlsplit(address).hostname
    request = urllib.request.Request(address, body, {"User-Agent": "nagare", **headers})
    try:
        with _OPENER.open(request, timeout=60) as response:
            return response.headers, response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        with error:
            detail = error.read(500).decode("utf-8", "replace")
        raise _Refused(error.code, f"{host} answered {error.code}: {detail}") from None
    except (OSError, ValueError) as error:
        raise McpError(f"{host} could not be reached: {error}") from error


def _post(address: str, body: bytes, content_type: str) -> dict[str, Any]:
    headers = {"Content-Type": content_type, "Accept": "application/json"}
    _, text = _open(address, body, headers)
    try:
        answer = json.loads(text)
    except ValueError:
        answer = None
    if not isinstance(answer, dict):
        raise McpError(f"{urllib.parse.urlsplit(address).hostname} gave an unknown answer.")
    return answer


def _events(text: str) -> list[str]:
    """The data of each event, which may be split in several lines."""
    found = []
    for block in text.replace("\r\n", "\n").split("\n\n"):
        lines = [line[5:].removeprefix(" ") for line in block.split("\n") if line[:5] == "data:"]
        if any(lines):
            found.append("\n".join(lines))
    return found


class _Callback:
    """A page on this machine that receives the answer of the browser."""

    def __init__(self, name: str, server: str, state: str):
        self._answer: dict[str, str] | None = None
        callback = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                address = urllib.parse.urlsplit(self.path)
                values = dict(urllib.parse.parse_qsl(address.query))
                # Any other page could call this address, so only our own login counts.
                given = values.get("state", "").encode()
                ours = secrets.compare_digest(given, state.encode())
                if address.path != "/callback" or not ours or values.get("iss", server) != server:
                    self.send_error(404)
                    return
                callback._answer = values
                result = "is connected" if values.get("code") else "was not connected"
                text = f"{html.escape(name)} {result}. You can close this page."
                body = f"<!doctype html><meta charset=utf-8><title>Nagare</title><p>{text}"
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(body.encode())

            def log_message(self, *_: Any) -> None:
                """The address has the code of the login, so it is never written."""

        self._http = HTTPServer(("127.0.0.1", 0), Handler)
        self.address = f"http://127.0.0.1:{self._http.server_port}/callback"

    def __enter__(self) -> "_Callback":
        return self

    def __exit__(self, *_: Any) -> None:
        self._http.server_close()

    def wait(self, seconds: float) -> str:
        end = time.monotonic() + seconds
        while self._answer is None:
            self._http.timeout = end - time.monotonic()
            if self._http.timeout <= 0:
                raise McpError("Nobody approved the access in time. Run the login again.")
            self._http.handle_request()
        if not self._answer.get("code"):
            raise McpError(f"The access was not given: {self._answer.get('error', 'no reason')}.")
        return self._answer["code"]


def open_browser(address: str) -> bool:
    """Open the user's browser, also from WSL. Return whether a program was found."""
    windows = "/mnt/c/Windows/System32/rundll32.exe"
    if Path(windows).exists():
        command = [windows, "url.dll,FileProtocolHandler", address]
    elif shutil.which("xdg-open"):
        command = ["xdg-open", address]
    else:
        return False
    try:
        quiet = subprocess.DEVNULL
        subprocess.Popen(command, stdin=quiet, stdout=quiet, stderr=quiet)
    except OSError:
        return False
    return True


def _folder() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "nagare"


def _is_old(saved: dict[str, Any], refused: str | None) -> bool:
    return saved["access_token"] == refused or saved.get("ends_at", 0) < time.time() + 60
