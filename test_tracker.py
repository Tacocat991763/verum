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

import core
import logs
import server
import tracker
from pii import redact


class FakeAI:
    """Stands in for the model. No real model is tested here."""

    def __init__(self, verdict):
        self.seen, self.verdict, self.down = [], verdict, False

    def __call__(self, messages):
        if self.down:
            raise ConnectionRefusedError("model is off")
        self.seen.append(messages)
        return json.dumps({"verdict": self.verdict, "reason": "test"})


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

    def test_afk_in_the_tool_is_not_reading(self):
        start, end = self.e.replied_at, self.e.next_at
        seg = {"front": "tool", "typing": False, "scroll": False, "active": False}
        away = [{**seg, "start": start, "end": end - 20},
                {**seg, "start": end - 20, "end": end, "active": True, "scroll": True}]
        block = core.make_block(self.e, away)
        self.assertEqual(core.count(block)[0], 20)
        self.assertEqual(core.place(away, block, 20), [(block["next_at"] - 20, block["next_at"])])

    def test_unrecorded_time_is_not_counted(self):
        self.assertEqual(core.count(core.make_block(self.e, []))[0], 0)

    def test_overlap_counts_once(self):
        self.assertEqual(core.union_seconds([(0, 60), (30, 90)]), 90)

    def test_hands_on_work_bridges_short_pauses_only(self):
        def seg(start, end, front="tool", active=True):
            return {"start": start, "end": end, "front": front, "active": active, "typing": active, "scroll": False}

        segments = [seg(0, 10), seg(10, 40, active=False), seg(40, 50),
                    seg(50, 55, "other"), seg(55, 60), seg(200, 210)]
        self.assertEqual(core.work_spans(segments), [(0, 50), (55, 60), (200, 210)])
        self.assertEqual(list(core.subtract((0, 50), [(10, 20), (45, 90)])), [(0, 10), (20, 45)])

    def test_matching_research_counts_and_other_browsing_does_not(self):
        def seg(start, end, front):
            return {"start": start, "end": end, "front": front, "active": True, "typing": False, "scroll": False}

        segments = [seg(0, 60, "tool"), seg(60, 120, "research"), seg(120, 180, "other")]
        self.assertEqual(core.work_spans(segments), [(0, 120)])

    def test_keywords_skip_filler_words(self):
        names, words = core.keywords([(0, "/home/x/main/robot-arm", "how do I use the zenoh router")])
        self.assertEqual(names, ["arm", "robot"])
        self.assertEqual(words, ["router", "zenoh"])

    def test_only_matching_browser_pages_are_research(self):
        def sort(app, title):
            return core.categorize(app, title, ["konsole"], (["robot"], ["router", "zenoh"]))

        self.assertEqual(sort("firefox", "Zenoh router setup - Mozilla Firefox"), "research")
        self.assertEqual(sort("chrome.exe", "Robot videos"), "research")
        self.assertEqual(sort("Safari", "router reviews"), "other")
        self.assertEqual(sort("firefox", "zenoh router (Private Browsing)"), "other")
        self.assertEqual(sort("org.kde.dolphin", "robot"), "other")
        self.assertEqual(sort("org.kde.konsole", "anything"), "tool")
        self.assertEqual(sort("", ""), "unknown")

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
        sent_to_ai = self.ai.seen[0][1]["content"]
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

    def test_model_off_saves_nothing_so_you_can_retry(self):
        self.fingerprint()
        self.ai.down = True
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.submit(self.block)
        self.assertEqual(caught.exception.code, 503)
        self.ai.down = False
        self.assertEqual(self.submit(self.block)["seconds"], 360)

    def test_adduser_creates_the_missing_config(self):
        tracker.DATA, old = server.DB.parent / "missing" / "data", tracker.DATA
        self.addCleanup(setattr, tracker, "DATA", old)
        server.add_user("sam")
        self.settings["token"] = tracker.config()["token"]
        self.fingerprint()  # the saved token is accepted

    def test_review_needs_key_and_upload_needs_token(self):
        with self.assertRaises(urllib.error.HTTPError):
            self.get("/review/1?key=wrong")
        self.settings["token"] = "wrong"
        with self.assertRaises(urllib.error.HTTPError):
            self.fingerprint()


if __name__ == "__main__":
    unittest.main()
