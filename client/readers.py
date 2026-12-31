# SPDX-License-Identifier: AGPL-3.0-only
"""Log readers for AI tools other than Claude Code (that one is in logs.py).

Each turns a tool's own log into logs.Exchange objects. Nothing is changed or
written: databases are opened read-only. docs/ai-logs.md says which of these have
been tried on a real log.
"""
import json
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from urllib.parse import unquote, urlsplit
from urllib.request import url2pathname

from logs import pair, seconds


def app_data(env=os.environ, platform=sys.platform, home=None):
    """Where desktop apps such as VS Code and Cursor keep their settings."""
    home = home or Path.home()
    if platform == "win32":
        return Path(env.get("APPDATA") or home / "AppData" / "Roaming")
    if platform == "darwin":
        return home / "Library" / "Application Support"
    return Path(env.get("XDG_CONFIG_HOME") or home / ".config")


def lines(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue  # a line still being written


def recent(paths, since):
    return sorted(p for p in paths if p.stat().st_mtime >= since)


def joined(content):
    """Text from a string, or from a list of parts that carry text."""
    if isinstance(content, str):
        return content
    return "\n".join(p["text"] for p in content or [] if isinstance(p, dict) and isinstance(p.get("text"), str)
                     and str(p.get("type", "text")).lower() in ("text", "input_text", "output_text"))


def database(path):
    return closing(sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=ro", uri=True, timeout=5))


# ---- GitHub Copilot in VS Code ----

def replay(path):
    """VS Code saves a chat as a snapshot followed by changes to it."""
    state = None
    for change in lines(path):
        kind, keys, value = change.get("kind"), change.get("k") or [], change.get("v")
        if kind == 0:
            state = value
            continue
        target = state
        for key in keys[:-1]:
            target = target[key]
        if kind == 1:
            target[keys[-1]] = value
        elif kind == 2:  # add to a list, after cutting it at "i" when given
            items = target[keys[-1]] if isinstance(target, list) else target.setdefault(keys[-1], [])
            if "i" in change:
                del items[change["i"]:]
            items.extend(value or [])
        elif kind == 3:
            target.pop(keys[-1], None)
    return state


def copilot(since, config=None):
    found = []
    for editor in ("Code", "Code - Insiders", "Code - OSS", "VSCodium"):
        storage = (config or app_data()) / editor / "User" / "workspaceStorage"
        for path in recent(storage.glob("*/chatSessions/*.json*"), since):
            chat = replay(path) if path.suffix == ".jsonl" else json.loads(path.read_text(encoding="utf-8"))
            workspace = path.parent.parent / "workspace.json"
            folder = json.loads(workspace.read_text()).get("folder", "") if workspace.exists() else ""
            cwd = url2pathname(unquote(urlsplit(folder).path)) or "?"
            turns = []
            for request in (chat or {}).get("requests", []):
                asked = request.get("timestamp")
                done = (request.get("modelState") or {}).get("completedAt")
                if not asked:
                    continue
                turns.append(("user", f"copilot:{request.get('requestId')}", asked / 1000,
                              (request.get("message") or {}).get("text", "")))
                # Prose parts have no "kind"; thinking and tool calls do.
                said = "".join(p["value"] for p in request.get("response") or []
                               if not p.get("kind") and isinstance(p.get("value"), str))
                if done:
                    turns.append(("assistant", None, done / 1000, said))
            found += pair(turns, cwd)
    return found


# ---- Codex ----

def codex_turns(records):
    cwd, turns = "?", []
    for number, record in enumerate(records):
        payload = record.get("payload") or {}
        if record.get("type") in ("session_meta", "turn_context"):
            cwd = payload.get("cwd") or cwd
        if record.get("type") != "event_msg":
            continue
        kind, role, text = payload.get("type"), None, ""
        if kind in ("user_message", "agent_message"):  # older layout
            role, text = "user" if kind == "user_message" else "assistant", payload.get("message", "")
        elif kind == "item_completed":  # newer layout
            item = payload.get("item") or {}
            role = {"UserMessage": "user", "AgentMessage": "assistant"}.get(item.get("type"))
            text = joined(item.get("content"))
        if role:
            turns.append((role, number, seconds(record["timestamp"]), text))
    return cwd, turns


def codex(since, home=None):
    root = Path(home or os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    found = []
    for path in recent(root.glob("sessions/**/rollout-*.jsonl"), since):
        cwd, turns = codex_turns(lines(path))
        found += pair([(role, f"codex:{path.stem}:{n}", at, text) for role, n, at, text in turns], cwd)
    return found


# ---- Gemini CLI ----

def gemini_messages(path):
    """Messages in order, after the rewinds and edits recorded between them."""
    if path.suffix == ".json":
        return json.loads(path.read_text(encoding="utf-8")).get("messages", [])
    messages = {}
    for record in lines(path):
        if "$rewindTo" in record:
            ids = list(messages)
            keep = ids.index(record["$rewindTo"]) if record["$rewindTo"] in ids else 0
            messages = {i: messages[i] for i in ids[:keep]}
        elif "$patch" in record:
            patch = record["$patch"]
            for change in [patch, *patch.get("updates", [])]:
                if change.get("id") in messages:
                    messages[change["id"]] = {**messages[change["id"]], **change}
            for gone in patch.get("removeIds", []):
                messages.pop(gone, None)
        elif "$set" in record:
            if isinstance(record["$set"].get("messages"), list):
                messages = {m["id"]: m for m in record["$set"]["messages"]}
        elif "id" in record:
            messages[record["id"]] = record
    return list(messages.values())


def gemini_folder(project, root):
    marker = project / ".project_root"
    if marker.exists():
        return marker.read_text().strip()
    registry = root / "projects.json"
    if registry.exists():
        for folder, short in json.loads(registry.read_text()).get("projects", {}).items():
            if short == project.name:
                return folder
    return "?"


def gemini(since, home=None):
    root = Path(home or Path.home() / ".gemini")
    found = []
    for path in recent(root.glob("tmp/*/chats/session-*.json*"), since):
        turns = [("user" if m["type"] == "user" else "assistant", f"gemini:{m['id']}",
                  seconds(m["timestamp"]), joined(m.get("content")))
                 for m in gemini_messages(path) if m.get("type") in ("user", "gemini")]
        found += pair(turns, gemini_folder(path.parent.parent, root))
    return found


# ---- OpenCode ----

def opencode(since, path=None):
    data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "opencode"
    path = Path(path or os.environ.get("OPENCODE_DB") or data / "opencode.db")
    if not path.exists():
        return []
    sessions = {}  # (session, folder) -> turns
    with database(path) as db:
        tables = {name for (name,) in db.execute("select name from sqlite_master where type = 'table'")}
        if "session_message" in tables:  # current layout
            for session, folder, key, kind, created, data in db.execute(
                    "select s.id, s.directory, m.id, m.type, m.time_created, m.data from session_message m "
                    "join session_v2 s on s.id = m.session_id where s.time_updated >= ? order by s.id, m.seq",
                    (since * 1000,)):
                data = json.loads(data)
                if kind == "user":
                    turn = ("user", key, created / 1000, data.get("text", ""))
                elif kind == "assistant":
                    done = (data.get("time") or {}).get("completed") or created
                    turn = ("assistant", key, done / 1000, joined(data.get("content")))
                else:
                    continue
                sessions.setdefault((session, folder), []).append(turn)
        if {"message", "part"} <= tables:  # layout before that
            parts = {}
            for message, data in db.execute("select message_id, data from part order by id"):
                data = json.loads(data)
                if data.get("type") == "text" and not data.get("synthetic"):
                    parts.setdefault(message, []).append(data.get("text", ""))
            for session, folder, key, created, data in db.execute(
                    "select s.id, s.directory, m.id, m.time_created, m.data from message m "
                    "join session s on s.id = m.session_id where s.time_updated >= ? order by s.id, m.time_created",
                    (since * 1000,)):
                data = json.loads(data)
                done = (data.get("time") or {}).get("completed") or created
                at = created if data.get("role") == "user" else done
                sessions.setdefault((session, folder), []).append(
                    (data.get("role"), key, at / 1000, "\n".join(parts.get(key, []))))
    return [e for (_, folder), turns in sessions.items()
            for e in pair([(r, f"opencode:{k}", at, text) for r, k, at, text in turns], folder or "?")]


# ---- Cursor (layout from third-party descriptions, not from Cursor) ----

def cursor_folders(user):
    """Which folder each chat belongs to, from the per-workspace databases."""
    folders = {}
    for workspace in user.glob("workspaceStorage/*"):
        meta, db_path = workspace / "workspace.json", workspace / "state.vscdb"
        if not (meta.exists() and db_path.exists()):
            continue
        folder = url2pathname(unquote(urlsplit(json.loads(meta.read_text()).get("folder", "")).path))
        with database(db_path) as db:
            row = db.execute("select value from ItemTable where key = 'composer.composerData'").fetchone()
        for chat in json.loads(row[0]).get("allComposers", []) if row else []:
            folders[chat.get("composerId")] = folder
    return folders


def cursor(since, config=None):
    user = (config or app_data()) / "Cursor" / "User"
    path = user / "globalStorage" / "state.vscdb"
    if not path.exists() or path.stat().st_mtime < since:
        return []
    folders, found = cursor_folders(user), []
    with database(path) as db:
        for key, value in db.execute("select key, value from cursorDiskKV where key like 'composerData:%'"):
            chat = json.loads(value or "null") or {}
            chat_id, turns = key.split(":", 1)[1], []
            if (chat.get("lastUpdatedAt") or chat.get("createdAt") or 0) / 1000 < since:
                continue
            for header in chat.get("fullConversationHeadersOnly", []):
                row = db.execute("select value from cursorDiskKV where key = ?",
                                 (f"bubbleId:{chat_id}:{header['bubbleId']}",)).fetchone()
                bubble = json.loads(row[0]) if row and row[0] else {}
                if bubble.get("createdAt") and bubble.get("type") in (1, 2):  # no time, nothing to count
                    turns.append(("user" if bubble["type"] == 1 else "assistant", f"cursor:{header['bubbleId']}",
                                  seconds(bubble["createdAt"]), bubble.get("text", "")))
            found += pair(turns, folders.get(chat_id, "?"))
    return found


# ---- Hermes ----

def hermes(since, home=None):
    path = Path(home or os.environ.get("HERMES_HOME") or Path.home() / ".hermes") / "state.db"
    if not path.exists():
        return []
    sessions = {}
    with database(path) as db:
        for session, folder, key, role, content, at, shown, summary in db.execute(
                "select s.id, coalesce(s.git_repo_root, s.cwd), m.id, m.role, m.content, m.timestamp, "
                "m.display_kind, m._compressed_summary from messages m join sessions s on s.id = m.session_id "
                "where m.role in ('user', 'assistant') and s.id in "
                "(select session_id from messages where timestamp >= ?) order by m.timestamp, m.id", (since,)):
            # Notices the agent writes to itself are stored as user messages.
            if summary or (role == "user" and shown not in (None, "steer")) or shown in ("hidden", "failed_turn"):
                continue
            if content and content.startswith("["):
                try:
                    content = joined(json.loads(content))
                except (json.JSONDecodeError, TypeError):
                    pass
            # When Hermes shortens a long chat it saves some messages again; keep one.
            sessions.setdefault((session, folder), {}).setdefault((role, at), (role, f"hermes:{key}", at, content or ""))
    return [e for (_, folder), turns in sessions.items() for e in pair(turns.values(), folder or "?")]


READERS = (copilot, codex, gemini, opencode, cursor, hermes)
