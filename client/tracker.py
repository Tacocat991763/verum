#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Verum recorder.  connect SERVER | record | timeline | submit --project NAME"""
import argparse
import html
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

import core
import logs

DATA = Path(os.environ.get("VERUM_DATA", Path.home() / ".local/share/verum"))
ACTIVITY, BLOCKS, SENT = DATA / "activity.jsonl", DATA / "blocks.jsonl", DATA / "sent.txt"
SUBMITTED = DATA / "submitted.txt"
SENT_HANDS = DATA / "sent_hands.txt"
DEFAULTS = {
    "server": "http://localhost:3000",
    "token": "",
    "tool_apps": ["claude", "code", "codium", "konsole", "kitty", "alacritty",
                  "ghostty", "jetbrains", "nvim", "zed", "cursor", "godot", "hermes", "opencode",
                  # Windows and macOS program names
                  "windowsterminal", "powershell", "pwsh", "cmd.exe", "terminal", "iterm", "warp",
                  "pycharm", "idea64", "webstorm", "clion", "rider", "devenv", "sublime"],
    "redact_words": [],
}


def config():
    path = DATA / "config.json"
    return {**DEFAULTS, **(json.loads(path.read_text()) if path.exists() else {})}


def lines(path):
    return list(logs.read_records(path)) if path.exists() else []


def post(settings, route, payload):
    url = settings["server"].rstrip("/") + route
    parts = urlsplit(url)
    if parts.scheme != "https" and parts.hostname not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("Refusing to send over unencrypted HTTP to another computer.")
    request = urllib.request.Request(url, json.dumps(payload).encode(), {
        "Content-Type": "application/json", "Authorization": f"Bearer {settings['token']}"})
    with urllib.request.urlopen(request, timeout=3600) as response:
        body = response.read()
    return json.loads(body) if body else {}  # "204 No Content" has no body


def project_label(cwd):
    """The folder's name, told apart from another folder that has the same one."""
    path = DATA / "projects.json"
    names = json.loads(path.read_text()) if path.exists() else {}
    root = core.project_root(cwd)
    if str(root) not in names:
        label, number = root.name, 2
        if label in names.values():
            label = f"{root.name} ({root.parent.name})"
        while label in names.values():
            label, number = f"{root.name} ({root.parent.name} {number})", number + 1
        names[str(root)] = label
        DATA.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(names, indent=2))
    return names[str(root)]


def credited(blocks):
    """Time already given to a block."""
    return [tuple(span) for b in blocks for span in b.get("attended", ())]


def new_block(exchange, segments, settings, taken):
    block = core.make_block(exchange, segments, settings["redact_words"], taken, project_label(exchange.cwd))
    taken.extend(credited([block]))
    return block


def save_new_blocks(settings, since, settle=10, measured_before=0.0):
    """Freeze blocks for exchanges recorded since `since`, then send their fingerprints.

    `settle` leaves time for the activity file to catch up. Exchanges that began
    before `measured_before` are only taken if the recorder saw them.
    """
    segments = lines(ACTIVITY)
    frozen = lines(BLOCKS)
    known, taken = {b["id"] for b in frozen}, credited(frozen)
    with open(BLOCKS, "a") as f:
        for e in logs.every_tool(since):
            if e.id not in known and e.replied_at >= since and e.next_at <= time.time() - settle:
                block = new_block(e, segments, settings, list(taken))
                if block["measured"] or e.replied_at >= measured_before:
                    taken.extend(credited([block]))
                    f.write(json.dumps(block) + "\n")
    if not settings["token"]:
        return
    sent = set(SENT.read_text().split()) if SENT.exists() else set()
    waiting = [fp for fp in map(core.fingerprint, lines(BLOCKS)) if fp not in sent]
    if waiting:
        try:
            for start in range(0, len(waiting), 500):
                post(settings, "/api/v1/ai/fingerprints", {"fingerprints": waiting[start:start + 500]})
        except (urllib.error.URLError, OSError) as error:
            print(f"Could not send fingerprints, will retry: {error}")
            return
        with open(SENT, "a") as f:
            f.write("".join(fp + "\n" for fp in waiting))


