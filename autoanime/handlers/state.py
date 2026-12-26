"""In-memory flow state (search caches, pending inputs, latest poster renders)."""

from __future__ import annotations

import secrets
import time

ANIME_CACHE: dict[str, dict] = {}
MANGA_CACHE: dict[str, dict] = {}
TUBE_CACHE: dict[str, dict] = {}
POSTER_CACHE: dict[str, dict] = {}
PENDING: dict[int, dict] = {}
LAST_POSTER: dict[str, dict] = {}     # token -> latest Rendered (jpg/png/caption)

START_TIME = time.time()


def new_token() -> str:
    return secrets.token_hex(4)


def prune(store: dict, limit: int = 400) -> None:
    if len(store) <= limit:
        return
    for key in sorted(store, key=lambda k: store[k].get("ts", 0))[: len(store) - limit]:
        store.pop(key, None)
