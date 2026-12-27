"""Anime source registry + unified search/episodes (AnimeDL multi-source engine)."""

from __future__ import annotations

import asyncio
import logging
import time

import config
from anime_sources import search_provider
from anime_sources.base import SOURCE_NAMES, get_provider

# Short TTL cache for search/episode results.
_CACHE: dict[str, tuple[float, object]] = {}
_CACHE_TTL = 120.0


def _cache_get(key: str):
    item = _CACHE.get(key)
    if not item:
        return None
    ts, val = item
    if time.time() - ts > _CACHE_TTL:
        _CACHE.pop(key, None)
        return None
    return val


def _cache_set(key: str, val) -> None:
    _CACHE[key] = (time.time(), val)

log = logging.getLogger("autoanime.anime")

# Live, in-process providers that passed the pass-3 health check
# (search -> episodes -> resolve streams). animegg was re-enabled in pass 3:
# its host answers and resolves 12 episodes / 4 streams again.
ANIME_SOURCES = [
    "hianime", "anikoto", "animesalt", "animegg", "aniwave",
]


def available_anime_sources() -> list[tuple[str, str]]:
    out = []
    for sid in ANIME_SOURCES:
        name = SOURCE_NAMES.get(sid, sid.title())
        if " " in name and not name.split(" ", 1)[0].isascii():
            name = name.split(" ", 1)[1]
        out.append((sid, name))
    if config.ANIMEDL_CONSUMET_URL:
        out.append(("consumet", "Consumet"))
    if config.ANIMEDL_ANIWATCH_URL:
        out.append(("aniwatchapi", "Aniwatch API"))
    return out


async def _search_one(provider_id: str, query: str) -> list[dict]:
    try:
        return await asyncio.wait_for(
            asyncio.to_thread(search_provider, provider_id, query),
            timeout=config.ANIME_SEARCH_TIMEOUT,
        )
    except asyncio.TimeoutError:
        log.info("anime search timeout on %s", provider_id)
        return []
    except Exception as exc:  # noqa: BLE001
        log.info("anime search failed on %s: %s", provider_id, exc)
        return []


async def search_anime(query: str, source: str = "all", limit: int | None = None) -> list[dict]:
    """Search one or all providers. Returns [{title, id, provider, type}]."""
    query = str(query or "").strip()
    if not query:
        return []
    cache_key = f"search:{source}:{query}:{limit}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached
    limit = limit or config.MAX_RESULTS
    providers = [source] if source and source != "all" else [s for s, _ in available_anime_sources()]
    tasks = [_search_one(pid, query) for pid in providers]
    chunks = await asyncio.gather(*tasks, return_exceptions=True)

    results, seen = [], set()
    for pid, chunk in zip(providers, chunks):
        if isinstance(chunk, Exception):
            continue
        for r in chunk or []:
            key = (r.get("provider", pid), r.get("id"))
            if not r.get("id") or key in seen:
                continue
            seen.add(key)
            results.append({
                "title": r.get("title") or "Unknown",
                "id": f"{pid}:{r.get('id')}",
                "provider": pid,
                "type": r.get("type") or pid,
            })
    out = results[:limit]
    _cache_set(cache_key, out)
    return out


async def get_episodes(provider_id: str, anime_id: str) -> list[dict]:
    """List episodes for one provider anime -> [{number, url, title}]."""
    raw_id = anime_id.split(":", 1)[1] if anime_id.startswith(f"{provider_id}:") else anime_id

    def work():
        provider = get_provider(provider_id)
        eps = provider.episodes(raw_id)
        return [
            {"number": str(e.number), "url": e.url, "title": e.title or f"Episode {e.number}"}
            for e in eps
        ]

    cache_key = f"eps:{provider_id}:{anime_id}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached
    eps = None
    last_exc: Exception | None = None
    for attempt in (1, 2):
        try:
            eps = await asyncio.wait_for(asyncio.to_thread(work), timeout=45)
            last_exc = None
            break
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            if attempt == 1:
                log.info("episode list retry %s/%s: %s", provider_id, raw_id, exc)
                await asyncio.sleep(0.5)
    if last_exc is not None or eps is None:
        log.warning("episode list failed %s/%s: %s", provider_id, raw_id, last_exc)
        return []
    try:
        eps.sort(key=lambda e: float(e["number"]))
    except ValueError:
        pass
    _cache_set(cache_key, eps or [])
    return eps or []


def provider_display(provider_id: str) -> str:
    for sid, name in available_anime_sources():
        if sid == provider_id:
            return name
    return provider_id.title()
