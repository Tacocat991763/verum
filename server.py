#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Server:  server.py adduser NAME  |  server.py run.  Listens on this computer only."""
import hashlib
import html
import json
import os
import re
import secrets
import sqlite3
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

import core
import rater
import tracker

DB = Path(os.environ.get("TRACKER_DB", Path(__file__).with_name("server.db")))
MAX_BODY = 5_000_000
LATE_SECONDS = 15 * 60  # a fingerprint arriving later than this is flagged
SCHEMA = """
CREATE TABLE IF NOT EXISTS users (name TEXT PRIMARY KEY, token_hash TEXT UNIQUE);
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


def profile(db, name):
    if not db.execute("SELECT 1 FROM users WHERE name=?", (name,)).fetchone():
        return None
    projects = {}
    for project, metrics, seconds in db.execute(
            "SELECT s.project, b.metrics, b.seconds FROM blocks b JOIN submissions s ON s.id=b.submission "
            "WHERE s.user=? AND s.hidden=0", (name,)):
        projects.setdefault(project, []).append((json.loads(metrics)["next_at"], seconds))
    rows = "".join(f"<tr><td>{html.escape(p)}<td>{total(r) / 3600:.2f}" for p, r in sorted(projects.items()))
    return (f"<h1>{html.escape(name)}</h1><p>{total(x for r in projects.values() for x in r) / 3600:.2f} "
            f"submitted hours</p><table><tr><th>Project<th>Hours</tr>{rows}</table>")


def review(db, number):
    s = db.execute("SELECT user, project, repo, git FROM submissions WHERE id=?", (number,)).fetchone()
    if not s:
        return None
    rows = ""
    for metrics, seconds, verdict, reason, flags in db.execute(
            "SELECT metrics, seconds, verdict, reason, flags FROM blocks WHERE submission=?", (number,)):
        m = json.loads(metrics)
        cells = [time.strftime("%d %b %H:%M", time.gmtime(m["next_at"])), f"{seconds / 60:.1f}",
                 verdict, reason, flags]
        rows += "<tr>" + "".join(f"<td>{html.escape(c)}" for c in cells)
    return (f"<h1>Submission {number}: {html.escape(s[1])} by {html.escape(s[0])}</h1>"
            f"<p>Repository (claimed): {html.escape(s[2] or 'none')}<br>Git numbers (reported by the "
            f"submitter's computer): {html.escape(s[3])}</p><table><tr><th>UTC<th>Minutes<th>Verdict"
            f"<th>Reason<th>Flags</tr>{rows}</table>")


class Handler(BaseHTTPRequestHandler):
    client = None
    review_key = ""

    def reply(self, status, body, kind="application/json"):
        data = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        url = urlsplit(self.path)
        db = database()
        page = None
        if url.path.startswith("/u/"):
            page = profile(db, unquote(url.path[3:]))
        elif match := re.fullmatch(r"/review/(\d{1,9})", url.path):
            key = parse_qs(url.query).get("key", [""])[0]
            if self.review_key and secrets.compare_digest(key.encode(), self.review_key.encode()):
                page = review(db, int(match[1]))
        db.close()
        if page is None:
            return self.reply(404, '{"error": "not found"}')
        style = "<style>body{font-family:sans-serif;margin:2em}td,th{padding:4px 10px;text-align:left}</style>"
        self.reply(200, '<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="10">'
                   + style + page, "text/html")

    def do_POST(self):
        db = database()
        try:
            token = self.headers.get("Authorization", "").removeprefix("Bearer ")
            row = db.execute("SELECT name FROM users WHERE token_hash=?", (token_hash(token),)).fetchone()
            if not row:
                return self.reply(401, '{"error": "bad token"}')
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= MAX_BODY:
                return self.reply(413, '{"error": "too large or empty"}')
            payload = json.loads(self.rfile.read(length))
            if self.path == "/api/fingerprint":
                fps = payload["fingerprints"]
                if not all(isinstance(f, str) and re.fullmatch("[0-9a-f]{64}", f) for f in fps):
                    raise ValueError("bad fingerprint")
                with db:
                    db.executemany("INSERT OR IGNORE INTO fingerprints VALUES (?,?,?)",
                                   [(row[0], f, time.time()) for f in fps])
                return self.reply(200, "{}")
            if self.path == "/api/submit":
                return self.reply(200, json.dumps(accept_submission(db, row[0], payload, self.client)))
            if self.path == "/api/hide":
                with db:
                    db.execute("UPDATE submissions SET hidden=? WHERE id=? AND user=?",
                               (bool(payload["hidden"]), payload["id"], row[0]))
                return self.reply(200, "{}")
            self.reply(404, '{"error": "not found"}')
        except rater.Unavailable as error:
            self.reply(503, json.dumps({"error": str(error)}))
        except (ValueError, KeyError, TypeError) as error:
            self.reply(400, json.dumps({"error": str(error)}))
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
        Handler.review_key = os.environ.get("TRACKER_REVIEW_KEY", "")
        port = int(os.environ.get("TRACKER_PORT", 8787))
        print(f"http://127.0.0.1:{port}  AI rating: {'on' if Handler.client else 'off (set TRACKER_AI_URL and TRACKER_MODEL)'}")
        ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
