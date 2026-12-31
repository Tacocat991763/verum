---
title: Troubleshooting
sidebar:
  icon: life-buoy
  order: 6
---

## Editor time does not show up

- Open `~/.wakatime.cfg` and check that `api_url` is `https://verum.screaminbanana.hackclub.app/api/hackatime/v1`. If it names hackatime.hackclub.com or wakatime.com, your time is going there. Signing in through the Hackatime extension, or running Hackatime's own setup, changes it.
- Check that `api_key` matches the one in [Settings → Setup](https://verum.screaminbanana.hackclub.app/my/settings/setup).
- Restart the editor, then edit a file. Allow a few minutes.
- Add `debug = true` under `[settings]`, try again and read the log in `~/.wakatime/`. Remove the line afterward.

If a plugin is stuck initializing on Windows, check whether antivirus software has quarantined the program it downloads into `%USERPROFILE%\.wakatime`.

## AI history was uploaded

Add `sync_ai_disabled = true` under `[settings]` in `~/.wakatime.cfg`. This stops further uploads. It does not remove what was already sent.

## The recorder will not start

- "Verum can only record on KDE Plasma with Wayland so far" means your desktop is not supported.
- "Verum is already recording" means another copy is running. Stop it first.
- "Cannot read mouse" means your user is not yet in the `input` group. Log out and back in after adding it.

The desktop app writes the recorder's output to `~/.local/share/verum/recorder.log`.

## No AI time, or less than expected

- Only Claude Code is supported. The readers for [other tools](/ai-time#what-it-works-with) are experimental.
- You must be recording when you read the reply and send your next prompt. An exchange counts only once you have sent that next prompt.
- The coding tool must be the front window. See `tool_apps` under [what gets counted](/ai-time#what-gets-counted).
- Time shows on the site only after you submit it.

## Signing in

New accounts are invite only. The recorder's sign-in waits 5 minutes for you to approve it in the browser, then gives up.

## Something else

Check the [open issues](https://github.com/Tacocat991763/verum/issues) on GitHub.
