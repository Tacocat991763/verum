---
title: JetBrains IDEs
sidebar: { icon: "/images/editor-icons/intellij-idea-32.webp" }
---

This covers IntelliJ IDEA, PyCharm, WebStorm, CLion, GoLand, Rider, RubyMine, PhpStorm, RustRover, DataGrip, Android Studio and other IDEs built on the same platform.

First put the [config file](/editors#the-config-file) in place, with your key and `sync_ai_disabled = true`.

1. Open **Settings → Plugins → Marketplace**.
2. Search for **WakaTime** and press **Install**.
3. Restart the IDE and edit a file.

If it asks for an API key, use the one from your config file. The prompt saves only the key, so `api_url` still has to be in `~/.wakatime.cfg`.
