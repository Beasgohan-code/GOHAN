#!/usr/bin/env python3
"""Download N_m3u8DL-RE into ./binary (optional stream downloader).

The bot works without it (anime_sources.streamdl falls back to ffmpeg), but
N_m3u8DL-RE is faster for HLS/DASH streams.

Usage:  python scripts/fetch_binary.py
"""
from __future__ import annotations

import io
import os
import platform
import stat
import sys
import zipfile
from pathlib import Path

import requests

API = "https://api.github.com/repos/Howard20181/N_m3u8DL-RE/releases/latest"


def main() -> int:
    system = platform.system().lower()
    arch = platform.machine().lower()
    if system == "windows":
        want = ("win-x64", "N_m3u8DL-RE.exe")
    elif system == "darwin":
        want = ("osx-arm64" if arch in ("arm64", "aarch64") else "osx-x64", "N_m3u8DL-RE")
    else:
        want = ("linux-x64" if arch in ("x86_64", "amd64") else "linux-arm64", "N_m3u8DL-RE")

    r = requests.get(API, timeout=30)
    r.raise_for_status()
    assets = r.json().get("assets") or []
    pick = next((a for a in assets if want[0] in a["name"] and a["name"].endswith(".zip")), None)
    if not pick:
        print(f"No release asset for {want[0]}. Assets: {[a['name'] for a in assets]}")
        return 1

    print(f"Downloading {pick['name']} ...")
    blob = requests.get(pick["browser_download_url"], timeout=300).content
    dest = Path(__file__).resolve().parent.parent / "binary"
    dest.mkdir(exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(blob)) as zf:
        for name in zf.namelist():
            if name.endswith(want[1]):
                target = dest / want[1]
                target.write_bytes(zf.read(name))
                if os.name != "nt":
                    target.chmod(target.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
                print(f"Saved {target}")
                return 0
    print("binary not found in zip")
    return 1


if __name__ == "__main__":
    sys.exit(main())
