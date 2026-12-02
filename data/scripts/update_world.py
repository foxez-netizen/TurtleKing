#!/usr/bin/env python3
"""
Refresh data + regenerate pages for the 7 non-Korean games in one shot.

Unlike update_kr645.py, these games' fetch_<key>.py scripts don't do their
own "is there anything new" check - they just re-fetch and rebuild the full
dataset each time (cheap enough given the source sizes). This script simply
runs all 7, then regenerates every draws/numbers page. The GitHub Actions
workflow decides whether anything actually changed via `git status`, not
via this script's output.

A failing source must not block the rest of the pipeline (Korea 6/45
commit, sitemaps). So each game runs independently: if its fetch script
fails, or it produces fewer draws than we already had (source broke or
returned a partial page), that game's previous data files are restored and
a GitHub Actions warning is emitted. The other games are still updated.
"""
import json
import subprocess
import sys
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
GAMES = ["powerball", "megamillions", "euromillions", "uklotto", "loto6", "auspowerball", "superenalotto"]


def data_files(key):
    return [f"{ROOT}/data/{key}.json", f"{ROOT}/data/{key}-draws.json"]


def snapshot(key):
    snap = {}
    for path in data_files(key):
        if os.path.exists(path):
            with open(path, "rb") as f:
                snap[path] = f.read()
    return snap


def restore(snap):
    for path, content in snap.items():
        with open(path, "wb") as f:
            f.write(content)


def count_draws(content):
    try:
        draws = json.loads(content)
        return len(draws) if isinstance(draws, list) else 0
    except (ValueError, TypeError):
        return 0


def refresh_game(key):
    """Run one game's fetch; on any failure keep the previous data. Returns True if updated."""
    snap = snapshot(key)
    draws_path = data_files(key)[1]
    try:
        subprocess.run([sys.executable, f"{ROOT}/data/scripts/fetch_{key}.py"], check=True)
        before = count_draws(snap.get(draws_path, b"[]"))
        with open(draws_path, "rb") as f:
            after = count_draws(f.read())
        if after == 0 or after < before:
            raise RuntimeError(f"draw count dropped {before} -> {after}")
        return True
    except Exception as e:  # noqa: BLE001 - any failure means "keep old data"
        restore(snap)
        print(f"::warning title={key} fetch failed::{key}: {e} - kept previous data")
        return False


def main():
    failed = []
    for key in GAMES:
        print(f"--- fetching {key} ---")
        if not refresh_game(key):
            failed.append(key)
    if failed:
        print(f"WARNING: kept previous data for: {', '.join(failed)}")

    print("--- regenerating world pages ---")
    subprocess.run([sys.executable, f"{ROOT}/data/scripts/generate_world_pages.py"], check=True)


if __name__ == "__main__":
    main()
