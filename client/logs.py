# SPDX-License-Identifier: AGPL-3.0-only
"""The Exchange every reader yields, and the reader for Claude Code. Others are in readers.py."""
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

LOGS = Path.home() / ".claude" / "projects"
REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)


@dataclass
class Exchange:
    """A prompt, the reply to it, and the prompt sent next."""
    id: str
    cwd: str
    replied_at: float
    next_at: float
    prompt: str
    reply: str
    next_prompt: str
    history: list  # earlier (prompt, reply) pairs from the same session


def text_of(record):
    content = (record.get("message") or {}).get("content")
    if isinstance(content, str):
        parts = [content]
    else:
        parts = [b.get("text", "") for b in content or [] if b.get("type") == "text"]
    return REMINDER.sub("", "\n".join(parts)).strip()


def seconds(when):
    """An ISO 8601 time, or milliseconds since 1970, as seconds since 1970."""
    if isinstance(when, (int, float)):
        return when / 1000
    return datetime.fromisoformat(when.replace("Z", "+00:00")).timestamp()


def timestamp(record):
    return seconds(record["timestamp"])


def pair(turns, cwd):
    """Exchanges from one conversation's (role, id, time, text) turns, in order.

    An exchange ends at the person's next message, so its id is that message's.
    """
    prompt, reply, replied_at, history, asked_in = "", [], None, [], cwd
    for role, key, at, text, *where in turns:
        if role == "assistant":
            reply.append(text)
            replied_at = at
        elif role == "user":
            said = "\n".join(t for t in reply if t)
            if replied_at is not None:
                yield Exchange(key, asked_in, replied_at, at, prompt, said, text, history[-3:])
                history.append((prompt, said))
            prompt, reply, replied_at = text, [], None
            asked_in = where[0] if where else cwd  # a chat can change folders


def exchanges(records, seen):
    """`seen` skips history that is copied between log files."""
    prompt, reply, replied_at, history = "", [], None, []
    for r in records:
        if r.get("isSidechain") or r.get("type") not in ("user", "assistant"):
            continue
        new = r.get("uuid") not in seen
        seen.add(r.get("uuid"))
        if r["type"] == "assistant":
            reply.append(text_of(r))
            replied_at = timestamp(r)
        elif (r.get("origin") or {}).get("kind") == "human" and not r.get("isMeta"):
            said = "\n".join(t for t in reply if t)
            if new and replied_at is not None:
                yield Exchange(r["uuid"], r.get("cwd", "?"), replied_at, timestamp(r),
                               prompt, said, text_of(r), history[-3:])
            if replied_at is not None:
                history.append((prompt, said))
            prompt, reply, replied_at = text_of(r), [], None


def read_records(path):
    with open(path, errors="replace") as f:
        for line in f:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue  # a line still being written


def all_exchanges(since, root=LOGS):
    seen, found = set(), []
    for path in sorted(root.glob("*/*.jsonl")):
        if path.stat().st_mtime >= since:
            found += [e for e in exchanges(read_records(path), seen) if e.next_at >= since]
    return sorted(found, key=lambda e: e.next_at)


def every_tool(since):
    """Exchanges from all the tools. One that cannot be read does not stop the rest."""
    import readers

    found = all_exchanges(since)
    for read in readers.READERS:
        try:
            found += [e for e in read(since) if e.next_at >= since]
        except Exception as error:  # a tool changed its format: say so and carry on
            print(f"Could not read {read.__name__} logs: {type(error).__name__}: {error}", file=sys.stderr)
    return sorted(found, key=lambda e: e.next_at)