def all_blocks(settings, days):
    """Saved blocks, plus unrecorded history from the logs."""
    since = time.time() - days * 86400
    blocks = {b["id"]: b for b in lines(BLOCKS) if b["next_at"] >= since}
    segments = lines(ACTIVITY)
    taken = credited(lines(BLOCKS))
    for e in logs.every_tool(since):
        if e.id not in blocks:
            blocks[e.id] = new_block(e, segments, settings, taken)
    return sorted(blocks.values(), key=lambda b: b["next_at"])


def hands_on(segments, blocks, ai_spans):
    """(start, end, project) for work in a coding tool that no AI exchange covers.

    The project is a guess: that of the nearest exchange within half an hour.
    """
    for span in core.work_spans(segments):
        for start, end in core.subtract(span, ai_spans):
            if end - start < 5:
                continue
            near = min(blocks, key=lambda b: abs(b["next_at"] - end), default=None)
            yield start, end, near["project"] if near and abs(near["next_at"] - end) < 1800 else "unknown"


def unsent_hands(settings, days=7):
    """Hands-on stretches not uploaded yet, as (start, end, project)."""
    blocks, since = all_blocks(settings, days), time.time() - days * 86400
    segments = [s for s in lines(ACTIVITY) if s["end"] >= since]
    ai_spans = [span for b in blocks if b["measured"] for span in core.place(segments, b, core.count(b)[0])]
    done = set(SENT_HANDS.read_text().split()) if SENT_HANDS.exists() else set()
    return [(start, end, project) for start, end, project in hands_on(segments, blocks, ai_spans)
            if project != "unknown" and f"{start:.1f}:{end:.1f}" not in done]


def cards(blocks):
    """Copies of blocks with what the submit screen shows. The originals are what gets sent."""
    shown = []
    for b in blocks:
        seconds, why = core.count(b)
        shown.append({**b, "when": datetime.fromtimestamp(b["next_at"]).strftime("%a %d %b %H:%M"),
                      "minutes": round(seconds / 60, 1), "why": why})
    return shown


def timeline(settings, days):
    """Return (rows, counted seconds, exchanges left out because nothing was recorded)."""
    rows, spans, blocks, unrecorded = [], [], all_blocks(settings, days), 0
    since = time.time() - days * 86400
    segments = [s for s in lines(ACTIVITY) if s["end"] >= since]
    for b in blocks:
        if not b["measured"]:
            unrecorded += 1  # listing each one buries the real rows under zeros
            continue
        seconds, why = core.count(b)
        placed = core.place(segments, b, seconds)
        spans += placed
        seconds = sum(end - start for start, end in placed)
        cells = [datetime.fromtimestamp(b["next_at"]).strftime("%a %d %H:%M"), b["project"],
                 f"{seconds / 60:.1f}", why, b["text"]["next_prompt"][:60]]
        rows.append((b["next_at"], cells))
    ai_spans = list(spans)
    for start, end, project in hands_on(segments, blocks, ai_spans):
        spans.append((start, end))
        when = f"{datetime.fromtimestamp(start):%a %d %H:%M} to {datetime.fromtimestamp(end):%H:%M}"
        rows.append((end, [when, project, f"{(end - start) / 60:.1f}",
                           "Hands-on work (project is a guess).", ""]))
    rows = [cells for _, cells in sorted(rows, key=lambda r: r[0], reverse=True)]
    return rows, core.union_seconds(spans), unrecorded


