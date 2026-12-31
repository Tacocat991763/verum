#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""The Verum window: connect, record and submit without a terminal."""
import ctypes
import json
import os
import queue
import signal
import subprocess
import sys
import threading
import time
import tkinter as tk
import webbrowser
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, ttk

import tracker

SERVER = "https://verum.screaminbanana.hackclub.app"
SKY, CARD, NAVY, MUTED, GREEN = "#e8f3ff", "#ffffff", "#17233f", "#5b6784", "#0f8a6a"


def die_with_parent():
    """So the recorder can never keep running unseen after the window is gone."""
    ctypes.CDLL(None).prctl(1, signal.SIGTERM)  # PR_SET_PDEATHSIG


class App(tk.Tk):
    def __init__(self):
        super().__init__(className="Verum")
        self.title("Verum")
        self.configure(bg=SKY, padx=24, pady=20)
        self.minsize(420, 0)
        self.recorder, self.started, self.results = None, 0.0, queue.Queue()

        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(".", background=SKY, foreground=NAVY, font=("sans-serif", 11))
        style.configure("TButton", padding=(14, 8), background=CARD)
        style.configure("Main.TButton", background=NAVY, foreground=CARD, font=("sans-serif", 14, "bold"))
        style.map("Main.TButton", background=[("active", "#2b3a5e"), ("disabled", MUTED)])
        style.configure("Big.TLabel", font=("sans-serif", 30, "bold"))
        style.configure("Muted.TLabel", foreground=MUTED)

        ttk.Label(self, text="VERUM", font=("sans-serif", 13, "bold")).pack(anchor="w")
        self.account = ttk.Label(self, style="Muted.TLabel")
        self.account.pack(anchor="w", pady=(10, 4))
        self.connect_button = ttk.Button(self, command=self.connect)
        self.connect_button.pack(fill="x")

        self.total = ttk.Label(self, text="...", style="Big.TLabel")
        self.total.pack(pady=(22, 0))
        ttk.Label(self, text="counted in the last 24 hours (provisional)", style="Muted.TLabel").pack()
        self.record_button = ttk.Button(self, style="Main.TButton", command=self.toggle)
        self.record_button.pack(fill="x", pady=(18, 4))
        self.state_label = ttk.Label(self, style="Muted.TLabel")
        self.state_label.pack()

        row = ttk.Frame(self)
        row.pack(fill="x", pady=(20, 0))
        ttk.Button(row, text="Submit time...", command=self.open_submit).pack(side="left", expand=True, fill="x")
        ttk.Button(row, text="Open timeline", command=self.open_timeline).pack(side="left", expand=True, fill="x", padx=(8, 0))

        self.protocol("WM_DELETE_WINDOW", self.close)
        self.show_state()
        self.refresh_total()
        self.after(200, self.poll)

    # Work that waits on the network or reads many files runs off the window's thread.
    def background(self, work, done):
        def run():
            try:
                self.results.put((done, work(), None))
            except Exception as error:  # shown to the person, never swallowed
                self.results.put((done, None, error))

        threading.Thread(target=run, daemon=True).start()

    def poll(self):
        while not self.results.empty():
            done, value, error = self.results.get()
            done(value, error)
        if self.recorder and self.recorder.poll() is not None:
            self.recorder = None
            self.show_state()
            messagebox.showerror("Recording stopped", self.last_error() or "The recorder stopped.")
        elif self.recorder:
            minutes = int(time.time() - self.started) // 60
            self.state_label.config(text=f"Recording for {minutes} min", foreground=GREEN)
        self.after(500, self.poll)

    def show_state(self):
        connected = bool(tracker.config()["token"])
        server = tracker.config()["server"].split("//")[-1]
        self.account.config(text=f"Connected to {server}" if connected else "Not connected yet")
        self.connect_button.config(text="Sign in again" if connected else "Sign in with Hack Club")
        self.record_button.config(text="Stop recording" if self.recorder else "Start recording")
        if not self.recorder:
            self.state_label.config(text="Not recording", foreground=MUTED)

    def connect(self):
        self.connect_button.config(state="disabled", text="Waiting for your browser...")

        def done(_, error):
            self.connect_button.config(state="normal")
            self.show_state()
            if error:
                messagebox.showerror("Not connected", str(error))

        self.background(lambda: tracker.connect(SERVER), done)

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
        self.refresh_total(again=False)

    def last_error(self):
        log = tracker.DATA / "recorder.log"
        return "\n".join(log.read_text().strip().splitlines()[-4:]) if log.exists() else ""

    def refresh_total(self, again=True):
        def work():
            tracker.DATA.mkdir(parents=True, exist_ok=True)
            return tracker.write_timeline(tracker.config(), 1)[1]

        def done(seconds, error):
            minutes = int(seconds or 0) // 60
            self.total.config(text="?" if error else f"{minutes // 60}h {minutes % 60}m")
            if again:
                self.after(60_000, self.refresh_total)

        self.background(work, done)

    def open_timeline(self):
        def done(page, error):
            if error:
                messagebox.showerror("No timeline", str(error))
            else:
                webbrowser.open(page.as_uri())

        self.background(lambda: tracker.write_timeline(tracker.config(), 7)[0], done)

    def open_submit(self):
        if not tracker.config()["token"]:
            messagebox.showinfo("Sign in first", "Sign in with Hack Club before submitting.")
        elif not tracker.unsent():
            messagebox.showinfo("Nothing to submit", "Record some work with an AI tool first.")
        else:
            Submit(self)

    def close(self):
        if self.recorder:
            self.stop()
        self.destroy()


