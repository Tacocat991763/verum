#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Server:  server.py adduser NAME  |  server.py run.  Listens on this computer unless HOST is set."""
import base64
import hashlib
import hmac
import html
import json
import os
import re
import secrets
import sqlite3
import sys
import time
import urllib.request
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlencode, urlsplit

import core
import rater
import tracker

DB = Path(os.environ.get("TRACKER_DB", Path(__file__).with_name("server.db")))
WEB = Path(__file__).with_name("web")
MAX_BODY = 5_000_000
LATE_SECONDS = 15 * 60  # a fingerprint arriving later than this is flagged
SCHEMA = """
CREATE TABLE IF NOT EXISTS users (name TEXT PRIMARY KEY, token_hash TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS accounts (sub TEXT PRIMARY KEY, name TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS fingerprints (user TEXT, fp TEXT, at REAL, PRIMARY KEY (user, fp));
CREATE TABLE IF NOT EXISTS submissions (id INTEGER PRIMARY KEY, user TEXT, project TEXT,
    repo TEXT, git TEXT, at REAL, hidden INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS blocks (user TEXT, id TEXT, submission INTEGER, metrics TEXT,
    seconds REAL, verdict TEXT, reason TEXT, flags TEXT, PRIMARY KEY (user, id));
"""


def database():
    db = sqlite3.connect(DB)
    db.executescript(SCHEMA)
    return db


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def add_user(name):
    """Create the account (or replace its token) and save the token to this computer's config."""
    token, db = secrets.token_urlsafe(32), database()
    with db:
        db.execute("INSERT OR REPLACE INTO users VALUES (?,?)", (name, token_hash(token)))
    db.close()
    tracker.DATA.mkdir(parents=True, exist_ok=True)
    path = tracker.DATA / "config.json"
    saved = json.loads(path.read_text()) if path.exists() else {}
    path.touch(mode=0o600)
    path.chmod(0o600)
    path.write_text(json.dumps({**saved, "token": token}, indent=2))
    return path


def valid_block(b):
    numbers = ("replied_at", "next_at", "reply_words", "next_words", "tool_s", "typing_s")
    return (isinstance(b, dict) and set(b) == {*core.METRICS, "text"}
            and all(type(b[k]) in (int, float) and 0 <= b[k] < 1e11 for k in numbers)
            and all(type(b[k]) is bool for k in ("measured", "scrolled"))
            and all(isinstance(b[k], str) for k in ("id", "project", "text_hash"))
            and b["replied_at"] <= b["next_at"] <= time.time() + 60
            and isinstance(b["text"], dict))


def total(rows):
    """rows of (next_at, seconds); overlapping sessions count once."""
    return core.union_seconds((end - seconds, end) for end, seconds in rows)


def accept_submission(db, user, payload, client):
    blocks = payload["blocks"]
    if not (isinstance(payload["project"], str) and blocks and all(map(valid_block, blocks))):
        raise ValueError("malformed submission")
    ids = [b["id"] for b in blocks]
    used = db.execute(f"SELECT COUNT(*) FROM blocks WHERE user=? AND id IN ({','.join('?' * len(ids))})",
                      [user, *ids]).fetchone()[0]
    if used or len(set(ids)) != len(ids):
        raise ValueError("a block was already submitted")
    results = []
    for b in blocks:  # rate before writing, so no transaction is held during AI calls
        flags = []
        row = db.execute("SELECT at FROM fingerprints WHERE user=? AND fp=?",
                         (user, core.fingerprint(b))).fetchone()
        if not row:
            flags.append("no matching fingerprint")
        elif row[0] - b["next_at"] > LATE_SECONDS:
            flags.append("fingerprint arrived late")
        if core.digest(b["text"]) != b["text_hash"]:
            flags.append("text changed after recording")
        verdict, reason = rater.rate(client, b) if b["measured"] else ("unrated", "Not recorded.")
        seconds = core.count(b, verdict)[0]
        if "no matching fingerprint" in flags:
            seconds = 0.0
        results.append((b, seconds, verdict, reason, flags))
    with db:
        number = db.execute(
            "INSERT INTO submissions (user, project, repo, git, at) VALUES (?,?,?,?,?)",
            (user, payload["project"][:100], str(payload.get("repo", ""))[:300],
             json.dumps(payload.get("git")), time.time())).lastrowid
        for b, seconds, verdict, reason, flags in results:  # the text is deliberately not stored
            db.execute("INSERT INTO blocks VALUES (?,?,?,?,?,?,?,?)",
                       (user, b["id"], number, json.dumps({k: b[k] for k in core.METRICS}),
                        seconds, verdict, reason, ", ".join(flags)))
    return {"id": number, "seconds": total((b["next_at"], s) for b, s, *_ in results),
            "flagged": sum(bool(r[4]) for r in results)}


