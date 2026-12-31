import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import core
import logs
import readers
import tracker


def segment(start, end, active=True):
    return {"start": start, "end": end, "front": "tool", "active": active, "typing": False, "scroll": False}


def exchanges(*turns):
    return list(logs.pair(turns, "/tmp/game"))


def conversation():
    return exchanges(("user", "u1", 0, "SECRET question"), ("assistant", "a1", 1, "SECRET answer"),
                     ("user", "u2", 2, "second"), ("assistant", "a2", 3, "reply two"), ("user", "u3", 4, "third"),
                     ("assistant", "a3", 5, "reply three"), ("user", "u4", 6, "fourth"))


class Fixes(unittest.TestCase):
    def test_a_dropped_block_leaves_no_words_behind(self):
        blocks = [core.make_block(e, []) for e in conversation()]
        payload = {"blocks": blocks}

        sent = tracker.leave_out(payload, [blocks[0]["id"]])["blocks"]

        self.assertNotIn("SECRET", str([b["text"] for b in sent]))
        self.assertEqual([core.text_digest(b["text"]) for b in sent], [b["text_hash"] for b in sent])
        self.assertIn("SECRET", str(payload))  # the preview itself is not changed

    def test_time_away_is_not_in_the_attended_stretches(self):
        found = core.measure([segment(0, 60), segment(60, 240, False), segment(240, 300)], 0, 300)

        self.assertEqual((found["attended"], found["tool_s"]), ([[0.0, 60.0], [240.0, 300.0]], 120.0))

    def test_two_chats_cannot_both_have_the_same_minutes(self):
        segments = [segment(0, 300)]
        first = core.measure(segments, 0, 200)
        second = core.measure(segments, 100, 300, [tuple(s) for s in first["attended"]])

        self.assertEqual((first["tool_s"], second["tool_s"]), (200.0, 100.0))

    def test_folders_with_one_name_stay_apart(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(tracker, "DATA", Path(folder)):
            names = [tracker.project_label(f"{folder}/{place}/website") for place in ("school", "client", "school")]

        self.assertEqual(names, ["website", "website (client)", "website"])

    def test_an_exchange_sent_just_before_stopping_is_kept(self):
        now = time.time()
        (e,) = exchanges(("user", "u", now - 9, "why"), ("assistant", "a", now - 5, "gravity"), ("user", "v", now, "ok"))
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(tracker, "DATA", Path(folder)), \
                mock.patch.object(tracker, "BLOCKS", Path(folder) / "blocks.jsonl"), \
                mock.patch.object(tracker, "ACTIVITY", Path(folder) / "activity.jsonl"), \
                mock.patch.object(logs, "every_tool", lambda since: [e]):
            settings = {"token": "", "redact_words": []}
            tracker.save_new_blocks(settings, now - 60)
            self.assertEqual(tracker.lines(tracker.BLOCKS), [])
            tracker.save_new_blocks(settings, now - 60, settle=0)
            self.assertEqual(len(tracker.lines(tracker.BLOCKS)), 1)

    def test_codex_keeps_each_turn_in_its_own_folder(self):
        def event(second, kind, text):
            return {"timestamp": f"2026-12-01T10:00:{second:02d}Z", "type": "event_msg",
                    "payload": {"type": kind, "message": text}}

        def folder(name):
            return {"timestamp": "2026-12-01T10:00:00Z", "type": "turn_context", "payload": {"cwd": name}}

        with tempfile.TemporaryDirectory() as home:
            path = Path(home) / "sessions" / "rollout-x.jsonl"
            path.parent.mkdir()
            path.write_text("".join(json.dumps(r) + "\n" for r in (
                folder("/one"), event(0, "user_message", "a"), event(1, "agent_message", "b"),
                event(2, "user_message", "c"), folder("/two"), event(3, "agent_message", "d"),
                event(4, "user_message", "e"), folder("/three"), event(5, "agent_message", "f"),
                event(6, "user_message", "g"))))
            found = list(readers.codex(0, home=home))

        self.assertEqual([e.cwd for e in found], ["/one", "/one", "/two"])


if __name__ == "__main__":
    unittest.main()
