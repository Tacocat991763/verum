---
title: Neovim
sidebar: { icon: "/images/editor-icons/neovim-32.webp" }
---

First put the [config file](/editors#the-config-file) in place, with your key and `sync_ai_disabled = true`.

Install [vim-wakatime](https://github.com/wakatime/vim-wakatime). With lazy.nvim:

```lua
{ "wakatime/vim-wakatime", lazy = false },
```

With the built-in plugin manager on Neovim 0.12 or newer:

```lua
vim.pack.add({ "https://github.com/wakatime/vim-wakatime" })
```

Restart Neovim, edit and save a file, then run `:WakaTimeToday`.
