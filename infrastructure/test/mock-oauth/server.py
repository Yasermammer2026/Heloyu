"""Test-only mock OAuth 2.0 identity provider (Keycloak-compatible paths). Never used outside compose.test.yaml.

GoTrue's `keycloak` external provider is pointed at this server so automated tests can exercise the whole
external sign-in path (authorize -> provider -> callback -> PKCE code exchange, identity linking) without a
real provider. Real Google sign-in is verified manually (see docs/testing.md).

Tests choose the identity the next sign-in returns:  POST /_next  {"sub": "...", "email": "...",
"email_verified": true, "name": "..."}. Each authorization consumes it. Only the Python standard library.
"""

import base64
import json
import secrets
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PREFIX = "/realms/heloyu/protocol/openid-connect"
_next: dict[str, object] = {}
_codes: dict[str, dict[str, object]] = {}
_tokens: dict[str, dict[str, object]] = {}


class Handler(BaseHTTPRequestHandler):
    def _send(self, status: int, body: object | None = None, headers: dict[str, str] | None = None) -> None:
        payload = json.dumps(body).encode() if body is not None else b""
        self.send_response(status)
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        if body is not None:
            self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _form(self) -> dict[str, str]:
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length).decode()
        if self.headers.get("Content-Type", "").startswith("application/json"):
            return json.loads(raw or "{}")
        return {k: v[0] for k, v in urllib.parse.parse_qs(raw).items()}

    def do_GET(self) -> None:
        url = urllib.parse.urlparse(self.path)
        query = {k: v[0] for k, v in urllib.parse.parse_qs(url.query).items()}
        if url.path == "/health":
            self._send(200, {"status": "ok"})
        elif url.path == f"{PREFIX}/auth":
            if not _next:
                self._send(400, {"error": "no identity queued: POST /_next first"})
                return
            code = secrets.token_urlsafe(24)
            _codes[code] = dict(_next)
            _next.clear()
            target = query["redirect_uri"] + "?" + urllib.parse.urlencode({"code": code, "state": query["state"]})
            self._send(302, headers={"Location": target})
        elif url.path == f"{PREFIX}/userinfo":
            token = self.headers.get("Authorization", "").removeprefix("Bearer ")
            claims = _tokens.get(token)
            self._send(200, claims) if claims else self._send(401, {"error": "invalid_token"})
        else:
            self._send(404, {"error": "not_found"})

    def do_POST(self) -> None:
        url = urllib.parse.urlparse(self.path)
        if url.path == "/_next":
            _next.clear()
            _next.update(self._form())
            self._send(204)
        elif url.path == f"{PREFIX}/token":
            form = self._form()
            auth = self.headers.get("Authorization", "")
            if auth.startswith("Basic "):
                client_id = base64.b64decode(auth[6:]).decode().split(":", 1)[0]
            else:
                client_id = form.get("client_id", "")
            claims = _codes.pop(form.get("code", ""), None)
            if claims is None or client_id != "heloyu-test-client":
                self._send(400, {"error": "invalid_grant"})
                return
            token = secrets.token_urlsafe(24)
            _tokens[token] = claims
            self._send(200, {"access_token": token, "token_type": "bearer", "expires_in": 300})
        else:
            self._send(404, {"error": "not_found"})

    def log_message(self, format: str, *args: object) -> None:  # quiet test logs
        return


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()  # noqa: S104 (container-internal)
