# SPDX-License-Identifier: AGPL-3.0-only
"""Set up editor tracking: point the WakaTime plugin at Verum and install it in VS Code."""

import configparser
import os
import shutil
import subprocess
from pathlib import Path

EXTENSION = "WakaTime.vscode-wakatime"


def config_path():
    return Path(os.environ.get("WAKATIME_HOME") or Path.home()) / ".wakatime.cfg"


def read():
    parser = configparser.ConfigParser(interpolation=None)
    if config_path().exists():
        parser.read(config_path())
    return parser


def api_url(server):
    return f"{server}/api/hackatime/v1"


def current_url():
    """Where editor time goes now, or "" when nothing is set up."""
    parser = read()
    if not parser.has_option("settings", "api_key"):
        return ""
    return parser.get("settings", "api_url", fallback="https://api.wakatime.com/api/v1")


def write_config(server, key):
    """Keeps every other setting, and a copy of the old file."""
    path, parser = config_path(), read()
    if path.exists():
        backup = path.with_name(path.name + ".bak")
        shutil.copyfile(path, backup)
        backup.chmod(0o600)
    if not parser.has_section("settings"):
        parser.add_section("settings")
    parser.set("settings", "api_url", api_url(server))
    parser.set("settings", "api_key", key)
    # Otherwise the plugin also reads AI tools' logs, weeks back, and uploads them unasked.
    parser.set("settings", "sync_ai_disabled", "true")
    path.touch(mode=0o600)
    path.chmod(0o600)
    with open(path, "w") as f:
        parser.write(f)


def editors():
    """VS Code and its builds found on this computer, each listed once."""
    found = {}
    for name in ("code", "codium", "code-insiders"):
        command = shutil.which(name)
        if command:
            found.setdefault(os.path.realpath(command), command)
    return list(found.values())


def install():
    for command in editors():
        done = subprocess.run([command, "--install-extension", EXTENSION],
                              capture_output=True, text=True, timeout=300)
        if done.returncode:
            raise ValueError(f"Could not install the WakaTime extension: {done.stderr.strip()[-300:]}")
