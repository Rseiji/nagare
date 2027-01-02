"""The reference. It uses no library, because the exam only sees what goes through HTTP."""

import json
import re
import secrets
import string
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

FILE = Path("links.json")
LINKS = json.loads(FILE.read_text()) if FILE.exists() else {}


def save():
    FILE.write_text(json.dumps(LINKS))


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, data=None, location=None):
        body = json.dumps(data).encode() if data else b""
        self.send_response(status)
        if location:
            self.send_header("Location", location)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/saude":
            return self.reply(200, {"status": "ok"})
        details = self.path.startswith("/links/")
        code = self.path.rsplit("/", 1)[1]
        if code not in LINKS:
            return self.reply(404, {"erro": "código não encontrado"})
        link = LINKS[code]
        if details:
            return self.reply(200, {"codigo": code, **link})
        link["acessos"] += 1
        save()
        return self.reply(302, location=link["url"])

    def do_POST(self):
        try:
            url = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["url"]
        except (ValueError, KeyError, TypeError):
            url = None
        if not isinstance(url, str) or not re.fullmatch("https?://[!-~]*", url):
            return self.reply(400, {"erro": "url inválida"})
        for code, link in LINKS.items():
            if link["url"] == url:
                return self.reply(200, {"codigo": code, "url": url})
        code = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(6))
        LINKS[code] = {"url": url, "acessos": 0}
        save()
        return self.reply(201, {"codigo": code, "url": url})


if __name__ == "__main__":
    HTTPServer(("127.0.0.1", int(sys.argv[2])), Handler).serve_forever()
