import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

import readers

# Every log here is made up, in the layout each tool's source code or files show.


def write(path, *records):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in records))


def iso(second):
    return f"2026-12-01T10:00:{second:02d}Z"


T = 1796119200  # iso(0)


class Readers(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def check(self, found, cwd="/code/game"):
        (e,) = found
        self.assertEqual((e.prompt, e.reply, e.next_prompt, e.cwd), ("why", "gravity", "okay", cwd))
        self.assertEqual((e.replied_at - T, e.next_at - T), (10, 40))

    def test_copilot(self):
        base = self.root / "Code" / "User" / "workspaceStorage" / "abc"
        write(base / "workspace.json", {"folder": "file:///code/game"})

        def request(key, second, text):
            return {"requestId": key, "timestamp": (T + second) * 1000, "message": {"text": text}, "response": []}

        write(base / "chatSessions" / "one.jsonl",
              {"kind": 0, "v": {"requests": []}},
              {"kind": 2, "k": ["requests"], "v": [request("a", 0, "why")]},
              {"kind": 2, "k": ["requests", 0, "response"], "v": [{"kind": "thinking", "value": "hmm"}, {"value": "wrong"}]},
              {"kind": 2, "k": ["requests", 0, "response"], "i": 1, "v": [{"value": "gravity"}]},
              {"kind": 1, "k": ["requests", 0, "modelState"], "v": {"completedAt": (T + 10) * 1000}},
              {"kind": 2, "k": ["requests"], "v": [request("b", 40, "okay")]})
        self.check(readers.copilot(0, config=self.root))

    def test_codex_both_layouts(self):
        def event(second, payload):
            return {"timestamp": iso(second), "type": "event_msg", "payload": payload}

        older = [event(0, {"type": "user_message", "message": "why"}),
                 event(10, {"type": "agent_message", "message": "gravity"}),
                 event(40, {"type": "user_message", "message": "okay"})]
        newer = [event(0, {"type": "item_completed", "item": {"type": "UserMessage", "content": [{"type": "text", "text": "why"}]}}),
                 event(10, {"type": "item_completed", "item": {"type": "AgentMessage", "content": [{"type": "Text", "text": "gravity"}]}}),
                 event(40, {"type": "item_completed", "item": {"type": "UserMessage", "content": [{"type": "text", "text": "okay"}]}})]
        for name, events in (("older", older), ("newer", newer)):
            home = self.root / name
            write(home / "sessions" / "2026" / "12" / "01" / "rollout-x.jsonl",
                  {"timestamp": iso(0), "type": "session_meta", "payload": {"cwd": "/code/game"}}, *events)
            self.check(readers.codex(0, home=home))

    def test_gemini_with_a_rewind_and_a_patch(self):
        write(self.root / "projects.json", {"projects": {"/code/game": "game-1"}})
        write(self.root / "tmp" / "game-1" / "chats" / "session-x.jsonl",
              {"sessionId": "s", "projectHash": "h"},
              {"id": "a", "timestamp": iso(0), "type": "user", "content": [{"text": "why"}]},
              {"id": "b", "timestamp": iso(10), "type": "gemini", "content": "draft"},
              {"$patch": {"id": "b", "content": "gravity"}},
              {"id": "gone", "timestamp": iso(20), "type": "user", "content": "undone"},
              {"$rewindTo": "gone"},
              {"id": "c", "timestamp": iso(40), "type": "user", "content": "okay"})
        self.check(readers.gemini(0, home=self.root))

    def test_opencode_both_layouts(self):
        for current in (True, False):
            path = self.root / f"{current}.db"
            db = sqlite3.connect(path)
            rows = [("a", "user", 0, "why"), ("b", "assistant", 10, "gravity"), ("c", "user", 40, "okay")]
            session = "session_v2" if current else "session"
            db.execute(f"create table {session} (id, directory, time_updated)")
            db.execute(f"insert into {session} values ('s', '/code/game', ?)", ((T + 40) * 1000,))
            if current:
                db.execute("create table session_message (id, session_id, type, seq, time_created, data)")
            else:
                db.execute("create table message (id, session_id, time_created, data)")
                db.execute("create table part (id, message_id, data)")
            for n, (key, role, second, text) in enumerate(rows):
                at = (T + second) * 1000
                if current:
                    data = {"text": text} if role == "user" else {"content": [{"type": "text", "text": text}]}
                    db.execute("insert into session_message values (?, 's', ?, ?, ?, ?)", (key, role, n, at, json.dumps(data)))
                else:
                    db.execute("insert into message values (?, 's', ?, ?)", (key, at, json.dumps({"role": role})))
                    db.execute("insert into part values (?, ?, ?)", (n, key, json.dumps({"type": "text", "text": text})))
            db.commit()
            db.close()
            self.check(readers.opencode(0, path=path))

    def test_cursor(self):
        user = self.root / "Cursor" / "User"
        for folder in ("globalStorage", "workspaceStorage/abc"):
            (user / folder).mkdir(parents=True)
        write(user / "workspaceStorage" / "abc" / "workspace.json", {"folder": "file:///code/game"})
        db = sqlite3.connect(user / "workspaceStorage" / "abc" / "state.vscdb")
        db.execute("create table ItemTable (key, value)")
        db.execute("insert into ItemTable values ('composer.composerData', ?)",
                   (json.dumps({"allComposers": [{"composerId": "chat"}]}),))
        db.commit()
        db.close()
        db = sqlite3.connect(user / "globalStorage" / "state.vscdb")
        db.execute("create table cursorDiskKV (key, value)")
        headers = [{"bubbleId": k} for k in "abc"]
        db.execute("insert into cursorDiskKV values ('composerData:chat', ?)",
                   (json.dumps({"createdAt": (T + 40) * 1000, "fullConversationHeadersOnly": headers}),))
        for key, kind, second, text in (("a", 1, 0, "why"), ("b", 2, 10, "gravity"), ("c", 1, 40, "okay")):
            db.execute("insert into cursorDiskKV values (?, ?)",
                       (f"bubbleId:chat:{key}", json.dumps({"type": kind, "text": text, "createdAt": iso(second)})))
        db.commit()
        db.close()
        self.check(readers.cursor(0, config=self.root))

    def test_hermes_leaves_out_its_own_notices(self):
        db = sqlite3.connect(self.root / "state.db")
        db.execute("create table sessions (id, cwd, git_repo_root)")
        db.execute("insert into sessions values ('s', '/code/game', null)")
        db.execute("create table messages (id integer primary key, session_id, role, content, timestamp, display_kind, _compressed_summary)")
        for role, second, text, shown in (("user", 0, "why", None), ("assistant", 10, "gravity", None),
                                          ("user", 20, "a job finished", "process_complete"),
                                          ("assistant", 30, "secret", "hidden"), ("user", 40, "okay", None)):
            db.execute("insert into messages (session_id, role, content, timestamp, display_kind, _compressed_summary) "
                       "values ('s', ?, ?, ?, ?, 0)", (role, text, T + second, shown))
        db.commit()
        db.close()
        self.check(readers.hermes(0, home=self.root))


if __name__ == "__main__":
    unittest.main()
