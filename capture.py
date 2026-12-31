# SPDX-License-Identifier: AGPL-3.0-only
"""Record activity on KDE Wayland: front app category, input yes/no, mouse use.

No keyboard device is opened. The front window's app and title are held in memory
just long enough for core.categorize to sort them, and are never saved.
"""
import json
import os
import select
import signal
import socket
import struct
import subprocess
import tempfile
import time
from pathlib import Path

import core

IDLE_MS = 2000
INTERFACE = "dev.tracker.Front"
SCRIPT_NAME = "tracker-front"


def wire_string(text):
    data = text.encode() + b"\0"
    return struct.pack("=I", len(data)) + data + b"\0" * (-len(data) % 4)


class IdleWatcher:
    """Minimal Wayland client for ext-idle-notify-v1. It only learns active or idle."""

    def __init__(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.connect(os.path.join(os.environ["XDG_RUNTIME_DIR"], os.environ["WAYLAND_DISPLAY"]))
        self.buffer, self.active = b"", True
        self.globals, self.synced, self.notification = {}, False, None
        self.send(1, 1, struct.pack("=I", 2))  # wl_display.get_registry -> 2
        self.send(1, 0, struct.pack("=I", 3))  # wl_display.sync -> 3
        while not self.synced:
            self.read()
        seat, _ = self.globals["wl_seat"]
        notifier, version = self.globals["ext_idle_notifier_v1"]
        version = min(version, 2)
        self.bind(seat, "wl_seat", 1, 4)
        self.bind(notifier, "ext_idle_notifier_v1", version, 5)
        # Version 2 ignores "keep awake" requests from video players.
        self.send(5, 2 if version >= 2 else 1, struct.pack("=III", 6, IDLE_MS, 4))
        self.notification = 6

    def send(self, obj, opcode, args):
        self.sock.sendall(struct.pack("=II", obj, (8 + len(args)) << 16 | opcode) + args)

    def bind(self, name, interface, version, new_id):
        self.send(2, 0, struct.pack("=I", name) + wire_string(interface) + struct.pack("=II", version, new_id))

    def read(self):
        data = self.sock.recv(4096)
        if not data:
            raise ConnectionError("Wayland connection closed")
        self.buffer += data
        while len(self.buffer) >= 8:
            obj, word = struct.unpack_from("=II", self.buffer)
            size, opcode = word >> 16, word & 0xFFFF
            if len(self.buffer) < size:
                return
            body, self.buffer = self.buffer[8:size], self.buffer[size:]
            if obj == 2 and opcode == 0:
                name, length = struct.unpack_from("=II", body)
                interface = body[8:8 + length - 1].decode()
                version = struct.unpack_from("=I", body, 8 + (length + 3) // 4 * 4)[0]
                self.globals[interface] = (name, version)
            elif obj == 3:
                self.synced = True
            elif obj == 1 and opcode == 0:
                raise ConnectionError("Wayland protocol error")
            elif obj == self.notification:
                self.active = opcode == 1  # 0 idled, 1 resumed


def mouse_devices():
    """Devices with a scroll wheel and no letter keys, so keyboards are never opened."""
    found = []
    for entry in Path("/proc/bus/input/devices").read_text().split("\n\n"):
        fields = dict(line[3:].split("=", 1) for line in entry.splitlines() if line.startswith(("B: ", "H: ")))
        keys = 0
        for word in fields.get("KEY", "0").split():
            keys = keys << 64 | int(word, 16)
        if int(fields.get("REL", "0"), 16) & (1 << 8) and not keys & (1 << 30):
            found += ["/dev/input/" + h for h in fields.get("Handlers", "").split() if h.startswith("event")]
    return found


def open_mice(mice):
    """Open any mouse not already open. mice maps file descriptor to path."""
    for path in mouse_devices():
        if path not in mice.values():
            try:
                mice[os.open(path, os.O_RDONLY | os.O_NONBLOCK)] = path
            except OSError as error:
                print(f"Cannot read mouse {path}: {error.strerror}. Scrolling will be missed.")


def read_mouse(mice, fd):
    """Events from one mouse. A mouse that went to sleep or was unplugged is dropped."""
    try:
        return os.read(fd, 24 * 64)
    except OSError:
        os.close(fd)
        del mice[fd]
        return b""


class FrontWatcher:
    """The KDE part: learn the front window's app and title. core.categorize does the rest.

    A temporary KWin script sends them over the session bus, where dbus-monitor picks
    them up. Nothing goes through the system log. Windows and macOS need their own
    version of this class.
    """

    def __init__(self, tool_apps, keywords=((), ())):
        self.tool_apps, self.keywords = tool_apps, keywords
        self.window, self.category, self.buffer, self.pending = ("", ""), "unknown", "", None
        self.monitor = subprocess.Popen(
            ["dbus-monitor", "--session", f"interface='{INTERFACE}'"], stdout=subprocess.PIPE)
        source = f"""
function report(w) {{
    callDBus("org.freedesktop.DBus", "/tracker", "{INTERFACE}", "Window",
             w ? String(w.resourceClass) : "", w ? String(w.caption).replace(/\\s+/g, " ") : "");
}}
function watch(w) {{
    if (w) w.captionChanged.connect(() => {{ if (w === workspace.activeWindow) report(w); }});
}}
workspace.windowList().forEach(watch);
workspace.windowAdded.connect(watch);
workspace.windowActivated.connect(report);
report(workspace.activeWindow);
"""
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
            f.write(source)
        self.path = f.name
        time.sleep(0.3)
        self.kwin("unloadScript", SCRIPT_NAME)
        self.kwin("loadScript", self.path, SCRIPT_NAME)
        self.kwin("start")

    @staticmethod
    def kwin(method, *args):
        subprocess.run(["qdbus6", "org.kde.KWin", "/Scripting", f"org.kde.kwin.Scripting.{method}", *args],
                       check=True, capture_output=True)

    def read(self):
        self.buffer += os.read(self.monitor.stdout.fileno(), 65536).decode(errors="replace")
        *lines, self.buffer = self.buffer.split("\n")
        for line in lines:
            if line.startswith("method call") and line.endswith("member=Window"):
                self.pending = []
            elif self.pending is not None and line.startswith('   string "'):
                self.pending.append(line[len('   string "'):-1])
                if len(self.pending) == 2:
                    self.window, self.pending = tuple(self.pending), None
                    self.sort()

    def sort(self):
        self.category = core.categorize(*self.window, self.tool_apps, self.keywords)

    def update(self, keywords):
        self.keywords = keywords
        self.sort()

    def close(self):
        self.kwin("unloadScript", SCRIPT_NAME)
        self.monitor.terminate()
        os.unlink(self.path)


def check(tool_apps, keywords):
    """Show live how each front window is sorted. Printed to your terminal, never saved."""
    front = FrontWatcher(tool_apps, keywords)
    names, words = keywords
    print("Folder names (one is enough):", ", ".join(names) or "none")
    print("Recent words (two needed):", ", ".join(words) or "none")
    print("Switch between windows. Ctrl+C to stop.\n")
    shown = None
    try:
        while True:
            if select.select([front.monitor.stdout], [], [], 0.5)[0]:
                front.read()
            if front.window != shown:
                shown = front.window
                print(f"{front.category:9} {shown[0]:24} {shown[1][:80]}", flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        front.close()


def record(activity_file, tool_apps, on_tick=lambda: None, seconds=None, keywords=lambda: ((), ())):
    """Append one line per stretch of unchanged state until interrupted."""
    def stop(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    idle, front = IdleWatcher(), FrontWatcher(tool_apps, keywords())
    mice = {}
    open_mice(mice)
    print(f"Recording with {len(mice)} mouse device(s). Ctrl+C to stop.")

    segment, last_mouse, scrolled = None, 0.0, False
    started = next_sample = last_tick = time.time()

    def write(s):
        with open(activity_file, "a") as f:
            f.write(json.dumps(s) + "\n")

    try:
        while seconds is None or time.time() - started < seconds:
            ready, _, _ = select.select([idle.sock, front.monitor.stdout, *mice], [], [], 0.2)
            for source in ready:
                if source is idle.sock:
                    idle.read()
                elif source is front.monitor.stdout:
                    front.read()
                else:
                    data = read_mouse(mice, source)
                    for offset in range(0, len(data) - 23, 24):
                        _, _, kind, code, _ = struct.unpack_from("llHHi", data, offset)
                        if kind == 2:  # relative movement
                            last_mouse = time.time()
                            scrolled = scrolled or code in (8, 11)
            now = time.time()
            if now < next_sample:
                continue
            next_sample = now + 1
            state = {"front": front.category, "scroll": scrolled, "active": idle.active,
                     "typing": idle.active and now - last_mouse > IDLE_MS / 1000}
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
                open_mice(mice)  # a mouse that woke up or was plugged back in
                front.update(keywords())
                on_tick()
    except KeyboardInterrupt:
        pass
    finally:
        if segment:
            write(segment)
        front.close()
