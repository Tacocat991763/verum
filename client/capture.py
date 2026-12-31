# SPDX-License-Identifier: AGPL-3.0-only
"""Record activity: front app category, input yes/no, mouse use.

This part is the same everywhere. What differs by system is in one module each,
which provides a Watcher (see kde.py).
"""
import json
import os
import signal
import sys
import time

IDLE_MS = 2000


def categorize(app, tool_apps):
    """"tool", "other" or "unknown". The app's name is not kept."""
    if not app:
        return "unknown"
    return "tool" if any(t.lower() in app.lower() for t in tool_apps) else "other"


def open_watcher(tool_apps, env=os.environ, platform=sys.platform):
    if platform == "win32":
        import windows
        return windows.Watcher(tool_apps)
    if platform == "darwin":
        import mac
        return mac.Watcher(tool_apps)
    if platform == "linux" and env.get("WAYLAND_DISPLAY") and "KDE" in env.get("XDG_CURRENT_DESKTOP", ""):
        import kde
        return kde.Watcher(tool_apps)
    raise SystemExit("On Linux, Verum can only record on KDE Plasma with Wayland so far.")


def record(activity_file, tool_apps, on_tick=lambda: None, seconds=None, watcher=None):
    """Append one line per stretch of unchanged state until interrupted."""
    def stop(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    watcher = watcher or open_watcher(tool_apps)
    print(f"Recording with {watcher.description}. Ctrl+C to stop.")

    segment, last_mouse, scrolled = None, 0.0, False
    started = next_sample = last_tick = time.time()

    def write(s):
        with open(activity_file, "a") as f:
            f.write(json.dumps(s) + "\n")

    try:
        while seconds is None or time.time() - started < seconds:
            moved, wheel = watcher.wait(0.2)
            if moved:
                last_mouse = time.time()
            scrolled = scrolled or wheel
            now = time.time()
            if now < next_sample:
                continue
            next_sample = now + 1
            active = watcher.active
            state = {"front": watcher.front, "scroll": scrolled, "active": active,
                     "typing": active and now - last_mouse > IDLE_MS / 1000}
            scrolled = False
            same = segment and all(segment[k] == v for k, v in state.items())
            if segment and (not same or now - segment["start"] >= 5):
                segment["end"] = now if now - segment["end"] < 5 else segment["end"]
                write(segment)
                segment = None
            if segment:
                segment["end"] = now
            else:
                segment = {"start": now, "end": now, **state}
            if now - last_tick >= 30:
                last_tick = now
                watcher.refresh()
                on_tick()
    except KeyboardInterrupt:
        pass
    finally:
        if segment:
            write(segment)
        watcher.close()