def write_timeline(settings, days):
    rows, seconds, unrecorded = timeline(settings, days)
    table = "".join("<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in cells) + "</tr>" for cells in rows)
    left_out = (f"<p>{unrecorded} AI exchanges happened while Verum was not recording, "
                "so they count nothing and are not listed.</p>" if unrecorded else "")
    if not rows:
        left_out += f"<p>Nothing counted in the last {days} days. Start recording, then work as usual.</p>"
    page = DATA / "timeline.html"
    # Written aside and moved into place, so an open browser never reads half a page.
    draft = DATA / f"timeline.{os.getpid()}.{time.monotonic_ns()}.tmp"
    draft.write_text(
        '<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="30">'
        "<title>Your timeline</title><style>body{font-family:system-ui,sans-serif;margin:2em auto;"
        "max-width:60em;padding:0 1em;color:#10213f;background:#eef7ff}table{width:100%;border-collapse:collapse;"
        "background:#fff}td,th{border-bottom:1px solid #dbe6f5;padding:8px 10px;text-align:left;vertical-align:top}</style>"
        f"<h1>{int(seconds) // 3600}h {int(seconds) % 3600 // 60}m counted in the last {days} days</h1>"
        "<p>Provisional means no rating yet, so the number can go down. "
        f"This page stays on your computer.</p>{left_out}<table>"
        "<tr><th>When<th>Project<th>Minutes<th>Why<th>Your next prompt</tr>"
        + table + "</table>")
    draft.replace(page)
    return page, seconds, len(rows)


def git_summary(cwd, start, end):
    """Numbers only: commits and changed lines between two times."""
    try:
        out = subprocess.run(
            ["git", "-C", cwd, "log", f"--since=@{int(start)}", f"--until=@{int(end) + 3600}",
             "--numstat", "--format=commit"], capture_output=True, text=True, check=True).stdout
    except (subprocess.CalledProcessError, OSError):
        return None
    changes = [line.split("\t") for line in out.splitlines() if "\t" in line]
    return {"commits": out.splitlines().count("commit"),
            "added": sum(int(c[0]) for c in changes if c[0].isdigit()),
            "deleted": sum(int(c[1]) for c in changes if c[1].isdigit())}


KEPT = "The server keeps the text, encrypted, until an AI service has rated it: 7 days at most."


class Refused(Exception):
    pass


def connect(server):
    """Sign in through the browser and save the token on this computer."""
    import signin
    server = server.rstrip("/")
    parts = urlsplit(server)
    if parts.scheme != "https" and parts.hostname not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("Refusing to sign in over unencrypted HTTP to another computer.")
    token = signin.sign_in(server)
    DATA.mkdir(parents=True, exist_ok=True)
    path = DATA / "config.json"
    saved = json.loads(path.read_text()) if path.exists() else {}
    path.touch(mode=0o600)
    path.write_text(json.dumps({**saved, "server": server, "token": token}, indent=2))
    return path


def unsent():
    """Recorded blocks that have not been uploaded."""
    done = set(SUBMITTED.read_text().split()) if SUBMITTED.exists() else set()
    return [b for b in lines(BLOCKS) if b["id"] not in done]


def unsent_projects(settings):
    return sorted({b["project"] for b in unsent()} | {project for _, _, project in unsent_hands(settings)})


def leave_out(payload, drop):
    """The payload without the dropped blocks, and without their messages anywhere else."""
    drop = set(drop)
    gone = {m[:2000] for b in payload["blocks"] if b["id"] in drop
            for m in (b["text"]["prompt"], b["text"]["reply"], b["text"]["next_prompt"]) if m}

    def scrub(message):
        return core.left_out(message) if message[:2000] in gone else message

    blocks = []
    for b in payload["blocks"]:
        if b["id"] in drop:
            continue
        text = {k: scrub(b["text"][k]) for k in ("prompt", "reply", "next_prompt")}
        # A history entry is cut to 2000 characters, so it is compared that way.
        text["history"] = [[scrub(p), scrub(r)] for p, r in b["text"]["history"]]
        blocks.append({**b, "text": text})
    return {**payload, "blocks": blocks}


def prepare(project, repo="", drop=(), settings=None):
    """Everything an upload of `project` would send, or None when there is nothing new."""
    blocks = [b for b in unsent() if b["project"] == project]
    spans = [[round(a, 1), round(b, 1)] for a, b, name in unsent_hands(settings or config()) if name == project]
    if not blocks and not spans:
        return None
    payload = {
        "project": project,
        "repo": repo,
        "git": git_summary(blocks[0]["cwd"], blocks[0]["replied_at"], blocks[-1]["next_at"]) if blocks else None,
        "blocks": [{k: b[k] for k in (*core.METRICS, "text", "attended") if k in b} for b in blocks],
        "hands_on": spans,  # times only, no text
    }
    return leave_out(payload, drop)


def upload(settings, payload, on_block=lambda number, result: None):
    """Send one block at a time, to stay under the size limit. Returns (seconds, flagged)."""
    total, flagged = 0.0, 0
    # The server refuses a block it has no fingerprint for, so send them first.
    prints = [core.fingerprint(b) for b in payload["blocks"]]
    try:
        for start in range(0, len(prints), 500):
            post(settings, "/api/v1/ai/fingerprints", {"fingerprints": prints[start:start + 500]})
    except (urllib.error.URLError, OSError) as error:
        raise Refused(f"Could not reach the server, so nothing was uploaded: {error}") from error
    for number, block in enumerate(payload["blocks"], 1):
        try:
            result = post(settings, "/api/v1/ai/blocks",
                          {**{k: payload[k] for k in ("project", "repo", "git")}, "block": block})
        except urllib.error.HTTPError as error:
            raise Refused(f"The server refused block {number} ({error.code}): {error.read().decode()}\n"
                          "Earlier blocks are saved. Submit again for the rest.") from error
        with open(SUBMITTED, "a") as f:
            f.write(block["id"] + "\n")
        total += result["seconds"]
        flagged += bool(result["flags"])
        on_block(number, result)
    spans = payload.get("hands_on", [])
    for start in range(0, len(spans), 500):
        batch = spans[start:start + 500]
        try:
            post(settings, "/api/v1/ai/spans", {"project": payload["project"], "spans": batch})
        except urllib.error.HTTPError as error:
            if error.code == 404:  # a server from before hands-on time; it stays unsent
                return total, flagged
            raise Refused(f"The server refused the hands-on time ({error.code}): {error.read().decode()}") from error
        with open(SENT_HANDS, "a") as f:
            f.write("".join(f"{a:.1f}:{b:.1f}\n" for a, b in batch))
        total += sum(b - a for a, b in batch)
    return total, flagged


def submit(settings, args):
    payload = prepare(args.project, args.repo, args.drop)
    if not payload:
        sys.exit("Nothing new for that project. Only time captured by `record` can be submitted.")
    preview = DATA / "preview.json"
    preview.write_text(json.dumps(payload, indent=2))
    preview.chmod(0o600)
    count = len(payload["blocks"])
    hands = sum(b - a for a, b in payload["hands_on"])
    print(f"Plus {hands / 60:.1f} min of hands-on time (start and end times only).")
    print(f"{count} blocks. EVERYTHING that will be sent is in:\n  {preview}")
    print(f"Destination: {settings['server']}")
    print(KEPT)
    print("The filter misses some things, such as names in ordinary sentences. Read the file.")
    print("To leave a block out, run again with --drop BLOCK_ID.")
    if input('Type "yes" to upload: ').strip() != "yes":
        sys.exit("Nothing was sent.")
    try:
        total, flagged = upload(settings, payload, lambda number, result: print(
            f"  {number}/{count}: {result['verdict']}, {result['seconds'] / 60:.1f} min"))
    except Refused as error:
        sys.exit(str(error))
    print(f"Done: {total / 60:.1f} minutes, {flagged} blocks flagged.")


def lock_recorder(lock):
    """Raises OSError when another recorder already holds the lock."""
    if os.name == "nt":
        import msvcrt
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    c = sub.add_parser("connect", help="sign in with Hack Club in your browser")
    c.add_argument("server", nargs="?", default="https://verum.screaminbanana.hackclub.app")
    sub.add_parser("record", help="record activity until Ctrl+C")
    sub.add_parser("timeline", help="write the local timeline page").add_argument("--days", type=int, default=7)
    s = sub.add_parser("submit", help="preview, then upload one project")
    s.add_argument("--project", required=True)
    s.add_argument("--repo", default="", help="link to the public repository")
    s.add_argument("--drop", action="append", default=[], metavar="BLOCK_ID")
    args = parser.parse_args()

    os.umask(0o077)  # activity and text files are readable only by you
    DATA.mkdir(parents=True, exist_ok=True)
    settings = config()
    if args.command == "connect":
        try:
            print(f"Saved in {connect(args.server)}")
        except (ValueError, OSError) as error:
            sys.exit(f"Not connected: {error}")
    elif args.command == "timeline":
        page, seconds, count = write_timeline(settings, args.days)
        print(f"{count} blocks, {seconds / 60:.1f} counted minutes. Open {page}")
    elif args.command == "submit":
        submit(settings, args)
    else:
        import capture
        # Two recorders would write over each other and unload each other's KWin script.
        lock = open(DATA / "record.lock", "w")
        try:
            lock_recorder(lock)
        except OSError:
            sys.exit("Verum is already recording. Stop the other recorder first.")
        started = time.time()

        def tick(settle=10):
            save_new_blocks(settings, started, settle)
            write_timeline(settings, 7)

        # Pick up what an earlier run saw but did not save before it stopped.
        save_new_blocks(settings, started - 86400, measured_before=started)

        try:
            capture.record(ACTIVITY, settings["tool_apps"], tick)
        finally:
            tick(settle=0)


if __name__ == "__main__":
    main()
