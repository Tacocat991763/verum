---
title: Xcode
sidebar: { icon: "/images/editor-icons/xcode-32.webp" }
---

First put the [config file](/editors#the-config-file) in place, with your key and `sync_ai_disabled = true`.

Hack Club's `xcode-hackatime` is a background agent made for Hackatime. It takes its settings from `~/.wakatime.cfg`, but it has not been tested with Verum.

```bash
curl -fsSL https://raw.githubusercontent.com/hackclub/xcode-hackatime/main/install.sh | bash
```

macOS asks you to allow it under **System Settings → Privacy & Security → Accessibility**. Then edit a file in Xcode and check your dashboard. `~/.wakatime/xcode-hackatime doctor` checks the setup.