# --- sign-in ---------------------------------------------------------------

def env(name, default=""):
    return os.environ.get(name, default)


def base_url():
    return env("BASE_URL", f"http://127.0.0.1:{env('PORT', '8787')}").rstrip("/")


SESSION_KEY = (env("SESSION_KEY") or secrets.token_hex(32)).encode()


def sign(data, ttl):
    body = base64.urlsafe_b64encode(json.dumps({**data, "exp": time.time() + ttl}).encode()).decode()
    return body + "." + hmac.new(SESSION_KEY, body.encode(), hashlib.sha256).hexdigest()


def unsign(token):
    try:
        body, mac = token.split(".")
        if not hmac.compare_digest(mac, hmac.new(SESSION_KEY, body.encode(), hashlib.sha256).hexdigest()):
            return None
        data = json.loads(base64.urlsafe_b64decode(body))
        return data if data["exp"] > time.time() else None
    except (ValueError, KeyError, TypeError):
        return None


def fetch_user(code):
    """Swap the code for a token, then ask who it belongs to. Both calls are server to server."""
    auth = env("HCA_URL", "https://auth.hackclub.com")
    body = json.dumps({"grant_type": "authorization_code", "code": code,
                       "redirect_uri": base_url() + "/auth/callback",
                       "client_id": env("HCA_CLIENT_ID"), "client_secret": env("HCA_CLIENT_SECRET")}).encode()
    request = urllib.request.Request(auth + "/oauth/token", body,
                                     {"Content-Type": "application/json", "User-Agent": "verum"})
    with urllib.request.urlopen(request, timeout=15) as r:
        token = json.load(r)["access_token"]
    request = urllib.request.Request(auth + "/oauth/userinfo",
                                     headers={"Authorization": "Bearer " + token, "User-Agent": "verum"})
    with urllib.request.urlopen(request, timeout=15) as r:
        return json.load(r)


def listed(variable, sub):
    return sub in filter(None, env(variable).split(","))


# --- pages -----------------------------------------------------------------

def esc(value):
    return html.escape(str(value))


def nav(sub, name):
    links = '<a href="/">About</a>'
    if sub:
        links += '<a href="/home">Home</a>'
        if name:
            links += f'<a href="/u/{esc(name)}">Public profile</a>'
        if listed("REVIEWER_IDS", sub):
            links += '<a href="/review">Reviewer</a>'
        links += '<a href="/auth/logout">Sign out</a>'
    else:
        links += '<a href="/auth/login">Sign in</a>'
    return f'<a class="logo" href="/">VERUM</a><div>{links}</div>'


