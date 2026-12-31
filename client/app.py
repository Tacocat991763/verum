#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""The Verum window: a recorder tab (ui.html) and the website in a second tab."""
import ctypes
import json
import os
import signal
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

# WebKit's DMA-BUF renderer draws a blank window on NVIDIA cards. This must be
# set before WebKit loads.
os.environ.setdefault("WEBKIT_DISABLE_DMABUF_RENDERER", "1")

import gi  # noqa: E402

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
gi.require_version("WebKit2", "4.1")
from gi.repository import Gdk, GLib, Gtk, WebKit2  # noqa: E402

import editor  # noqa: E402
import signin  # noqa: E402
import tracker  # noqa: E402

SERVER = "https://verum.screaminbanana.hackclub.app"
PAGE = Path(__file__).resolve().with_name("ui.html").as_uri()
SIGN_IN_HOST = "auth.hackclub.com"
BAR = b"""
headerbar { background: #dcefff; border: none; box-shadow: none; min-height: 52px; }
headerbar stackswitcher button { background: transparent; border: none; box-shadow: none; text-shadow: none;
  color: #4d5f7f; font-weight: 600; border-radius: 99px; padding: 4px 20px; margin: 0 2px; }
headerbar stackswitcher button:checked { background: #10213f; color: #ffffff; }
headerbar stackswitcher button:checked label { color: #ffffff; }
headerbar button.titlebutton { color: #10213f; }
"""


def die_with_parent():
    """So the recorder can never keep running unseen after the window is gone."""
    ctypes.CDLL(None).prctl(1, signal.SIGTERM)  # PR_SET_PDEATHSIG


