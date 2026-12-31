# Verum roadmap: ready for users by January 4, 2027

## What "ready" means

- Hand-written code is tracked in all common editors on Windows, Mac and Linux.
- AI time is tracked for all common AI coding tools on Windows, Mac and Linux, with the engagement check.
- Anyone with a Hack Club account can sign up and set it up alone.

## What we are covering

Editors: VS Code and forks (Cursor, Windsurf, VSCodium), JetBrains IDEs, Visual Studio, Xcode, Neovim and Vim, Zed, Sublime Text, Godot.

AI tools with local logs: Claude Code, Codex, Cursor, GitHub Copilot, Gemini CLI, OpenCode. Check on day 1 that each one's logs hold what we need (prompt, reply, times).

Not covered: AI websites (ChatGPT, Claude, Gemini in a browser). They keep no local logs, and we are not doing browser tracking. Say so on the site.

## Needed on day 1, or the date slips

- [x] A Windows computer and a Mac to test on, ours or a tester's (Windows VM on the Umbrel, and a MacBook)
- [ ] Access to each AI tool above, to make real logs
- [ ] Testers lined up
- [ ] Ask Hack Club what they require for collecting data from teens

## Day 1, January 1: the base

- [x] Deploy rating by pull, set up the rating machine, see real blocks rated
- [x] Split the recorder into shared code and one part per system
- [ ] Check each AI tool's logs and write down which ones work
- [ ] Turn off the AI log upload in the website's editor setup steps
- [ ] Test hand tracking in VS Code on all three systems

## Day 2, January 2: every system

- [ ] Windows recorder
- [ ] Mac recorder, including the permissions it has to ask for
- [ ] GNOME and X11 Linux, beside KDE Wayland
- [ ] Downloads that need no Python, for all three

Done when: each system records a real session.

## Day 3, January 3: every tool and editor

- [ ] A log reader for each AI tool that passed day 1
- [ ] Setup steps and a test for each editor
- [ ] Testers run it on their own machines

Done when: every tool and editor listed has one real tracked session. Anything without one is not listed as supported.

## Day 4, January 4: open

- [ ] Privacy notice and terms
- [ ] Delete-my-data, and database backups with one test restore
- [ ] Load test the server and rating machine
- [ ] Fix what testers hit
- [ ] Remove the invite list

## Biggest risks

- Testing on Windows and Mac, which can't be done from our Linux PC.
- A tool whose logs lack what we need.
- One rating machine falling behind with many users.

## After launch

- [ ] AI time on public profiles and leaderboards
- [ ] Uploading hands-on terminal time
- [ ] More timed accuracy tests
- [ ] Show hosting stays within $500 a month at the bounty's scale
