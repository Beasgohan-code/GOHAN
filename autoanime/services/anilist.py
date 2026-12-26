"""AniList metadata helpers (search, details, airing schedule in IST)."""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timedelta, timezone

import httpx

import config

log = logging.getLogger("autoanime.anilist")

URL = "https://graphql.anilist.co"
HEADERS = {"User-Agent": "auto-anime-bot/1.0", "Content-Type": "application/json"}

SEARCH_QUERY = """
query ($search: String, $perPage: Int) {
  Page(perPage: $perPage) {
    media(search: $search, type: ANIME, sort: SEARCH_MATCH) {
      id
      title { romaji english native }
      seasonYear season format episodes status averageScore
      genres description(asHtml: false)
      coverImage { extraLarge large color }
      bannerImage
      studios(isMain: true) { nodes { name } }
      siteUrl duration
    }
  }
}
"""

MEDIA_QUERY = """
query ($id: Int) {
  Media(id: $id, type: ANIME) {
    id idMal
    title { romaji english native }
    seasonYear season format episodes status averageScore popularity duration
    genres description(asHtml: false)
    coverImage { extraLarge large color }
    bannerImage
    studios(isMain: true) { nodes { name } }
    siteUrl
  }
}
"""

SCHEDULE_QUERY = """
query ($from: Int, $to: Int) {
  Page(page: 1, perPage: 60) {
    airingSchedules(airingAt_greater: $from, airingAt_lesser: $to, sort: TIME) {
      airingAt episode
      media {
        id
        title { romaji english }
        coverImage { large }
        siteUrl
      }
    }
  }
}
"""

_cache: dict = {}
_CACHE_TTL = 600.0


def _clean(text: str | None) -> str:
    import html
    import re
    s = html.unescape(str(text or ""))
    s = re.sub(r"<br\s*/?>", " ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def normalize_media(m: dict) -> dict:
    t = m.get("title") or {}
    title = t.get("english") or t.get("romaji") or t.get("native") or "Unknown"
    studios = ((m.get("studios") or {}).get("nodes") or [])
    cover = m.get("coverImage") or {}
    score = m.get("averageScore") or m.get("meanScore")
    return {
        "id": m.get("id"),
        "id_mal": m.get("idMal"),
        "title": title,
        "english": t.get("english") or "",
        "romaji": t.get("romaji") or "",
        "native": t.get("native") or "",
        "year": m.get("seasonYear") or (m.get("startDate") or {}).get("year"),
        "season": (m.get("season") or "").title(),
        "format": (m.get("format") or "").replace("_", " ").title(),
        "status": (m.get("status") or "").replace("_", " ").title(),
        "episodes": m.get("episodes"),
        "duration": m.get("duration"),
        "score": score,
        "genres": m.get("genres") or [],
        "synopsis": _clean(m.get("description")),
        "cover": cover.get("extraLarge") or cover.get("large") or "",
        "banner": m.get("bannerImage") or "",
        "studio": studios[0].get("name") if studios else "",
        "site_url": m.get("siteUrl") or "",
        "popularity": m.get("popularity"),
    }


async def _query(query: str, variables: dict, timeout: float = 20.0) -> dict:
    last = None
    async with httpx.AsyncClient(headers=HEADERS, timeout=timeout) as client:
        for attempt in range(3):
            try:
                r = await client.post(URL, json={"query": query, "variables": variables})
                if r.status_code == 404:
                    return {}
                if r.status_code == 429:
                    await asyncio.sleep(int(r.headers.get("Retry-After", "3")))
                    continue
                r.raise_for_status()
                return (r.json() or {}).get("data") or {}
            except Exception as exc:  # noqa: BLE001
                last = exc
                await asyncio.sleep(1 + attempt)
    log.warning("AniList query failed: %s", last)
    return {}


async def search_anime(query: str, limit: int = 8) -> list[dict]:
    data = await _query(SEARCH_QUERY, {"search": query, "perPage": limit})
    media = ((data.get("Page") or {}).get("media")) or []
    return [normalize_media(m) for m in media]


async def get_anime(anilist_id: int) -> dict | None:
    key = f"anime:{anilist_id}"
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < _CACHE_TTL:
        return hit[1]
    data = await _query(MEDIA_QUERY, {"id": int(anilist_id)})
    m = data.get("Media")
    if not m:
        return None
    meta = normalize_media(m)
    _cache[key] = (time.time(), meta)
    return meta


async def search_best_match(title: str) -> dict | None:
    """Search AniList for a title and return the best match (for synopsis etc.)."""
    key = f"best:{title.lower()}"
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < _CACHE_TTL:
        return hit[1]
    results = await search_anime(title, limit=3)
    best = results[0] if results else None
    _cache[key] = (time.time(), best)
    return best


def _ist_now() -> datetime:
    return datetime.now(timezone.utc) + timedelta(hours=config.SCHEDULE_IST_OFFSET)


async def airing_schedule(day_offset: int = 0) -> dict:
    """Airing schedule for one IST day -> {'label', 'items': [(time, title, ep, id)]}."""
    now_ist = _ist_now()
    day_start = (now_ist + timedelta(days=day_offset)).replace(hour=0, minute=0, second=0, microsecond=0)
    day_end = day_start + timedelta(days=1)
    to_utc = timedelta(hours=config.SCHEDULE_IST_OFFSET)
    frm = int((day_start - to_utc).timestamp())
    to = int((day_end - to_utc).timestamp())
    data = await _query(SCHEDULE_QUERY, {"from": frm, "to": to})
    entries = ((data.get("Page") or {}).get("airingSchedules")) or []
    items = []
    for e in entries:
        media = e.get("media") or {}
        t = media.get("title") or {}
        title = t.get("english") or t.get("romaji") or "Unknown"
        at_ist = datetime.fromtimestamp(int(e.get("airingAt") or 0), timezone.utc) + to_utc
        items.append({
            "time": at_ist.strftime("%H:%M"),
            "title": title,
            "episode": str(e.get("episode") or "?"),
            "id": media.get("id"),
            "cover": (media.get("coverImage") or {}).get("large") or "",
        })
    items.sort(key=lambda x: x["time"])
    label = day_start.strftime("%a, %d %b %Y") + (" (Today)" if day_offset == 0 else "")
    return {"label": label, "items": items}
