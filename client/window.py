#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""The Verum window on Windows, macOS and Linux (pywebview).

ui.html is the recorder. The website opens in a second window that has no way
to call into this program. app.py is the older Linux-only window.
"""
import ctypes
import json
import os
import signal
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

# WebKit's DMA-BUF renderer draws a blank window on NVIDIA cards on Linux.
os.environ.setdefault("WEBKIT_DISABLE_DMABUF_RENDERER", "1")

import editor  # noqa: E402
import signin  # noqa: E402
import tracker  # noqa: E402

SERVER = "https://verum.screaminbanana.hackclub.app"
HERE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))  # unpacked folder when packaged


def recorder_command():
    """A packaged app has no separate Python, so it runs itself as the recorder."""
    if getattr(sys, "frozen", False):
        return [sys.executable, "--record"]
    return [sys.executable, "-u", str(Path(__file__).resolve()), "--record"]


def page():
    """ui.html, with eval allowed: pywebview builds its bridge to Python with it.

    The page is our own file, loads nothing from outside and shows data as text.
    """
    return (HERE / "ui.html").read_text(encoding="utf-8").replace(
        "script-src 'unsafe-inline'", "script-src 'unsafe-inline' 'unsafe-eval'")


def die_with_parent():
    ctypes.CDLL(None).prctl(1, signal.SIGTERM)  # Linux: PR_SET_PDEATHSIG


class App:
    def __init__(self):
        self.window, self.site = None, None
        self.recorder, self.started, self.total = None, 0.0, "–"
        self.connecting = self.uploading = self.adding_editor = False
        self.lock = threading.RLock()
        self.preview = None  # exactly what the submit screen shows

    def show_page(self, view, data):
        self.window.run_js(f"views.{view}({json.dumps(data)})")

    def message(self, text, bad=False):
        self.show_page("message", {"text": str(text), "bad": bad})

    def show_state(self):
        settings = tracker.config()
        self.show_page("state", {
            "connected": bool(settings["token"]), "server": settings["server"], "connecting": self.connecting,
            "recording": bool(self.recorder), "minutes": int(time.time() - self.started) // 60,
            "total": self.total, "uploading": self.uploading, "kept": tracker.KEPT, "dashboard": True,
            "editor": "none" if not editor.editors() else
                      "adding" if self.adding_editor else
                      "on" if editor.current_url() == editor.api_url(settings["server"]) else "off"})

    def handle(self, data):
        """One click or request from ui.html."""
        action = data.pop("action")
        try:
            if action == "ready":
                self.show_state()
                self.refresh_total()
            elif action == "toggle":
                self.toggle()
            elif action == "connect":
                self.sign_in()
            elif action == "editor":
                self.add_editor()
            elif action == "dashboard":
                self.open_dashboard()
            elif action == "timeline":
                webbrowser.open(tracker.write_timeline(tracker.config(), 7)[0].as_uri())
            elif action == "submit":
                self.open_submit(data.get("project"))
            elif action == "upload":
                self.upload(**data)
        except Exception as error:  # shown to the person, never swallowed
            self.message(error, bad=True)

    def sign_in(self):
        if self.connecting:
            return
        self.connecting = True
        self.show_state()
        try:
            tracker.connect(SERVER)
        finally:
            self.connecting = False
            self.show_state()

    def open_dashboard(self):
        if self.site is None or self.site not in self.webview.windows:
            settings = tracker.config()
            server = settings["server"] if settings["token"] else SERVER
            self.site = self.webview.create_window("Verum dashboard", server + "/signin",
                                                   width=1100, height=820)

    def add_editor(self):
        server, current = tracker.config()["server"], editor.current_url()
        if self.adding_editor or not tracker.config()["token"]:
            return
        plan = ("1. Your browser opens. Click Authorize to let this app fetch your editor key.\n"
                "2. The key is saved in .wakatime.cfg in your home folder.\n"
                "3. The WakaTime extension is installed in VS Code.")
        if current and current != editor.api_url(server):
            plan += f"\n\nEditor time goes to {current} now and will go to Verum instead. A copy is kept."
        if not self.window.create_confirmation_dialog("Set up editor tracking?", plan):
            return
        self.adding_editor = True
        self.show_state()
        try:
            self.message("Step 1 of 3: click Authorize on the page that opened in your browser.")
            editor.write_config(server, signin.editor_key(server))
            self.message("Step 2 of 3 done: your key is saved. Installing the WakaTime extension in VS Code.")
            editor.install()
            self.message("All done. Restart VS Code, then edit a file.")
        finally:
            self.adding_editor = False
            self.show_state()

    def toggle(self):
        with self.lock:
            if self.recorder:
                self.message("Saving your recording…")
                self.stop()
                self.refresh_total()
                self.message("")
            else:
                tracker.DATA.mkdir(parents=True, exist_ok=True)
                with open(tracker.DATA / "recorder.log", "w") as log:
                    self.recorder = subprocess.Popen(
                        recorder_command(), stdout=log, stderr=subprocess.STDOUT,
                        preexec_fn=die_with_parent if sys.platform == "linux" else None,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                self.started = time.time()
        self.show_state()

    def stop(self):
        with self.lock:
            if not self.recorder:
                return
            self.recorder.terminate()
            try:
                self.recorder.wait(timeout=30)
            except subprocess.TimeoutExpired:
                self.recorder.kill()
            self.recorder = None

    def refresh_total(self):
        minutes = int(tracker.timeline(tracker.config(), 1)[1]) // 60
        self.total = f"{minutes // 60}h {minutes % 60}m"
        self.show_state()

    def watch(self):
        """Once a second: notice a recorder that stopped, and keep the clock moving."""
        ticks = 0
        while True:
            time.sleep(1)
            ticks += 1
            try:
                if self.recorder and self.recorder.poll() is not None:
                    self.recorder = None
                    log = tracker.DATA / "recorder.log"
                    self.message("\n".join(log.read_text().strip().splitlines()[-4:]) or "The recorder stopped.", bad=True)
                    self.show_state()
                elif self.recorder:
                    self.show_state()
                if ticks % 60 == 0:
                    self.refresh_total()
            except Exception as error:
                print(f"Could not refresh the window: {error}", file=sys.stderr)

    def open_submit(self, project=None):
        projects = tracker.unsent_projects(tracker.config())
        if not tracker.config()["token"]:
            return self.message("Sign in with Hack Club before submitting.")
        if not projects:
            return self.message("Nothing to submit yet. Record some work first.")
        payload = tracker.prepare(project if project in projects else projects[0])
        self.preview = payload  # uploaded as it is, whatever gets recorded meanwhile
        shown = tracker.cards(payload["blocks"])
        self.show_page("submit", {"projects": projects, "payload": {**payload, "blocks": shown}})

    def upload(self, project, repo, drop):
        if self.uploading or not self.preview or self.preview["project"] != project:
            return
        payload = {**tracker.leave_out(self.preview, drop), "repo": repo}
        self.uploading = True
        self.show_state()
        try:
            seconds, flagged = tracker.upload(tracker.config(), payload)
        finally:
            self.uploading = False
            self.show_state()
        self.show_page("home", None)  # only on success, so a failure keeps your choices
        self.message(f"Uploaded {seconds / 60:.1f} minutes. The number can change once rated."
                         + (f" {flagged} flagged for review." if flagged else ""))


class Bridge:
    """All that ui.html can call."""

    def __init__(self, app):
        self._app = app  # names starting with _ are not exposed to the page

    def post(self, message):
        self._app.handle(json.loads(message))


def main():
    os.umask(0o077)  # activity and text files are readable only by you
    if "--record" in sys.argv:
        sys.argv = [sys.argv[0], "record"]
        return tracker.main()
    import webview

    app = App()
    app.webview = webview
    checking = "--check" in sys.argv  # tests that a build works, without showing a window
    app.window = webview.create_window("Verum", html=page(), js_api=Bridge(app), width=900, height=820,
                                       hidden=checking)
    app.window.events.closed += app.stop
    tracker.DATA.mkdir(parents=True, exist_ok=True)
    def check():
        time.sleep(5)
        # "Sign in" or "Start recording" only appears once Python has answered the page.
        text = app.window.evaluate_js("document.body.innerText") or ""
        app.ok = "Sign in" in text or "recording" in text.lower()
        print("window check:", "OK" if app.ok else "FAILED", flush=True)
        app.window.destroy()

    webview.start(check if checking else app.watch, gui="gtk" if sys.platform == "linux" else None, private_mode=False,
                  storage_path=str(tracker.DATA / "web"))
    app.stop()
    if checking and not getattr(app, "ok", False):
        sys.exit(1)


if __name__ == "__main__":
    main()
