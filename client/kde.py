# SPDX-License-Identifier: AGPL-3.0-only
"""What the recorder needs from KDE Plasma on Wayland.

No keyboard device is opened, no window title is read and no app name is stored.
"""
import json
import os
import select
import socket
import struct
import subprocess
import tempfile
import time
from pathlib import Path

from capture import IDLE_MS

MARK = "TRACKERFRONT "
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
    """A temporary KWin script that reports only 'tool', 'other' or 'unknown'."""

    def __init__(self, tool_apps):
        self.category, self.buffer = "unknown", ""
        source = f"""
const tools = {json.dumps([a.lower() for a in tool_apps])};
function report(w) {{
    const c = w && w.resourceClass ? String(w.resourceClass).toLowerCase() : "";
    console.info("{MARK}" + (!c ? "unknown" : tools.some(t => c.includes(t)) ? "tool" : "other"));
}}
workspace.windowActivated.connect(report);
report(workspace.activeWindow);
"""
        self.journal = subprocess.Popen(["journalctl", "--user", "-f", "-n0", "-o", "cat"],
                                        stdout=subprocess.PIPE)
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
        self.buffer += os.read(self.journal.stdout.fileno(), 65536).decode(errors="replace")
        *lines, self.buffer = self.buffer.split("\n")
        for line in lines:
            if MARK in line:
                self.category = line.split(MARK)[1].strip()

    def close(self):
        self.kwin("unloadScript", SCRIPT_NAME)
        self.journal.terminate()
        os.unlink(self.path)


class Watcher:
    """The interface capture.record uses. Another system provides the same one.

    front      "tool", "other" or "unknown"
    active     False once there has been no input for IDLE_MS
    wait()     returns (mouse moved, wheel turned) after at most `timeout` seconds
    refresh()  now and then, to pick up new devices
    close()    undoes whatever was set up
    """

    def __init__(self, tool_apps):
        self.idle, self.window = IdleWatcher(), FrontWatcher(tool_apps)
        self.mice = {}
        open_mice(self.mice)
        self.description = f"{len(self.mice)} mouse device(s)"

    front = property(lambda self: self.window.category)
    active = property(lambda self: self.idle.active)

    def wait(self, timeout):
        moved = scrolled = False
        ready, _, _ = select.select([self.idle.sock, self.window.journal.stdout, *self.mice], [], [], timeout)
        for source in ready:
            if source is self.idle.sock:
                self.idle.read()
            elif source is self.window.journal.stdout:
                self.window.read()
            else:
                data = read_mouse(self.mice, source)
                for offset in range(0, len(data) - 23, 24):
                    _, _, kind, code, _ = struct.unpack_from("llHHi", data, offset)
                    if kind == 2:  # relative movement
                        moved = True
                        scrolled = scrolled or code in (8, 11)
        return moved, scrolled

    def refresh(self):
        open_mice(self.mice)  # a mouse that woke up or was plugged back in

    def close(self):
        self.window.close()
