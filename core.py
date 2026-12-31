# SPDX-License-Identifier: AGPL-3.0-only
"""Turn exchanges and activity into blocks, count them and fingerprint them."""
import hashlib
import json
import re
from pathlib import Path

from pii import redact

READ_WPM = 100  # deliberately slow, so careful readers are not punished
TYPE_WPM = 20
SHORT_REPLY_WORDS = 150  # fits on screen, so no scrolling is expected
MAX_RESPOND_SECONDS = 600
THINKING_GAP_SECONDS = 30  # a pause this short, without leaving the tool, is still work
WORKING = ("tool", "research")  # "research" is a browser page that matched the project
BROWSERS = ("firefox", "librewolf", "chrom", "brave", "vivaldi", "opera", "msedge", "microsoft-edge",
            "safari", "zen")
STOPWORDS = set("""
about after again all also and any are back because been before but can cant code could did does doing done dont file
files find for from get going good got had has have help here home how into its just know let lets like look made
main make more most much need new not now off okay one only other our out over page please project really right run
same say see should show some start still stuff such sure take test than thank thanks that the them then there these
they thing think this time try two use user using very want was way well were what when where which while who why
will with work working would yeah yes you your desktop documents downloads browser firefox mozilla chrome chromium
google search youtube reddit
""".split())
METRICS = ("id", "project", "replied_at", "next_at", "reply_words", "next_words",
           "measured", "tool_s", "typing_s", "scrolled", "text_hash")


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def keywords(prompts, limit=200):
    """(folder names, recent words) that mark a browser page as part of the work.

    prompts is (time, folder, text), oldest first.
    """
    def useful(text):
        return [w for w in re.split(r"[^a-z0-9]+", text.lower())
                if len(w) >= 3 and not w.isdigit() and w not in STOPWORDS]

    names, words = set(), {}
    for _, folder, text in reversed(prompts):
        names.update(useful(Path(folder).name))
        for word in useful(redact(text)[0]):
            if len(words) < limit:
                words[word] = True
    return sorted(names), sorted(words)


def categorize(app, title, tool_apps, keywords):
    """"tool", "research", "other" or "unknown" for a front window. The same on every system.

    A browser page is research if its title has a project folder name, or two recent words.
    """
    app, title = app.lower(), title.lower()
    if not app:
        return "unknown"
    if any(t.lower() in app for t in tool_apps):
        return "tool"
    if any(b in app for b in BROWSERS) and "private browsing" not in title and "incognito" not in title:
        names, words = keywords
        found = set(re.split(r"[^a-z0-9]+", title))
        if found & set(names) or len(found & set(words)) >= 2:
            return "research"
    return "other"


def measure(segments, start, end):
    """Summarise recorded activity between two times."""
    covered = typing = 0.0
    scrolled = False
    for s in segments:
        overlap = min(end, s["end"]) - max(start, s["start"])
        if overlap <= 0:
            continue
        covered += overlap
        if s["front"] == "tool":  # scrolling a research page says nothing about the reply
            typing += overlap if s["typing"] else 0
            scrolled = scrolled or s["scroll"]
    # A tool in front is not enough: there must be signs of you, or AFK time counts.
    tool = sum(b - a for a, b in attended(segments, start, end))
    measured = end > start and covered >= 0.8 * (end - start)
    return {"measured": measured, "tool_s": round(tool, 1),
            "typing_s": round(typing, 1), "scrolled": scrolled}


def make_block(exchange, segments, extra_words=()):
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
        "project": clean(Path(exchange.cwd).name),
        "cwd": exchange.cwd,  # stays on this computer
        "replied_at": round(exchange.replied_at, 1),
        "next_at": round(exchange.next_at, 1),
        "reply_words": len(exchange.reply.split()),
        "next_words": len(exchange.next_prompt.split()),
        **measure(segments, exchange.replied_at, exchange.next_at),
        "text": text,
        "text_hash": digest(text),
    }


def fingerprint(block):
    return digest({k: block[k] for k in METRICS})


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
    evidence = block["scrolled"] or block["reply_words"] <= SHORT_REPLY_WORDS
    read = min(tool - typing, read_cap) if evidence else 0.0
    if verdict == "not_engaged":
        return respond, "AI: reply does not show engagement, so only replying counts."
    why = "Reading and replying." if evidence else "Long reply, no scrolling, so only replying counts."
    if verdict in ("unrated", "unsure"):
        why += " Provisional." if verdict == "unrated" else " AI was unsure."
    return read + respond, why


def work_spans(segments):
    """Stretches of hands-on activity in a coding tool, with or without an AI."""
    spans, left = [], True
    for s in sorted(segments, key=lambda s: s["start"]):
        if s["front"] == "other":
            left = True
        elif s["front"] in WORKING and s.get("active", s["typing"] or s["scroll"]):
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
