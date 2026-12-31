# SPDX-License-Identifier: AGPL-3.0-only
"""Turn exchanges and activity into blocks, count them and fingerprint them."""
import hashlib
import re
import subprocess
from functools import lru_cache
from pathlib import Path

from pii import redact

READ_WPM = 100  # deliberately slow, so careful readers are not punished
TYPE_WPM = 20
MAX_RESPOND_SECONDS = 600
THINKING_GAP_SECONDS = 30  # a pause this short, without leaving the tool, is still work
METRICS = ("id", "project", "replied_at", "next_at", "reply_words", "next_words",
           "measured", "tool_s", "typing_s", "scrolled", "text_hash")


def digest(parts):
    """Hash of strings. app/models/ai_block.rb does the same, so keep them in step."""
    return hashlib.sha256("\0".join(parts).encode()).hexdigest()


LEFT_OUT = re.compile(r"\[left out:([0-9a-f]{64})\]")


def message_digest(message):
    """A left-out message carries the hash of what it replaced, so the block still verifies."""
    marker = LEFT_OUT.fullmatch(message)
    return marker[1] if marker else digest([message])


def left_out(message):
    return f"[left out:{message_digest(message)}]"


def text_digest(text):
    history = [part for pair in text["history"] for part in pair]
    return digest([message_digest(m) for m in (*history, text["prompt"], text["reply"], text["next_prompt"])])


def project_name(cwd):
    return project_root(cwd).name


@lru_cache(maxsize=256)
def project_root(cwd):
    """The repository's folder, so its sub-folders and worktrees are one project."""
    try:
        common = Path(subprocess.run(
            ["git", "-C", cwd, "rev-parse", "--path-format=absolute", "--git-common-dir"],
            capture_output=True, text=True, check=True).stdout.strip())
    except (subprocess.CalledProcessError, OSError):
        return Path(cwd)
    return common.parent if common.name == ".git" else Path(cwd)


def measure(segments, start, end, taken=()):
    """Summarise recorded activity between two times.

    `taken` is time already credited to another exchange. With several AI chats
    open, each moment goes to the one you answered first, and only once.
    """
    covered = sum(max(0.0, min(end, s["end"]) - max(start, s["start"])) for s in segments)
    typing, scrolled = 0.0, False
    free = list(subtract((start, end), taken)) if end > start else []
    for s in segments:
        if s["front"] != "tool":
            continue
        for a, b in free:
            overlap = min(b, s["end"]) - max(a, s["start"])
            if overlap > 0:
                typing += overlap if s["typing"] else 0
                scrolled = scrolled or s["scroll"]
    # A tool in front is not enough: there must be signs of you, or AFK time counts.
    spans = [[round(float(a), 1), round(float(b), 1)]
             for attended_from, attended_to in attended(segments, start, end)
             for a, b in subtract((attended_from, attended_to), taken)]
    spans = [s for s in spans if s[1] > s[0]]
    measured = end > start and covered >= 0.8 * (end - start)
    return {"measured": measured, "tool_s": round(float(sum(b - a for a, b in spans)), 1),
            "typing_s": round(float(typing), 1), "scrolled": scrolled, "attended": spans}


def make_block(exchange, segments, extra_words=(), taken=(), project=None):
    def clean(text):
        return redact(text, extra_words)[0]

    text = {
        "history": [[clean(p)[:2000], clean(r)[:2000]] for p, r in exchange.history],
        "prompt": clean(exchange.prompt),
        "reply": clean(exchange.reply),
        "next_prompt": clean(exchange.next_prompt),
    }
    return {
        "id": exchange.id,
        "project": clean(project or project_name(exchange.cwd)),
        "cwd": exchange.cwd,  # stays on this computer
        "replied_at": round(float(exchange.replied_at), 1),
        "next_at": round(float(exchange.next_at), 1),
        "reply_words": len(exchange.reply.split()),
        "next_words": len(exchange.next_prompt.split()),
        **measure(segments, exchange.replied_at, exchange.next_at, taken),
        "text": text,
        "text_hash": text_digest(text),
    }


def canonical(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    return f"{value:.1f}" if isinstance(value, float) else str(value)


def fingerprint(block):
    return digest([canonical(block[k]) for k in METRICS])


def count(block, verdict="unrated"):
    """Return (seconds, explanation). The AI supplies only the verdict, never the time."""
    gap = max(0.0, block["next_at"] - block["replied_at"])
    read_cap = block["reply_words"] / READ_WPM * 60
    if not block["measured"]:
        write = min(block["next_words"] / TYPE_WPM * 60, MAX_RESPOND_SECONDS)
        return 0.0, f"Not recorded. At most {min(gap, read_cap + write) / 60:.1f} min could count."
    tool = min(max(block["tool_s"], 0), gap)
    typing = min(max(block["typing_s"], 0), tool)
    respond = min(typing, MAX_RESPOND_SECONDS)
    # tool_s only holds time with signs of you, so it needs no further proof of reading.
    read = min(tool - typing, read_cap)
    if verdict == "not_engaged":
        return respond, "AI: reply does not show engagement, so only replying counts."
    why = "Reading and replying."
    if verdict in ("unrated", "unsure"):
        why += " Provisional." if verdict == "unrated" else " AI was unsure."
    return read + respond, why


def work_spans(segments):
    """Stretches of hands-on activity in a coding tool, with or without an AI."""
    spans, left = [], True
    for s in sorted(segments, key=lambda s: s["start"]):
        if s["front"] == "other":
            left = True
        elif s["front"] == "tool" and s.get("active", s["typing"] or s["scroll"]):
            if not left and s["start"] - spans[-1][1] <= THINKING_GAP_SECONDS:
                spans[-1][1] = s["end"]
            else:
                spans.append([s["start"], s["end"]])
            left = False
    return [tuple(span) for span in spans]


def attended(segments, start, end):
    """The hands-on stretches that fall between two times."""
    return [(max(a, start), min(b, end)) for a, b in work_spans(segments) if a < end and b > start]


def place(segments, block, seconds):
    """Put a block's counted seconds on real attended moments, latest first."""
    spans = []
    for a, b in reversed(attended(segments, block["replied_at"], block["next_at"])):
        if seconds <= 0:
            break
        a = max(a, b - seconds)
        seconds -= b - a
        spans.append((a, b))
    return spans


def subtract(span, taken):
    """The parts of span not covered by any span in taken."""
    start, end = span
    for a, b in sorted(taken):
        if b <= start or a >= end:
            continue
        if a > start:
            yield start, a
        start = max(start, b)
    if start < end:
        yield start, end


def union_seconds(spans):
    """Total length of (start, end) spans, so parallel sessions count once."""
    total, covered_to = 0.0, float("-inf")
    for start, end in sorted(spans):
        total += max(0.0, end - max(start, covered_to))
        covered_to = max(covered_to, end)
    return total
