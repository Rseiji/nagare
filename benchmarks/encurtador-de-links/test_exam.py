import http.client
import json
import re
import socket
import subprocess
import time
from contextlib import contextmanager

import pytest
from program import command

URL = "https://example.com/a?b=1&c=2"


class Api:
    def __init__(self, port):
        self.port = port

    def __call__(self, method, path, body=None):
        """Return the code, the JSON and the address of the redirect."""
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {"Content-Type": "application/json"} if body is not None else {}
        connection.request(method, path, body, headers)
        answer = connection.getresponse()
        text, address = answer.read(), answer.getheader("Location")
        connection.close()
        return answer.status, None if address else json.loads(text), address

    def shorten(self, url):
        return self("POST", "/links", json.dumps({"url": url}))


@contextmanager
def serve(folder):
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    process = subprocess.Popen(
        command("api.py", "--porta", str(port)),
        cwd=folder,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=1).close()
                break
            except OSError:
                assert process.poll() is None, "the program ended"
                time.sleep(0.1)
        yield Api(port)
    finally:
        process.terminate()
        process.wait(timeout=10)


@pytest.fixture
def api(tmp_path):
    with serve(tmp_path) as running:
        yield running


def test_health(api):
    assert api("GET", "/saude") == (200, {"status": "ok"}, None)


def test_a_new_link(api):
    status, data, _ = api.shorten(URL)
    assert (status, data["url"]) == (201, URL)
    assert re.fullmatch(r"[A-Za-z0-9]{6}", data["codigo"])


def test_the_same_link_keeps_its_code(api):
    first = api.shorten(URL)[1]["codigo"]
    other = api.shorten("http://example.com/other")
    again = api.shorten(URL)
    assert (again[0], again[1]["codigo"]) == (200, first)
    assert other[0] == 201
    assert other[1]["codigo"] != first


@pytest.mark.parametrize(
    "body",
    ["{}", '{"url": 5}', '{"url": ["http://a.com"]}', '{"url": "ftp://a.com"}', '{"url": ""}']
    + ["not json", "[1]", '{"url": null}'],
)
def test_an_invalid_url(api, body):
    assert api("POST", "/links", body) == (400, {"erro": "url inválida"}, None)


@pytest.mark.parametrize("url", ["http://a.com/b c", "http://a.com/pão", "http://a.com/b "])
def test_a_space_or_an_accent(api, url):
    assert api.shorten(url) == (400, {"erro": "url inválida"}, None)
    assert api.shorten("http://a.com/b%20c")[0] == 201


def test_redirect(api):
    code = api.shorten(URL)[1]["codigo"]
    assert api("GET", f"/{code}")[::2] == (302, URL)


@pytest.mark.parametrize("path", ["/zzzzzz", "/links/zzzzzz"])
def test_a_code_that_does_not_exist(api, path):
    assert api("GET", path) == (404, {"erro": "código não encontrado"}, None)


def test_only_redirects_count(api):
    code = api.shorten(URL)[1]["codigo"]
    other = api.shorten("http://example.com/other")[1]["codigo"]
    for _ in range(3):
        api("GET", f"/{code}")
        api("GET", f"/links/{code}")
    assert api("GET", f"/links/{code}")[1] == {"codigo": code, "url": URL, "acessos": 3}
    assert api("GET", f"/links/{other}")[1]["acessos"] == 0


def test_everything_is_kept_after_a_restart(tmp_path):
    with serve(tmp_path) as api:
        code = api.shorten(URL)[1]["codigo"]
        api("GET", f"/{code}")
    with serve(tmp_path) as api:
        assert api("GET", f"/links/{code}")[1] == {"codigo": code, "url": URL, "acessos": 1}
        assert api.shorten(URL)[0] == 200
        api("GET", f"/{code}")
        assert api("GET", f"/links/{code}")[1]["acessos"] == 2
