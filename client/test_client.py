# SPDX-License-Identifier: AGPL-3.0-only
import io
import json
import os
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from unittest import mock
from urllib.parse import parse_qs, urlsplit

import capture
import core
import editor
import logs
import mac
import tracker
import signin
from pii import redact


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

    def test_reading_without_scrolling_counts_while_you_are_there(self):
        here = [{**s, "active": True} for s in segments(self.e, scroll=False)]
        block = core.make_block(self.e, here)
        self.assertEqual(core.count(block)[0], 360)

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

    def test_filter(self):
        text, n = redact("a@b.co /home/sam/x password=hunter22 sk-abcdefghijklmnopqrstu 555-123-4567")
        for secret in ("a@b.co", "sam", "hunter22", "sk-abc", "4567"):
            self.assertNotIn(secret, text)
        self.assertEqual(n, 5)


class ProjectName(unittest.TestCase):
    def test_folders_of_one_repository_are_one_project(self):
        with tempfile.TemporaryDirectory() as root:
            repo = os.path.join(root, "game")
            os.makedirs(os.path.join(repo, "client"))
            subprocess.run(["git", "init", "-q", repo], check=True)
            self.assertEqual(core.project_name(os.path.join(repo, "client")), "game")
            self.assertEqual(core.project_name(repo), "game")
            self.assertEqual(core.project_name(os.path.join(root, "loose", "notes")), "notes")


class SharedHashes(unittest.TestCase):
    """The same values are in test/models/ai_block_test.rb, so both languages stay in step."""

    def test_fingerprint_and_text_hash(self):
        text = {"history": [["a", "b"]], "prompt": "why", "reply": "gravity é", "next_prompt": "okay"}
        block = {"id": "c", "project": "game", "replied_at": 1000.0, "next_at": 1900.5,
                 "reply_words": 600, "next_words": 1, "measured": True, "tool_s": 360.0,
                 "typing_s": 0.0, "scrolled": False, "text_hash": core.text_digest(text)}
        self.assertEqual(core.text_digest(text), "53d589457972b251bf771a117260af55c07fa11df578e9e6a528d71b000ba974")
        self.assertEqual(core.fingerprint(block), "faab7e78ae199235c783ec735a55a9d2a8d43d84d5b0efb62226ef2b8aec375c")


class PostTest(unittest.TestCase):
    def test_an_empty_reply_is_not_an_error(self):
        settings = {"server": "https://verum.test", "token": "made-up"}
        with mock.patch("urllib.request.urlopen", lambda request, timeout: io.BytesIO(b"")):
            self.assertEqual(tracker.post(settings, "/api/v1/ai/fingerprints", {}), {})


class SignInTest(unittest.TestCase):
    def test_only_the_matching_answer_is_exchanged(self):
        real = urllib.request.urlopen
        sent = {}

        def browser(address):
            query = {k: v[0] for k, v in parse_qs(urlsplit(address).query).items()}

            def answer():
                try:
                    real(f"{query['redirect_uri']}?code=wrong&state=someone-else", timeout=5)
                except urllib.error.HTTPError:
                    pass
                real(f"{query['redirect_uri']}?code=right&state={query['state']}", timeout=5)

            sent["challenge"] = query["code_challenge"]
            threading.Thread(target=answer).start()

        def token(request, timeout):
            form = {k: v[0] for k, v in parse_qs(request.data.decode()).items()}
            self.assertEqual(form["code"], "right")
            self.assertEqual(signin.challenge(form["code_verifier"]), sent["challenge"])
            return io.BytesIO(b'{"access_token": "made-up"}')

        def urlopen(target, timeout):
            return token(target, timeout) if isinstance(target, urllib.request.Request) else real(target, timeout=timeout)

        with mock.patch("urllib.request.urlopen", urlopen), mock.patch("builtins.print"):
            self.assertEqual(signin.sign_in("https://verum.test", browser), "made-up")


class EditorConfigTest(unittest.TestCase):
    def test_other_settings_and_a_private_copy_are_kept(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.dict(os.environ, {"WAKATIME_HOME": home}):
            path = editor.config_path()
            path.write_text("[settings]\napi_key = old\nexclude = secret%project\n")
            self.assertEqual(editor.current_url(), "https://api.wakatime.com/api/v1")

            editor.write_config("https://verum.test", "new")

            self.assertEqual(editor.current_url(), "https://verum.test/api/hackatime/v1")
            self.assertEqual(editor.read().get("settings", "exclude"), "secret%project")
            self.assertEqual(editor.read().get("settings", "sync_ai_disabled"), "true")
            backup = path.with_name(".wakatime.cfg.bak")
            self.assertIn("old", backup.read_text())
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(backup.stat().st_mode & 0o777, 0o600)


class RecordLoop(unittest.TestCase):
    """The shared loop, fed by a stand-in for a system's Watcher."""

    def test_writes_what_the_watcher_saw_and_closes_it(self):
        class Fake:
            front, active, description, closed = "tool", True, "a stand-in", False

            def wait(self, timeout):
                time.sleep(timeout)
                return True, True

            def refresh(self):
                pass

            def close(self):
                self.closed = True

        watcher = Fake()
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "activity.jsonl")
            capture.record(path, [], seconds=1.5, watcher=watcher)
            with open(path) as f:
                segment = json.loads(f.readline())
        self.assertEqual([segment[k] for k in ("front", "scroll", "active", "typing")], ["tool", True, True, False])
        self.assertTrue(watcher.closed)

    def test_an_unsupported_system_is_told_so(self):
        with self.assertRaises(SystemExit):
            capture.open_watcher([], env={}, platform="freebsd")


class MacWatcher(unittest.TestCase):
    """Against a stand-in for Quartz. The real thing needs a Mac."""

    def test_front_app_and_scrolling(self):
        counts = {22: 0}

        class Quartz:
            kCGWindowListOptionOnScreenOnly, kCGWindowListExcludeDesktopElements, kCGNullWindowID = 1, 16, 0
            CGEventSourceCounterForEventType = staticmethod(lambda _, kind: counts.get(kind, 0))
            CGEventSourceSecondsSinceLastEventType = staticmethod(lambda *_: 0.5)
            CGWindowListCopyWindowInfo = staticmethod(lambda *_: [
                {"kCGWindowLayer": 25, "kCGWindowOwnerName": "Dock"},
                {"kCGWindowLayer": 0, "kCGWindowOwnerName": "Code"}])

        watcher = mac.Watcher(["code"], quartz=Quartz)
        self.assertEqual((watcher.front, watcher.active), ("tool", True))
        self.assertEqual(watcher.wait(0), (False, False))
        counts[22] = 3
        self.assertEqual(watcher.wait(0), (True, True))


class HandsOn(unittest.TestCase):
    def test_work_between_exchanges_takes_the_nearest_project(self):
        def segment(start, end):
            return {"start": start, "end": end, "front": "tool", "active": True, "typing": True, "scroll": False}

        blocks = [{"next_at": 100.0, "project": "game"}]
        segments = [segment(0, 100), segment(5000, 5060)]

        found = list(tracker.hands_on(segments, blocks, [(60, 100)]))

        self.assertEqual(found, [(0, 60, "game"), (5000, 5060, "unknown")])


if __name__ == "__main__":
    unittest.main()
