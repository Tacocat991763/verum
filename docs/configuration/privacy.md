---
title: Privacy and data
---

This page describes what the code does. It is not a privacy policy, and Verum has not published its own yet.

## Editor plugins

A plugin sends small events called heartbeats. They can contain the file path, project, branch, language, dependencies, editor, operating system, machine name, line and cursor position, activity category and time. The server also sees your IP address and the plugin's user agent. Heartbeats do not contain the contents of your files.

To stop the plugin uploading AI tools' saved history, keep this in `~/.wakatime.cfg`:

```ini
[settings]
sync_ai_disabled = true
```

The plugin can also hide or skip things before sending them:

```ini title="~/.wakatime.cfg"
[settings]
hide_file_names = true
hide_project_folder = true
exclude =
    /private/
    \.env$
```

Related options are `hide_project_names`, `hide_branch_names` and `hide_dependencies`. See the [WakaTime CLI options](https://github.com/wakatime/wakatime-cli/blob/develop/USAGE.md). Hiding details can make your work harder to verify if you submit it to a Hack Club program.

## What stays on your computer

The recorder reads the saved logs of [the AI tools it knows](/ai-time#what-it-works-with), without changing them. The recorder keeps its files in `~/.local/share/verum`: your activity measurements, the recorded blocks including their filtered text, the timeline page, and your sign-in token.

## What the recorder uploads

While recording, it sends a fingerprint (a hash) of each new block, so the server can tell later that the block was not made up afterward. The fingerprint does not contain your text.

When you submit, after the preview, it sends for each project:

- the project name, the repository link if you give one, and counts of Git commits and changed lines;
- for each block, its times, word counts, seconds in the tool and typing, whether you scrolled, and a hash of the text;
- the text: your prompt, the AI's reply, your next prompt, and up to three earlier exchanges from the session (each shortened to 2,000 characters).

Before the text is saved for upload, a filter replaces common secrets and personal details: keys, tokens, passwords written as `name=value`, email addresses, IP addresses, phone numbers, card numbers, and your username. It works by matching patterns, so it misses some things, such as names in ordinary sentences. Read the preview. You can add words to remove in `redact_words` in `~/.local/share/verum/config.json`, before recording.

## What the server keeps

Text is kept only for a block waiting to be rated. It is encrypted, and deleted once the block is rated, or after 7 days at most. The person running the server holds the encryption key.

After that the server keeps the numbers, project name, repository link, Git counts, verdict, flags and the model's one-sentence reason, which could repeat something from the text. Site admins can see these for review. The admin review page does not show the text.

## Who can see your stats

[Settings → Privacy & Security](https://verum.screaminbanana.hackclub.app/my/settings/privacy) controls public stats lookup and whether you appear on leaderboards. Neither setting stops your editor from sending heartbeats. A shared project page can be seen by anyone with the link.

## Export and deletion

You can export your heartbeats from [Settings → Imports & Exports](https://verum.screaminbanana.hackclub.app/my/settings/imports_exports). The export does not include AI blocks.

You can request account deletion under Privacy & Security. It happens 30 days later, and you can cancel before then. It removes your AI blocks and fingerprints and marks your heartbeats as deleted. Marked heartbeats are not erased from the database. It does not touch the files on your computer.
