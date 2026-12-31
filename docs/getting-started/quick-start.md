---
title: Quick start
---

## Sign in

Open [verum.screaminbanana.hackclub.app](https://verum.screaminbanana.hackclub.app) and sign in with Hack Club. New accounts are invite only. If your Hack Club account is not on the list, the site shows your Hack Club ID and does not create an account.

## Set up your editor

The [Setup page](https://verum.screaminbanana.hackclub.app/setup) walks you through this with a terminal command. To do it by hand:

1. Open [Settings → Setup](https://verum.screaminbanana.hackclub.app/my/settings/setup) and copy the config file shown there.
2. Save it as `~/.wakatime.cfg` (`%USERPROFILE%\.wakatime.cfg` on Windows). If you already have that file, keep a copy first.
3. Install the WakaTime plugin for your editor. See [Editor setup](/editors).
4. Restart the editor and edit a file in a project.

The lines that matter are these:

```ini title="~/.wakatime.cfg"
[settings]
api_url = https://verum.screaminbanana.hackclub.app/api/hackatime/v1
api_key = YOUR_API_KEY
sync_ai_disabled = true
```

Without `api_url`, your time goes to another service. Without `sync_ai_disabled = true`, the plugin uploads AI tools' saved history, going back weeks. Keep the API key private.

## Check that it works

Your time should show up on your [dashboard](https://verum.screaminbanana.hackclub.app) a few minutes after you edit a file. If it does not, see [Troubleshooting](/troubleshooting).

## AI time

Time with AI tools is not tracked by editor plugins on Verum. It needs the [recorder](/ai-time).
