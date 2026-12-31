---
title: Editor setup
sidebar:
  label: Overview
---

Verum speaks the same protocol as WakaTime, so WakaTime-compatible editor plugins can send time to it. These guides follow how each plugin is installed. They have not all been tested with Verum, so check that your time arrives after setting one up.

## The config file

Most plugins share one file, `~/.wakatime.cfg` (`%USERPROFILE%\.wakatime.cfg` on Windows). [Settings → Setup](https://verum.screaminbanana.hackclub.app/my/settings/setup) shows it filled in with your API key:

```ini title="~/.wakatime.cfg"
[settings]
api_url = https://verum.screaminbanana.hackclub.app/api/hackatime/v1
api_key = YOUR_API_KEY
heartbeat_rate_limit_seconds = 30
sync_ai_disabled = true
```

Keep `sync_ai_disabled = true`. Without it, the plugin reads the saved history of your AI tools, weeks back, and uploads it without asking.

## The Setup page

The [Setup page](https://verum.screaminbanana.hackclub.app/setup) can write the config file for you. It gives you a terminal command for your operating system, with your API key filled in. The command replaces `~/.wakatime.cfg`, keeping a copy of the old one as `~/.wakatime.cfg.bak`. It does not install anything, so install the WakaTime plugin in your editor afterward.

## Guides

- [VS Code and VSCodium](/editors/vs-code)
- [Cursor](/editors/cursor)
- [Windsurf](/editors/windsurf)
- [JetBrains IDEs](/editors/jetbrains)
- [Visual Studio](/editors/visual-studio)
- [Xcode](/editors/xcode)
- [Neovim](/editors/neovim)
- [Vim](/editors/vim)
- [Zed](/editors/zed)
- [Sublime Text](/editors/sublime-text)
- [Godot](/editors/godot)

Other WakaTime plugins should read the same config file. WakaTime lists them at [wakatime.com/plugins](https://wakatime.com/plugins).