class App(Gtk.Window):
    def __init__(self):
        super().__init__(title="Verum")
        self.set_default_size(1100, 820)
        self.recorder, self.started, self.total = None, 0.0, "–"
        self.connecting = self.uploading = self.adding_editor = False
        self.preview = None

        content = WebKit2.UserContentManager()
        content.register_script_message_handler("verum")
        content.connect("script-message-received::verum", self.receive)
        self.web = WebKit2.WebView.new_with_user_content_manager(content)
        self.web.connect("decide-policy", self.stay_on_page)
        self.web.connect("context-menu", lambda *_: True)
        self.web.load_uri(PAGE)
        self.add_tabs()

        self.connect("destroy", self.close_app)
        GLib.timeout_add_seconds(1, self.tick)
        GLib.timeout_add_seconds(60, self.refresh_total)

    def stay_on_page(self, _, decision, kind):
        # The page can call into this program, so nothing else may be loaded in its place.
        if kind == WebKit2.PolicyDecisionType.RESPONSE:
            return False
        if decision.get_navigation_action().get_request().get_uri() == PAGE:
            return False
        decision.ignore()
        return True

    def add_tabs(self):
        """The website gets its own view with no way to call into this program."""
        cookies = self.web.get_context().get_cookie_manager()
        tracker.DATA.mkdir(parents=True, exist_ok=True)
        cookies.set_persistent_storage(str(tracker.DATA / "cookies.txt"), WebKit2.CookiePersistentStorage.TEXT)

        self.site = WebKit2.WebView.new_with_context(self.web.get_context())
        self.site.connect("decide-policy", self.stay_on_site)
        self.site.set_zoom_level(0.85)  # room for the dashboard's sidebar
        self.stack = Gtk.Stack()
        self.stack.add_titled(self.web, "recorder", "Recorder")
        self.stack.add_titled(self.site, "site", "Dashboard")
        self.stack.connect("notify::visible-child-name", self.open_site)
        self.add(self.stack)

        style = Gtk.CssProvider()
        style.load_from_data(BAR)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), style, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        bar = Gtk.HeaderBar(show_close_button=True, title="Verum")
        self.tabs = Gtk.StackSwitcher(stack=self.stack, no_show_all=True)
        bar.set_custom_title(self.tabs)
        self.set_titlebar(bar)

    def server(self):
        settings = tracker.config()
        return settings["server"] if settings["token"] else SERVER

    def open_site(self, *_):
        if self.stack.get_visible_child_name() == "site" and not self.site.get_uri():
            # Shows the sign-in page, or the dashboard once signed in.
            self.site.load_uri(self.server() + "/signin")

    def stay_on_site(self, _, decision, kind):
        """Verum and its sign-in stay in the window. Other links open in the browser."""
        if kind == WebKit2.PolicyDecisionType.RESPONSE:
            return False
        action = decision.get_navigation_action()
        address = action.get_request().get_uri()
        parts, home = urlsplit(address), urlsplit(self.server())
        inside = (parts.scheme, parts.netloc) in ((home.scheme, home.netloc), ("https", SIGN_IN_HOST))
        if inside and kind == WebKit2.PolicyDecisionType.NAVIGATION_ACTION:
            return False
        decision.ignore()
        if parts.scheme in ("https", "http") and action.is_user_gesture():
            webbrowser.open(address)
        return True

    def show_page(self, view, data):
        script = f"views.{view}({json.dumps(data)})"
        self.web.evaluate_javascript(script, -1, None, None, None, None, None)

    def message(self, text, bad=False):
        self.show_page("message", {"text": str(text), "bad": bad})

    def show_state(self):
        settings = tracker.config()
        # Signed out, there is only the sign-in screen.
        if settings["token"]:
            for button in self.tabs.get_children():
                button.show()
            self.tabs.show()
        else:
            self.tabs.hide()
            self.stack.set_visible_child_name("recorder")
        self.show_page("state", {
            "connected": bool(settings["token"]), "server": settings["server"], "connecting": self.connecting,
            "recording": bool(self.recorder), "minutes": int(time.time() - self.started) // 60,
            "total": self.total, "uploading": self.uploading, "kept": tracker.KEPT,
            "editor": "none" if not editor.editors() else
                      "adding" if self.adding_editor else
                      "on" if editor.current_url() == editor.api_url(settings["server"]) else "off"})

    # Work that waits on the network or reads many files runs off the window's thread.
    def background(self, work, done):
        def run():
            try:
                GLib.idle_add(done, work(), None)
            except Exception as error:  # shown to the person, never swallowed
                GLib.idle_add(done, None, error)

        threading.Thread(target=run, daemon=True).start()

    def receive(self, _, result):
        data = json.loads(result.get_js_value().to_string())
        action = data.pop("action")
        if action == "ready":
            self.show_state()
            self.refresh_total()
        elif action == "toggle":
            self.toggle()
        elif action == "connect":
            self.sign_in()
        elif action == "editor":
            self.add_editor()
        elif action == "timeline":
            self.open_timeline()
        elif action == "submit":
            self.open_submit(data.get("project"))
        elif action == "upload":
            self.upload(**data)

    def sign_in(self):
        if self.connecting:
            return
        self.connecting = True
        self.show_state()

        def done(_, error):
            self.connecting = False
            self.show_state()
            if error:
                self.message(f"Not connected. {error}", bad=True)

        self.background(lambda: tracker.connect(SERVER), done)

    def add_editor(self):
        server, current = tracker.config()["server"], editor.current_url()
        if self.adding_editor or not tracker.config()["token"]:
            return
        plan = ("1. Your browser opens. Click Authorize to let this app fetch your editor key.\n"
                "2. The key is saved in ~/.wakatime.cfg on this computer.\n"
                "3. The WakaTime extension is installed in VS Code.")
        if current and current != editor.api_url(server):
            plan += (f"\n\nEditor time goes to {current} now and will go to Verum instead. "
                     "A copy of your settings is kept in ~/.wakatime.cfg.bak.")
        ask = Gtk.MessageDialog(transient_for=self, message_type=Gtk.MessageType.QUESTION,
                                buttons=Gtk.ButtonsType.OK_CANCEL, text="Set up editor tracking?",
                                secondary_text=plan)
        answer = ask.run()
        ask.destroy()
        if answer != Gtk.ResponseType.OK:
            return
        self.adding_editor = True
        self.show_state()
        self.message("Step 1 of 3: click Authorize on the page that opened in your browser.")

        def say(text):
            GLib.idle_add(self.message, text)

        def work():
            key = signin.editor_key(server)
            editor.write_config(server, key)
            say("Step 2 of 3 done: your editor key is saved in ~/.wakatime.cfg.")
            say("Step 3 of 3: installing the WakaTime extension in VS Code. This can take a minute.")
            editor.install()

        def done(_, error):
            self.adding_editor = False
            self.show_state()
            if error:
                self.message(f"Editor tracking is not set up. {error}", bad=True)
            else:
                self.message("All done: the key is saved in ~/.wakatime.cfg and the WakaTime extension "
                             "is in VS Code. Restart VS Code, then edit a file.")

        self.background(work, done)

    def toggle(self):
        if self.recorder:
            self.stop()
        else:
            tracker.DATA.mkdir(parents=True, exist_ok=True)
            with open(tracker.DATA / "recorder.log", "w") as log:
                self.recorder = subprocess.Popen(
                    [sys.executable, "-u", str(Path(__file__).with_name("tracker.py")), "record"],
                    stdout=log, stderr=subprocess.STDOUT, preexec_fn=die_with_parent)
            self.started = time.time()
        self.show_state()

    def stop(self):
        self.recorder.terminate()  # it saves what it has, then exits
        try:
            self.recorder.wait(timeout=30)
        except subprocess.TimeoutExpired:
            self.recorder.kill()
        self.recorder = None
        self.refresh_total()

    def tick(self):
        if self.recorder and self.recorder.poll() is not None:
            self.recorder = None
            log = tracker.DATA / "recorder.log"
            self.message("\n".join(log.read_text().strip().splitlines()[-4:]) or "The recorder stopped.", bad=True)
            self.show_state()
        elif self.recorder:
            self.show_state()
        return True

    def refresh_total(self):
        def work():
            tracker.DATA.mkdir(parents=True, exist_ok=True)
            # Counted without writing: the timeline page covers 7 days, not 1.
            return tracker.timeline(tracker.config(), 1)[1]

        def done(seconds, error):
            minutes = int(seconds or 0) // 60
            self.total = "?" if error else f"{minutes // 60}h {minutes % 60}m"
            self.show_state()

        self.background(work, done)
        return True

    def open_timeline(self):
        def done(page, error):
            if error:
                self.message(f"No timeline. {error}", bad=True)
            else:
                webbrowser.open(page.as_uri())

        self.background(lambda: tracker.write_timeline(tracker.config(), 7)[0], done)

    def open_submit(self, project=None):
        projects = tracker.unsent_projects(tracker.config())
        if not tracker.config()["token"]:
            return self.message("Sign in with Hack Club before submitting.")
        if not projects:
            return self.message("Nothing to submit yet. Record some work first.")
        payload = tracker.prepare(project if project in projects else projects[0])
        self.preview = payload  # uploaded as it is, whatever gets recorded meanwhile
        shown = [{**b, "when": datetime.fromtimestamp(b["next_at"]).strftime("%A %H:%M")} for b in payload["blocks"]]
        self.show_page("submit", {"projects": projects, "payload": {**payload, "blocks": shown}})

    def upload(self, project, repo, drop):
        if self.uploading or not self.preview or self.preview["project"] != project:
            return
        payload = {**tracker.leave_out(self.preview, drop), "repo": repo}
        self.uploading = True
        self.show_state()

        def done(result, error):
            self.uploading = False
            self.show_state()
            if error:
                self.message(error, bad=True)
            else:
                self.show_page("home", None)
                seconds, flagged = result
                self.message(f"Uploaded {seconds / 60:.1f} minutes. {flagged} blocks flagged.")

        self.background(lambda: tracker.upload(tracker.config(), payload), done)

    def close_app(self, _):
        if self.recorder:
            self.recorder.terminate()
            self.recorder.wait(timeout=30)
        Gtk.main_quit()


if __name__ == "__main__":
    os.umask(0o077)  # activity and text files are readable only by you
    GLib.set_prgname("verum")
    App().show_all()
    Gtk.main()
