# Tracker V0.0.1

Passive time tracking for building with AI. AGPL-3.0. The name is a placeholder.

## What it does

1. `record` notes, on your computer, whether a coding tool is in front, whether you are active, and whether you scrolled.
2. It pairs that with your Claude Code logs to make one block per reply and next prompt.
3. A filter removes common secrets and personal details.
4. A fingerprint (hash) of each block goes to the server straight away.
5. `submit` shows you everything first, then uploads one project.
6. The server has Claude rate whether your next prompt shows engagement. The AI gives a verdict, never minutes. The server does not keep the text.

## Run it

Python 3, KDE Plasma on Wayland, and membership of the `input` group (to read mouse scrolling).

```bash
python3 server.py adduser yourname
```

Put the token in `~/.local/share/tracker/config.json` as `{"token": "..."}`. Do this **before** recording, or blocks get no fingerprint and count nothing.

```bash
TRACKER_REVIEW_KEY=choose-something python3 server.py run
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

Public totals: `http://127.0.0.1:8787/u/yourname`. Review page: `/review/1?key=...`.

Config also takes `tool_apps` (window classes that count as project tools), `redact_words` and `server`.

AI rating needs `pip install anthropic` (in a virtual environment) and `ant auth login`, or `ANTHROPIC_API_KEY`. Without it blocks stay "unrated" and provisional. `TRACKER_MODEL` picks the model.

## Privacy

`~/.local/share/tracker` holds filtered prompts and replies, readable only by you. The filter is pattern matching and **will miss things**, such as names in sentences. Read the preview. Before anyone else uses this it needs a proper privacy notice, and the AI provider's retention and training terms need checking.

## Not done yet

- Claude Code is the only log reader. KDE Wayland is the only desktop.
- Testing your app counts only if its window is in `tool_apps`.
- Scrolling is noticed, but not whether you reached the end.
- Time before the first prompt of a session is not counted.
- Accounts are tokens made by hand. No web sign-in, GitHub check or real hosting.
- Git numbers come from the submitter's computer, so they are a claim, not proof.
- Activity can be faked while recording. A prompt can also try to persuade the AI rater.
- `POST /api/hide` hides a submission from the profile. There is no button or command for it.
