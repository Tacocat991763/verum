# Verum recorder

Records your work with AI tools and sends what you choose to Verum. Python 3, KDE Plasma on Wayland, and membership of the `input` group (to read mouse scrolling). Claude Code is the only AI tool it reads so far.

Copy your API key from Verum's setup page, then from this folder:

```bash
python3 tracker.py connect http://localhost:3000
```

```bash
python3 tracker.py record
```

```bash
python3 tracker.py timeline
```

```bash
python3 tracker.py submit --project yourproject
```

`submit` shows you everything first. The server has an open model rate each reply and next prompt, then keeps the numbers and not the text. The filter in `pii.py` will miss some things, so read the preview.

Code you write yourself is tracked by the usual editor plugins, set up on the same site.

Tests: `python3 -m unittest test_client`
