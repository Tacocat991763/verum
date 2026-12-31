# Tracker V0.0.1

Passive time tracking for building with AI. AGPL-3.0. The name is a placeholder.

## What it does

1. `record` notes, on your computer, whether a coding tool is in front, whether you are active, and whether you scrolled.
2. It pairs that with your Claude Code logs to make one block per reply and next prompt.
3. A filter removes common secrets and personal details.
4. A fingerprint (hash) of each block goes to the server straight away.
5. `submit` shows you everything first, then uploads one project.
6. The server has an open model rate whether your next prompt shows engagement. The AI gives a verdict, never minutes. The server does not keep the text.

The timeline also counts **hands-on work**: keyboard or mouse activity in a coding tool, bridging pauses up to 30 seconds. AI reading time also needs these signs of you, so sitting AFK does not count. It guesses the project from the nearest AI exchange, and these rows cannot be submitted yet.

**Research pages** count the same way. When a browser is in front, the page title is checked against your project folder names and the words in your prompts from the last 3 hours (one folder name, or two words). The title is checked in memory on your computer and only the answer is kept, so titles are never saved or sent. The matching is plain Python and works anywhere; reading the front window is written for KDE only so far. Private and incognito windows are skipped. Matching is rough: a video whose title has your project words counts, and a search using words you have not typed does not.

## Run it

Python 3, KDE Plasma on Wayland, and membership of the `input` group (to read mouse scrolling).

```bash
python3 server.py adduser yourname
```

This saves the token in `~/.local/share/tracker/config.json`. Run it again to replace the token.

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

## AI rating with an open model

On the computer with the graphics card, install [Ollama](https://ollama.com), then allow long prompts and connections from your network (`sudo systemctl edit ollama`):

```ini
[Service]
Environment="OLLAMA_HOST=0.0.0.0"
Environment="OLLAMA_CONTEXT_LENGTH=16384"
```

Ollama has no password, so do this only on a network you trust and never expose port 11434 to the internet. Then restart it and download a model, for example `ollama pull qwen3.6:35b-a3b`.

Start the server with the model's address:

```bash
TRACKER_AI_URL=http://AI-PC-ADDRESS:11434 TRACKER_MODEL=qwen3.6:35b-a3b python3 server.py run
```

Without these two settings, blocks stay "unrated" and provisional.

## Privacy

`~/.local/share/tracker` holds filtered prompts and replies, readable only by you. The filter is pattern matching and **will miss things**, such as names in sentences. Read the preview. Before anyone else uses this it needs a proper privacy notice, and text travels unencrypted between the server and the model's computer.

## Not done yet

- Claude Code is the only log reader. KDE Wayland is the only desktop.
- Testing your app counts only if its window is in `tool_apps`.
- Scrolling is noticed, but not whether you reached the end.
- Time before the first prompt of a session is not counted.
- Accounts are tokens made by hand. No web sign-in, GitHub check or real hosting.
- Git numbers come from the submitter's computer, so they are a claim, not proof.
- Activity can be faked while recording. A prompt can also try to persuade the AI rater.
- `POST /api/hide` hides a submission from the profile. There is no button or command for it.
