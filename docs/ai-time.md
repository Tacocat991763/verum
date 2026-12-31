---
title: AI time
sidebar:
  icon: bot
  order: 3
---

The Verum recorder measures the time you spend reading and replying to an AI coding tool. It runs on your computer, and nothing you wrote is uploaded until you preview it and say yes.

## What it works with

- Linux with KDE Plasma on Wayland. There is no recorder for other Linux desktops, Windows or Mac.
- Claude Code, which is the supported AI tool.

The recorder also has experimental readers for these tools. None has had a full tracked session from start to finish, so they may find nothing or get times wrong. Check the preview carefully.

| Tool | Reader tried on a real log |
|---|---|
| GitHub Copilot in VS Code | Yes |
| Hermes | Yes |
| Codex | No |
| Gemini CLI | No |
| OpenCode | No |
| Cursor | No, and it is the least certain |

The recorder looks for the logs of all these tools on your computer, without changing them. You do not need to choose one.

AI websites in a browser are not tracked. Uploading the recorder's hands-on time (work without an AI exchange) is not built either. It appears only in your local timeline.

## What you need

- Python 3 and Git.
- For the desktop app: PyGObject, GTK 3 and WebKitGTK 4.1.
- Membership of the `input` group, so the recorder can notice mouse movement and scrolling. Run `sudo usermod -aG input "$USER"`, then log out and back in. This group lets any program you run read your input devices, keyboards included, so decide whether you are comfortable with that. The recorder itself does not open keyboards.

## Install the desktop app

```bash
git clone -b verum-hackatime https://github.com/Tacocat991763/verum.git
cd verum/client
python3 app.py
```

Sign in with Hack Club. Your browser opens to approve the app. Press **Start recording** before you work, and **Stop recording** when you are done. Closing the window also stops it.

## Or use the terminal

```bash
python3 tracker.py connect
python3 tracker.py record
python3 tracker.py timeline
python3 tracker.py submit --project yourproject
```

`record` runs until you press Ctrl+C. `connect` uses the Verum site unless you give another address.

## What gets counted

The recorder notes whether the window in front is a coding tool, whether you are active, and whether you are typing or scrolling. It does not read window titles or which keys you press.

For each reply and your next prompt, the server works out the time from those measurements:

- Reading time is capped at what the reply would take at 100 words a minute.
- Replying time is capped at 10 minutes.
- An exchange that happened while you were not recording counts nothing.

It counts only in tools it recognizes as the front window: by default Claude, VS Code, VSCodium, Cursor, Zed, Godot, JetBrains IDEs, Neovim, Hermes, OpenCode, Konsole, kitty, Alacritty and Ghostty, matched by window class. Change `tool_apps` in `~/.local/share/verum/config.json` if yours is missing. That only affects what is measured, not which AI tool's logs can be read.

## Submit

Press **Submit time** (or run `submit`), pick a project and read the preview. You can leave out any block. See [Privacy and data](/configuration/privacy#what-the-recorder-uploads) for exactly what is sent.

## Rating

A language model on a machine run by Verum's operator reads each submitted exchange and judges whether your next prompt shows you engaged with the reply. It returns a verdict and a one-sentence reason. It never sets the number of minutes. If the verdict is "not engaged", only your replying time counts.

Time is provisional until rated. A block that is not rated within 7 days stays unrated.

A block is flagged for review if the text changed after recording, or if the fingerprint the recorder sent at the time is late. A block with no matching fingerprint counts nothing.

## Leaderboards

Leaderboards count only editor signals in the `coding` category. Signals marked `ai coding` are left out, because nothing checks that anyone was there for them.

## See your AI time

The [AI time page](https://verum.screaminbanana.hackclub.app/my/ai_time) shows AI and hand-written time, with overlapping moments counted once in the total, and your recent blocks. AI time from the recorder is not yet on public profiles or leaderboards.
