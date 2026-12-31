---
title: VS Code and VSCodium
sidebar: { icon: "/images/editor-icons/vs-code-32.webp" }
---

First put the [config file](/editors#the-config-file) in place, with your key and `sync_ai_disabled = true`.

1. Open Extensions.
2. Search for **WakaTime** and install it (extension ID `WakaTime.vscode-wakatime`).
3. Restart the editor and edit a file.

If you used Hackatime before and still have the **Hackatime Time Tracker** extension, uninstall it. Signing in through it points your config back at Hackatime.

## With the desktop app

If you use the [Verum desktop app](/ai-time#install-the-desktop-app), **Track my editor** asks you to authorize it, writes the config file (keeping the old one as `~/.wakatime.cfg.bak`) and installs the WakaTime extension in VS Code, VSCodium and VS Code Insiders, if their commands are on your `PATH`.
