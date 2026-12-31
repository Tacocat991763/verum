#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Build the app for the system this runs on: python3 build.py (needs pywebview and pyinstaller)."""
import os
import shutil
import sys
from pathlib import Path

import PyInstaller.__main__

HERE = Path(__file__).resolve().parent
ONLY_ON = {"win32": ["windows"], "darwin": ["mac", "Quartz"], "linux": ["kde", "gi"]}[sys.platform]

options = [str(HERE / "window.py"), "--name", "Verum", "--noconfirm", "--clean",
           "--add-data", f"{HERE / 'ui.html'}{os.pathsep}.",
           "--distpath", str(HERE / "dist"), "--workpath", str(HERE / "build"), "--specpath", str(HERE / "build")]
for module in ONLY_ON:  # imported inside functions, so PyInstaller cannot see them all
    options += ["--hidden-import", module]
if sys.platform != "linux":
    options.append("--windowed")  # no console window

PyInstaller.__main__.run(options)

# Linux systems already have these, and they are most of the size.
if sys.platform == "linux":
    for part in ("icons", "themes", "locale"):
        shutil.rmtree(HERE / "dist" / "Verum" / "_internal" / "share" / part, ignore_errors=True)
    shutil.make_archive(str(HERE / "dist" / "Verum-linux-x86_64"), "gztar", HERE / "dist", "Verum")