def hours(seconds):
    minutes = int(seconds // 60)
    return f"{minutes // 60}h {minutes % 60:02d}m"


def stats(*pairs):
    return '<div class="stats">' + "".join(
        f'<div class="card"><small>{esc(k)}</small><b>{esc(v)}</b></div>' for k, v in pairs) + "</div>"


def submitted(db, name, hidden=False):
    """(project, next_at, seconds) for every submitted block."""
    return [(project, json.loads(metrics)["next_at"], seconds) for project, metrics, seconds in db.execute(
        "SELECT s.project, b.metrics, b.seconds FROM blocks b JOIN submissions s ON s.id=b.submission "
        "WHERE s.user=?" + ("" if hidden else " AND s.hidden=0"), (name,))]


def overview(rows, link):
    now = time.time()
    day = now - now % 86400  # days are UTC
    projects = {}
    for project, end, seconds in rows:
        projects.setdefault(project, []).append((end, seconds))
    cards = "".join(
        f'<tr><td>{link(p)}<td>{hours(total(r))}' for p, r in sorted(projects.items()))
    return (stats(("Today (UTC)", hours(total((e, s) for _, e, s in rows if e >= day))),
                  ("Last 7 days", hours(total((e, s) for _, e, s in rows if e >= now - 7 * 86400))),
                  ("All time", hours(total((e, s) for _, e, s in rows))),
                  ("Projects", len(projects)))
            + (f"<table><tr><th>Project<th>Hours</tr>{cards}</table>" if cards
               else "<p>Nothing submitted yet.</p>"))


def profile(db, name):
    if not db.execute("SELECT 1 FROM users WHERE name=?", (name,)).fetchone():
        return None
    return f"<h2>@{esc(name)}</h2>" + overview(submitted(db, name), esc)


CONNECT = """<div class="card"><h3>Connect your computer</h3>
<p>Make a token, then run this in the tracker folder and paste it when asked.
A new token replaces the old one.</p><pre>python3 tracker.py connect {url}</pre>
<form method="post" action="/token"><button>Make a token</button></form></div>"""


def home(db, name):
    rows = submitted(db, name, hidden=True)
    return (f"<h2>Hi, @{esc(name)}</h2><p class='lead'>Only what you submit appears here.</p>"
            + overview(rows, lambda p: f'<a href="/project?p={quote(p)}">{esc(p)}</a>')
            + CONNECT.format(url=esc(base_url())))


def block_table(db, number):
    rows = ""
    for metrics, seconds, verdict, reason, flags in db.execute(
            "SELECT metrics, seconds, verdict, reason, flags FROM blocks WHERE submission=?", (number,)):
        m = json.loads(metrics)
        cells = [time.strftime("%d %b %H:%M", time.gmtime(m["next_at"])), f"{seconds / 60:.1f}",
                 verdict, reason, flags]
        rows += "<tr>" + "".join(f"<td>{esc(c)}" for c in cells)
    return f"<table><tr><th>UTC<th>Minutes<th>Verdict<th>Reason<th>Flags</tr>{rows}</table>"


def project_page(db, name, project):
    found = db.execute("SELECT id, at, hidden FROM submissions WHERE user=? AND project=? ORDER BY id DESC",
                       (name, project)).fetchall()
    if not found:
        return None
    body = f"<h2>{esc(project)}</h2>"
    for number, at, hidden in found:
        body += (f"<h3 class='sec'>Submission {number}, {time.strftime('%d %b', time.gmtime(at))}"
                 f"{' (hidden from your profile)' if hidden else ''}</h3>"
                 f"<form method='post' action='/hide'><input type='hidden' name='id' value='{number}'>"
                 f"<input type='hidden' name='hidden' value='{0 if hidden else 1}'>"
                 f"<button>{'Show on profile' if hidden else 'Hide from profile'}</button></form>"
                 + block_table(db, number))
    return body


def review_list(db):
    rows = "".join(f"<tr><td><a href='/review/{n}'>Submission {n}</a><td>{esc(u)}<td>{esc(p)}"
                   for n, u, p in db.execute("SELECT id, user, project FROM submissions ORDER BY id DESC"))
    return f"<h2>Submissions</h2><table><tr><th>Number<th>Builder<th>Project</tr>{rows}</table>"


def review(db, number):
    s = db.execute("SELECT user, project, repo, git FROM submissions WHERE id=?", (number,)).fetchone()
    if not s:
        return None
    return (f"<h2>Submission {number}: {esc(s[1])} by {esc(s[0])}</h2>"
            f"<p>Repository (claimed): {esc(s[2] or 'none')}<br>Git numbers (reported by the "
            f"submitter's computer): {esc(s[3])}</p>" + block_table(db, number))


def set_hidden(db, user, number, hidden):
    with db:
        db.execute("UPDATE submissions SET hidden=? WHERE id=? AND user=?", (bool(hidden), number, user))


class Handler(BaseHTTPRequestHandler):
    client = None

    def reply(self, status, body="", kind="text/html", headers=()):
        data = body.encode()
        self.send_response(status)
        for key, value in [("Content-Type", kind + "; charset=utf-8"), ("Content-Length", str(len(data))),
                           ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
                           ("X-Frame-Options", "DENY"), *headers]:
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(data)

    def redirect(self, to, headers=()):
        self.reply(302, headers=[("Location", to), *headers])

    def cookie(self, name):
        jar = cookies.SimpleCookie(self.headers.get("Cookie", ""))
        return unsign(jar[name].value) if name in jar else None

    def set_cookie(self, name, value, age):
        secure = "; Secure" if base_url().startswith("https") else ""
        return ("Set-Cookie", f"{name}={value}; Path=/; HttpOnly; SameSite=Lax; Max-Age={age}{secure}")

    def signed_in(self, db):
        """(Hack Club ID, username). Either may be None."""
        session = self.cookie("session")
        if not session or not listed("ALLOWED_IDS", session["sub"]):
            return None, None
        row = db.execute("SELECT name FROM accounts WHERE sub=?", (session["sub"],)).fetchone()
        return session["sub"], row[0] if row else None

    def page(self, db, status, body):
        sub, name = self.signed_in(db)
        self.reply(status, '<!doctype html><html lang="en"><meta charset="utf-8">'
                   '<meta name="viewport" content="width=device-width,initial-scale=1"><title>Verum</title>'
                   '<link rel="stylesheet" href="/style.css"><div class="wrap">'
                   f'<nav class="site">{nav(sub, name)}</nav>{body}</div>')

    def callback(self, query):
        saved = self.cookie("state")
        if not saved or not query.get("code") or not hmac.compare_digest(
                saved["s"].encode(), query.get("state", "").encode()):
            return self.reply(400, "Sign-in expired or was not started here. <a href='/auth/login'>Try again</a>")
        try:
            sub = str(fetch_user(query["code"])["sub"])
        except Exception as error:  # any failure here means the same thing to the visitor
            self.log_error("sign-in failed: %s", type(error).__name__)
            return self.reply(502, "Hack Club Auth sign-in failed. <a href='/auth/login'>Try again</a>")
        if not listed("ALLOWED_IDS", sub):
            return self.reply(403, f"Verum is invitation only for now. Your ID is {esc(sub)}.")
        self.redirect("/home", [self.set_cookie("session", sign({"sub": sub}, 7 * 86400), 7 * 86400),
                                self.set_cookie("state", "", 0)])

    def do_GET(self):
        url = urlsplit(self.path)
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        if url.path == "/auth/login":
            state = secrets.token_urlsafe(24)
            target = env("HCA_URL", "https://auth.hackclub.com") + "/oauth/authorize?" + urlencode({
                "client_id": env("HCA_CLIENT_ID"), "redirect_uri": base_url() + "/auth/callback",
                "response_type": "code", "scope": "openid", "state": state})
            return self.redirect(target, [self.set_cookie("state", sign({"s": state}, 600), 600)])
        if url.path == "/auth/callback":
            return self.callback(query)
        if url.path == "/auth/logout":
            return self.redirect("/", [self.set_cookie("session", "", 0)])
        if url.path == "/style.css":
            return self.reply(200, (WEB / "style.css").read_text(), "text/css")
        db = database()
        try:
            sub, name = self.signed_in(db)
            body = None
            if url.path == "/":
                return self.reply(200, (WEB / "index.html").read_text().replace("<!--nav-->", nav(sub, name)))
            if url.path.startswith("/u/"):
                body = profile(db, unquote(url.path[3:]))
            elif url.path in ("/home", "/project", "/review") or url.path.startswith("/review/"):
                if not sub:
                    return self.redirect("/auth/login")
                if url.path.startswith("/review"):
                    if not listed("REVIEWER_IDS", sub):
                        return self.page(db, 403, "<p>Reviewers only.</p>")
                    match = re.fullmatch(r"/review/(\d{1,9})", url.path)
                    body = review(db, int(match[1])) if match else review_list(db)
                elif not name:
                    body = ("<h2>Pick a username</h2><p>It appears on your public profile.</p>"
                            "<form method='post' action='/name'><input name='name' required "
                            "pattern='[A-Za-z0-9_-]{1,30}'> <button>Save</button></form>")
                else:
                    body = home(db, name) if url.path == "/home" else project_page(db, name, query.get("p", ""))
            if body is None:
                return self.page(db, 404, "<p>Not found.</p>")
            self.page(db, 200, body)
        finally:
            db.close()

    def form(self, db, data):
        """A button or form on the website, authorised by the session cookie."""
        sub, name = self.signed_in(db)
        # Browsers send Origin on every POST, so another site cannot press these buttons.
        if not sub or self.headers.get("Origin") != base_url():
            return self.reply(403, "Not allowed.")
        fields = {k: v[0] for k, v in parse_qs(data.decode()).items()}
        if self.path == "/name" and not name:
            wanted = fields.get("name", "")
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,30}", wanted):
                return self.page(db, 400, "<p>Use letters, numbers, _ or -.</p>")
            try:
                with db:
                    db.execute("INSERT INTO users VALUES (?,NULL)", (wanted,))
                    db.execute("INSERT INTO accounts VALUES (?,?)", (sub, wanted))
            except sqlite3.IntegrityError:
                return self.page(db, 400, "<p>That name is taken.</p>")
            return self.redirect("/home")
        if self.path == "/token" and name:
            token = secrets.token_urlsafe(32)
            with db:
                db.execute("UPDATE users SET token_hash=? WHERE name=?", (token_hash(token), name))
            return self.page(db, 200, "<h2>Your token</h2><p>Copy it now. It is shown once.</p>"
                             f"<pre>{token}</pre><a href='/home'>Done</a>")
        if self.path == "/hide" and name:
            set_hidden(db, name, int(fields["id"]), fields["hidden"] == "1")
            return self.redirect("/home")
        self.reply(404, "Not found.")

    def do_POST(self):
        db = database()
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= MAX_BODY and self.path != "/token":
                return self.reply(413, '{"error": "too large or empty"}', "application/json")
            if not self.path.startswith("/api/"):
                return self.form(db, self.rfile.read(min(max(length, 0), 10_000)))
            token = self.headers.get("Authorization", "").removeprefix("Bearer ")
            row = db.execute("SELECT name FROM users WHERE token_hash=?", (token_hash(token),)).fetchone()
            if not row:
                return self.reply(401, '{"error": "bad token"}', "application/json")
            payload = json.loads(self.rfile.read(length))
            result = {}
            if self.path == "/api/fingerprint":
                fps = payload["fingerprints"]
                if not all(isinstance(f, str) and re.fullmatch("[0-9a-f]{64}", f) for f in fps):
                    raise ValueError("bad fingerprint")
                with db:
                    db.executemany("INSERT OR IGNORE INTO fingerprints VALUES (?,?,?)",
                                   [(row[0], f, time.time()) for f in fps])
            elif self.path == "/api/submit":
                result = accept_submission(db, row[0], payload, self.client)
            elif self.path == "/api/hide":
                set_hidden(db, row[0], payload["id"], payload["hidden"])
            else:
                return self.reply(404, '{"error": "not found"}', "application/json")
            self.reply(200, json.dumps(result), "application/json")
        except rater.Unavailable as error:
            self.reply(503, json.dumps({"error": str(error)}), "application/json")
        except (ValueError, KeyError, TypeError, sqlite3.IntegrityError) as error:
            self.reply(400, json.dumps({"error": str(error)}), "application/json")
        finally:
            db.close()


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "adduser":
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,30}", sys.argv[2]):
            sys.exit("Use letters, numbers, _ or -.")
        path = add_user(sys.argv[2])
        print(f"Account ready. Its token is saved in {path}")
    elif sys.argv[1:2] == ["run"]:
        Handler.client = rater.make_client()
        host, port = env("HOST", "127.0.0.1"), int(env("PORT", "8787"))
        print(f"{base_url()}  AI rating: {'on' if Handler.client else 'off (set TRACKER_AI_URL and TRACKER_MODEL)'}")
        ThreadingHTTPServer((host, port), Handler).serve_forever()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
