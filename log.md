# Log

## 2026-12-31

Done: merged the Verum AI side into Hackatime and ran it for the first time. Rails,
browser and recorder tests pass. One made-up block went from the recorder to the
"AI time" page, rated by a stand-in model. Fixed totals that dropped a block.

Next: try it with a real rating model, then show AI time on public profiles and
leaderboards.

Later that day: added the Verum theme, renamed the app from Hackatime and brought
over the website's front page.

Before going live: write our own terms and privacy page, check what the docs and
editor extensions point at, and try a real rating model.

Live: the Rails app replaced the Python MVP at verum.screaminbanana.hackclub.app, running
in Podman (see deploy/). Sign-up is invitation only. The old site is stopped but kept.

Next: check sign-in, make a new token, submit real work with the AI tunnel up. Then
publish this code (the footer links to the old repository) and write a privacy notice.

Ratings now run in the background: uploads wait, a job rates them (optional small model
first, big one decides), and the text is encrypted and deleted after rating or 7 days.
Also stopped upload text going into request logs. Not deployed yet.

Next: deploy, then test small models on exchanges judged by hand.

The recorder now connects with Hack Club sign-in in the browser (OAuth with PKCE), no
token to paste. Not deployed. Not yet clicked through by hand.

Next: try the sign-in by hand, deploy, then the desktop window.

Added a window for the recorder: python3 client/app.py (Tkinter, nothing to download).
Sign in, start/stop, submit with a preview. Only one recorder can run at a time.

Next: try it on real work, then package it as one file for people without Python.

Rebuilt the window as web pages in WebKit, styled like the site: sign-in first, then a
Recorder tab and a Dashboard tab (the website, which cannot call the recorder). NVIDIA
needs WebKit's DMA-BUF renderer off. Tried with made-up data, not with a real sign-in.

Next: sign in and submit real work from the app, then package it as one file.

Added "Track my editor": after its own approval the app writes ~/.wakatime.cfg and
installs the WakaTime extension in VS Code, using Hackatime's existing key endpoint.
Extension installed on GamingPC. Not deployed; no editor time received yet.

Next: deploy, press the button, edit a file and check it arrives.

First real recording showed two problems, both fixed: long replies read without scrolling
counted nothing, and sub-folders became separate projects. Not deployed yet.

The SSH tunnel to the model never could work (the server's gateway refuses forwarding).
Built rating by pull instead: deploy/rater.py asks the server for work over HTTPS.
Tried locally with a stand-in model. Not deployed; rating machine not set up.

Next: deploy, set VERUM_AI_WORKER_TOKEN, install the rater, see the 3 blocks rated.

Day 1: rating script installed as a user service on train. Recorder split into shared
code (capture.py) and KDE (kde.py). AI log check written in docs/ai-logs.md.

Next: hand tracking test on Windows and Mac, access to the other AI tools, decide on
the website's AI log upload.

Leaderboards count "coding" only. Docs rewritten for Verum. Setup no longer uses
Hackatime's installer or extension. Readers added for Copilot, Codex, Gemini CLI,
OpenCode, Cursor and Hermes; only Copilot and Hermes have been tried on real logs.
Nothing deployed.

Next: install and use Codex, Gemini CLI, OpenCode and Cursor once, check their readers,
then push and redeploy.

New cross-platform window (client/window.py), Windows and macOS recorders, and
client/build.py. The Linux package builds and passes its self-check. Windows and
Mac are untested. Next: build and test there, then change the setup page.

Project totals are now human plus AI time: the recorder uploads hands-on stretches, and
the projects list, project pages and dashboard add them to editor and AI time. The AI
time tab is unchanged. Not yet in: leaderboards, activity graphs, profiles, public APIs.

Fixed the confirmed problems from Codex's review: left-out blocks' words are removed from
other blocks, upload sends what was previewed, the server keeps only attended moments,
overlapping chats share minutes once, stopping no longer loses exchanges, blocks without a
fingerprint can be resent, same-named folders stay apart, a failing block no longer stalls
rating, Codex folders are per turn. Not deployed, and the rating machine needs the new
rater.py. Deploy before the next upload: the live server rejects the new block format.
