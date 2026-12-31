# SPDX-License-Identifier: AGPL-3.0-only
"""Reader for Claude Code logs. Another tool needs its own reader yielding Exchange objects."""
import json
import re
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


def timestamp(record):
    return datetime.fromisoformat(record["timestamp"].replace("Z", "+00:00")).timestamp()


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


def recent_prompts(since, root=LOGS):
    """(time, folder, text) of each human prompt, including ones not yet followed up."""
    found = []
    for path in root.glob("*/*.jsonl"):
        if path.stat().st_mtime >= since:
            for r in read_records(path):
                if (r.get("type") == "user" and (r.get("origin") or {}).get("kind") == "human"
                        and not r.get("isMeta") and not r.get("isSidechain") and timestamp(r) >= since):
                    found.append((timestamp(r), r.get("cwd", "?"), text_of(r)))
    return sorted(found)


def all_exchanges(since, root=LOGS):
    seen, found = set(), []
    for path in sorted(root.glob("*/*.jsonl")):
        if path.stat().st_mtime >= since:
            found += [e for e in exchanges(read_records(path), seen) if e.next_at >= since]
    return sorted(found, key=lambda e: e.next_at)
