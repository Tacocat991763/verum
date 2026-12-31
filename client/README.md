# Verum recorder

Records your work with AI tools and sends what you choose to Verum. So far it records only on KDE Plasma with Wayland, needs Python 3, and reads mouse scrolling if you are in the `input` group.

Open the window and sign in with Hack Club:

```bash
python3 app.py
```

The window can start and stop recording, show your timeline, let you read everything before uploading, and set up editor tracking. The same without the window:

```bash
python3 tracker.py connect
```

```bash
python3 tracker.py record
```

```bash
python3 tracker.py timeline
```

```bash
python3 tracker.py submit --project yourproject
```

Claude Code is the supported AI tool. Readers for GitHub Copilot in VS Code, Codex, Gemini CLI, OpenCode, Cursor and Hermes are experimental; `../docs/ai-logs.md` says which have been tried on a real log.

Uploaded text is encrypted on the server until an open model has rated it, then deleted, after 7 days at most. The filter in `pii.py` will miss some things, so read the preview.

Code you write yourself is tracked by the WakaTime plugin for your editor.

Tests: `python3 -m unittest`
