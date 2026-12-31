# Verum progress

Where things stand on December 30, 2026. Verum is passive time tracking for building with AI, written for Hack Club's [AI time tracking bounty](https://news.hackclub.com/news/ai-time-tracking/). The daily notes are in [log.md](log.md) and parked ideas in [ideas.md](ideas.md).

The MVP is live at https://verum.screaminbanana.hackclub.app. Sign-in uses Hack Club Auth and is invitation only for now.

## What works

**Recording.** The recorder runs on KDE Plasma on Wayland. It notes whether a coding tool is in front, whether you are active and whether you scrolled. It never opens the keyboard device or reads window titles.

**Counting.** Each reply from the AI and your next prompt make one block, read from Claude Code's logs. Reading time counts only with evidence, such as scrolling or a short reply, and sitting AFK does not count. Hands-on work in a coding tool shows on your local timeline, with or without AI.

**Privacy.** A filter strips common secrets and personal details before anything leaves your computer. You see everything first and choose what to upload. The server does not keep your prompt or reply text.

**Trust.** A fingerprint of each block is sent as it is recorded, and the server works out the minutes itself. Edited numbers count nothing and edited text is flagged.

**AI rating.** An open model (tested with qwen3.6:35b-a3b through Ollama) judges whether your next prompt shows engagement. It gives a verdict, never a number of minutes. Rating on the live site needs a tunnel to the computer with the model, described in [deploy/README.md](deploy/README.md).

**Website.** A front page, your submissions with a button to hide them, project pages, a public profile, a reviewer page and tokens for connecting the recorder.

## How accurate it is

I timed myself with a stopwatch against the recorder.

| Round | Result | What it showed |
|---|---|---|
| 1 | 10.5 min timed, 13.2 tracked | Being AFK with Claude in front counted as reading. Fixed. |
| 2 | 30 seconds off | Browser research is not counted. A disconnecting mouse could crash the recorder. Fixed. |
| 3 | 2:41 off, nothing tracked | The round was almost all outside coding tools. |

We then tried counting browser pages whose titles matched the project. It missed too much, so it was removed. Browser time does not count.

Three short rounds by one person are not proof of accuracy.

## Not done yet

- Claude Code is the only AI tool it reads, and KDE Wayland the only desktop. The bounty needs all tools plus Windows and macOS.
- Hands-on work cannot be submitted yet.
- No leaderboard, GitHub check or privacy notice.
- A real submission of my own work on the live site has not been confirmed.

## Next

1. More timed rounds, counting only time in coding tools.
2. Submit a real project on the live site with AI rating on.
3. A reader for a second AI tool.

Later: an API so You Ship, We Ship programs can take hours straight from the Verum dashboard.
