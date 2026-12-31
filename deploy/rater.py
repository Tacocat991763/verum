#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""The rating machine: fetch work from the Verum server, ask a local model, send the answer back.

It only makes outgoing connections. Settings come from the environment:

    VERUM_SERVER           such as https://verum.example
    VERUM_AI_WORKER_TOKEN  the same value the server has
    VERUM_MODEL_URL        where the model listens (default http://127.0.0.1:11434)
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request

PAUSE = 30  # seconds between looks when there is nothing to do


def send(url, payload=None, token=None, timeout=60):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None if payload is None else json.dumps(payload).encode()
    with urllib.request.urlopen(urllib.request.Request(url, data, headers), timeout=timeout) as response:
        return response.read().decode()


def run_once(server, token, model_url):
    """Rates one batch. Returns how many answers were sent."""
    work = json.loads(send(f"{server}/api/internal/ratings", token=token))["work"]
    done = 0
    for item in work:
        try:
            answer = send(f"{model_url}/v1/chat/completions", item["request"], timeout=600)
            send(f"{server}/api/internal/ratings",
                 {"block_id": item["block_id"], "tier": item["tier"], "answer": answer}, token)
        except (urllib.error.URLError, OSError, ValueError, KeyError) as error:
            print(f"block {item['block_id']} failed, moving on: {error}", file=sys.stderr, flush=True)
            continue
        done += 1
        print(f"block {item['block_id']}: {item['tier']} model answered", flush=True)
    return done


def main():
    server, token = os.environ.get("VERUM_SERVER", "").rstrip("/"), os.environ.get("VERUM_AI_WORKER_TOKEN", "")
    if not server.startswith("https://") or not token:
        sys.exit("Set VERUM_SERVER (https) and VERUM_AI_WORKER_TOKEN.")
    model_url = os.environ.get("VERUM_MODEL_URL", "http://127.0.0.1:11434").rstrip("/")
    print(f"Rating for {server} with the model at {model_url}.", flush=True)
    while True:
        try:
            if run_once(server, token, model_url):
                continue
        except (urllib.error.URLError, OSError, ValueError, KeyError) as error:
            print(f"Trying again: {error}", file=sys.stderr, flush=True)
        time.sleep(PAUSE)


if __name__ == "__main__":
    main()