class Submit(tk.Toplevel):
    """Shows everything that would be sent, and lets blocks be left out."""

    def __init__(self, app):
        super().__init__(app, bg=SKY, padx=18, pady=16)
        self.app, self.left_out, self.payload = app, set(), None
        self.title("Submit time")
        self.geometry("800x700")

        top = ttk.Frame(self)
        top.pack(fill="x")
        ttk.Label(top, text="Project").pack(side="left")
        names = sorted({b["project"] for b in tracker.unsent()})
        self.project = ttk.Combobox(top, values=names, state="readonly", width=22)
        self.project.current(0)
        self.project.pack(side="left", padx=(6, 18))
        ttk.Label(top, text="Repository link (optional)").pack(side="left")
        self.repo = ttk.Entry(top)
        self.repo.pack(side="left", fill="x", expand=True, padx=(6, 0))
        self.project.bind("<<ComboboxSelected>>", lambda _: self.load())

        ttk.Label(self, text="Click a block to read everything it would send. The filter misses some things, "
                             "such as names in ordinary sentences.", style="Muted.TLabel", wraplength=720).pack(anchor="w", pady=8)
        # The bottom is placed first, so a small window shrinks the text, not the buttons.
        row = ttk.Frame(self)
        row.pack(side="bottom", fill="x")
        ttk.Button(row, text="Leave out selected block", command=self.leave_out).pack(side="left")
        self.upload_button = ttk.Button(row, style="Main.TButton", command=self.upload)
        self.upload_button.pack(side="right")
        ttk.Label(self, text=tracker.KEPT, style="Muted.TLabel", wraplength=720).pack(side="bottom", anchor="w", pady=(0, 8))

        self.blocks = tk.Listbox(self, height=5, exportselection=False, bg=CARD, fg=NAVY, relief="flat")
        self.blocks.pack(fill="x")
        self.blocks.bind("<<ListboxSelect>>", lambda _: self.show())
        self.text = tk.Text(self, wrap="word", height=6, bg=CARD, fg=NAVY, relief="flat", padx=10, pady=8)
        self.text.pack(fill="both", expand=True, pady=8)
        self.load()

    def load(self):
        self.payload = tracker.prepare(self.project.get(), drop=self.left_out)
        self.blocks.delete(0, "end")
        self.text.delete("1.0", "end")
        blocks = self.payload["blocks"] if self.payload else []
        for block in blocks:
            when = datetime.fromtimestamp(block["next_at"]).strftime("%a %H:%M")
            self.blocks.insert("end", f"{when}   {block['text']['next_prompt'][:80]!s}")
        self.upload_button.config(text=f"Upload {len(blocks)} block{'s' if len(blocks) != 1 else ''}", state="normal" if blocks else "disabled")
        if blocks:
            self.blocks.selection_set(0)
            self.show()

    def show(self):
        if not self.blocks.curselection():
            return
        block = self.payload["blocks"][self.blocks.curselection()[0]]
        words = block["text"]
        body = [f"YOUR PROMPT\n{words['prompt']}", f"THE REPLY\n{words['reply']}",
                f"YOUR NEXT PROMPT\n{words['next_prompt']}"]
        body += [f"EARLIER EXCHANGE\n{a}\n---\n{b}" for a, b in words["history"]]
        sent = {k: v for k, v in block.items() if k != "text"}
        sent.update(project=self.payload["project"], git=self.payload["git"])
        body.append("MEASUREMENTS\n" + json.dumps(sent, indent=2))
        self.text.delete("1.0", "end")
        self.text.insert("end", "\n\n".join(body))

    def leave_out(self):
        if self.blocks.curselection():
            self.left_out.add(self.payload["blocks"][self.blocks.curselection()[0]]["id"])
            self.load()

    def upload(self):
        settings = tracker.config()
        payload = {**self.payload, "repo": self.repo.get().strip()}
        count = len(payload["blocks"])
        if not messagebox.askokcancel(
                "Upload?", f"Send {count} blocks of {payload['project']} to {settings['server']}?", parent=self):
            return
        self.upload_button.config(state="disabled", text="Uploading...")

        def done(result, error):
            if error:
                messagebox.showerror("Not finished", str(error), parent=self)
                self.load()
                return
            seconds, flagged = result
            messagebox.showinfo("Uploaded", f"{seconds / 60:.1f} minutes, {flagged} blocks flagged.", parent=self)
            self.destroy()

        self.app.background(lambda: tracker.upload(settings, payload), done)


if __name__ == "__main__":
    os.umask(0o077)  # activity and text files are readable only by you
    App().mainloop()
