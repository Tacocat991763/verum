# SPDX-License-Identifier: AGPL-3.0-only
import json
import sqlite3
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from types import SimpleNamespace

import core
import logs
import server
import tracker
from pii import redact


class FakeAI:
    """Stands in for the Anthropic client. No real model is tested here."""

    def __init__(self, verdict):
        self.seen = []
        answer = SimpleNamespace(type="text", text=json.dumps({"verdict": verdict, "reason": "test"}))

        def create(**request):
            self.seen.append(request)
            return SimpleNamespace(stop_reason="end_turn", content=[answer])

        self.beta = SimpleNamespace(messages=SimpleNamespace(create=create))


def record(kind, uuid, at, text):
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(at))
    r = {"type": kind, "uuid": uuid, "cwd": "/home/someone/game", "timestamp": stamp,
         "message": {"content": [{"type": "text", "text": text}]}}
    if kind == "user":
        r["origin"] = {"kind": "human"}
    return r


def example(start):
    records = [record("user", "a", start, "why is my jump floaty, mail me at kid@example.com"),
               record("assistant", "b", start + 10, "gravity " * 600),
               record("user", "c", start + 910, "okay")]
    (e,) = logs.exchanges(records, set())
    return e


def segments(e, scroll=True):
    return [{"start": e.replied_at, "end": e.next_at, "front": "tool", "typing": False, "scroll": scroll}]


class Rules(unittest.TestCase):
    def setUp(self):
        self.e = example(int(time.time()) - 1000)

    def test_reading_is_capped(self):
        block = core.make_block(self.e, segments(self.e))
        self.assertEqual(core.count(block)[0], 360)  # 600 words at 100 wpm, not 900 s

    def test_long_reply_without_scrolling_gets_no_reading(self):
        block = core.make_block(self.e, segments(self.e, scroll=False))
        self.assertEqual(core.count(block)[0], 0)

    def test_unrecorded_time_is_not_counted(self):
        self.assertEqual(core.count(core.make_block(self.e, []))[0], 0)

    def test_overlap_counts_once(self):
        self.assertEqual(core.union_seconds([(0, 60), (30, 90)]), 90)

    def test_filter(self):
        text, n = redact("a@b.co /home/sam/x password=hunter22 sk-abcdefghijklmnopqrstu 555-123-4567")
        for secret in ("a@b.co", "sam", "hunter22", "sk-abc", "4567"):
            self.assertNotIn(secret, text)
        self.assertEqual(n, 5)


class EndToEnd(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        server.DB = Path(folder.name) / "test.db"
        db = server.database()
        with db:
            db.execute("INSERT INTO users VALUES (?,?)", ("sam", server.token_hash("t")))
        db.close()
        self.ai = FakeAI("engaged")
        server.Handler.client, server.Handler.review_key = self.ai, "rk"
        server.Handler.log_message = lambda *a: None
        self.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)
        self.url = f"http://127.0.0.1:{self.httpd.server_port}"
        self.settings = {"server": self.url, "token": "t"}
        e = example(int(time.time()) - 1000)
        self.block = core.make_block(e, segments(e))

    def submit(self, block):
        return tracker.post(self.settings, "/api/submit", {
            "project": block["project"], "repo": "", "git": None,
            "blocks": [{k: block[k] for k in (*core.METRICS, "text")}]})

    def fingerprint(self):
        tracker.post(self.settings, "/api/fingerprint", {"fingerprints": [core.fingerprint(self.block)]})

    def get(self, path):
        return urllib.request.urlopen(self.url + path).read().decode()

    def test_submit_rate_and_view(self):
        self.fingerprint()
        result = self.submit(self.block)
        self.assertEqual((result["seconds"], result["flagged"]), (360, 0))
        self.assertIn("0.10", self.get("/u/sam"))
        self.assertIn("engaged", self.get("/review/1?key=rk"))
        sent_to_ai = self.ai.seen[0]["messages"][0]["content"]
        self.assertNotIn("kid@example.com", sent_to_ai)
        self.assertNotIn(b"gravity", server.DB.read_bytes())  # text is not stored
        with self.assertRaises(urllib.error.HTTPError):
            self.submit(self.block)  # the same block twice

    def test_edited_numbers_count_nothing(self):
        self.fingerprint()
        result = self.submit({**self.block, "tool_s": 899.0})
        self.assertEqual((result["seconds"], result["flagged"]), (0, 1))

    def test_edited_text_is_flagged(self):
        self.fingerprint()
        block = {**self.block, "text": {**self.block["text"], "next_prompt": "much better"}}
        self.assertEqual(self.submit(block)["flagged"], 1)

    def test_review_needs_key_and_upload_needs_token(self):
        with self.assertRaises(urllib.error.HTTPError):
            self.get("/review/1?key=wrong")
        self.settings["token"] = "wrong"
        with self.assertRaises(urllib.error.HTTPError):
            self.fingerprint()


if __name__ == "__main__":
    unittest.main()
