---
title: Vim
sidebar: { icon: "/images/editor-icons/vim-32.webp" }
---

First put the [config file](/editors#the-config-file) in place, with your key and `sync_ai_disabled = true`.

Install [vim-wakatime](https://github.com/wakatime/vim-wakatime). With vim-plug, add this to the plugin block in `~/.vimrc`:

```vim
Plug 'wakatime/vim-wakatime'
```

Restart Vim, run `:PlugInstall`, then edit and save a file. `:WakaTimeToday` shows today's time.
