"""Sign the recorder in through the browser: OAuth with PKCE, answered on this computer."""

import base64
import hashlib
import json
import secrets
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit

CLIENT_ID = "verum-recorder"
WAIT_SECONDS = 300


def challenge(verifier):
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")


def sign_in(server, open_browser=webbrowser.open, scope="recorder"):
    """Returns an access token for `server`, or raises ValueError."""
    state, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(48)
    answer = {}

    class Callback(BaseHTTPRequestHandler):
        def do_GET(self):
            url = urlsplit(self.path)
            query = {k: v[0] for k, v in parse_qs(url.query).items()}
            # Only the answer to this attempt counts.
            ours = url.path == "/callback" and secrets.compare_digest(query.get("state", ""), state)
            if ours:
                answer.update(query)
            self.send_response(200 if ours else 404)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            if ours:
                self.wfile.write(b"You can close this tab and go back to Verum.")

        def log_message(self, *args):
            pass  # the address holds the sign-in code

    with HTTPServer(("127.0.0.1", 0), Callback) as listener:
        redirect = f"http://127.0.0.1:{listener.server_port}/callback"
        address = f"{server}/oauth/authorize?" + urlencode({
            "client_id": CLIENT_ID, "redirect_uri": redirect, "response_type": "code",
            "scope": scope, "state": state,
            "code_challenge": challenge(verifier), "code_challenge_method": "S256"})
        print(f"Sign in with Hack Club in your browser. If it does not open, visit:\n  {address}")
        open_browser(address)
        listener.timeout = 1
        deadline = time.monotonic() + WAIT_SECONDS
        while not answer and time.monotonic() < deadline:
            listener.handle_request()

    if "code" not in answer:
        raise ValueError("Sign-in was refused." if answer else "Sign-in timed out.")
    request = urllib.request.Request(f"{server}/oauth/token", urlencode({
        "grant_type": "authorization_code", "client_id": CLIENT_ID, "code": answer["code"],
        "redirect_uri": redirect, "code_verifier": verifier}).encode())
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)["access_token"]


def editor_key(server, open_browser=webbrowser.open):
    """A key for editor plugins, after its own approval. The token used to fetch it is thrown away."""
    token = sign_in(server, open_browser, scope="api_keys")
    request = urllib.request.Request(f"{server}/api/v1/authenticated/api_keys",
                                     headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(request, timeout=30) as response:
        key = json.load(response)["token"]
    revoke = urllib.request.Request(f"{server}/oauth/revoke",
                                    urlencode({"client_id": CLIENT_ID, "token": token}).encode())
    with urllib.request.urlopen(revoke, timeout=30):
        return key
