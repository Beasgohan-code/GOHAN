"""Tube source registry + generic yt-dlp fallback (pass 3).

``TUBE_SOURCES`` holds every registered tube scraper.  ``search_tube`` fans a
query out over the registered sites; ``resolve_tube`` resolves a video page
with its site scraper, or with the generic yt-dlp extractor when the URL has
no site scraper.
"""

from __future__ import annotations

import logging
import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed

from tube_sources.base import (
    TubeError, TubeResult, TubeSource, ResolvedStream, UA, anchors, clean_title,
    find_iframes, find_media_urls, http_get, page_title, pick_media,
)
from tube_sources.sites import (
    HentaiCabTube, HentaiCheeksTube, HentaiCityTube, HentaiGasmTube,
    HentaiHavenLiTube, HentaiOceanTube, HentaiPlayTube, HentaiShTube,
    HenVidsTube, HMVmaniaTube, MyHentaiMovieTube, OnlyHentaiStuffTube,
)

log = logging.getLogger("tube_sources")

_CLASSES = [
    HentaiCityTube, HentaiOceanTube, HentaiCheeksTube, HentaiHavenLiTube,
    HentaiShTube, HenVidsTube, HentaiCabTube, HentaiGasmTube, HMVmaniaTube,
    MyHentaiMovieTube, OnlyHentaiStuffTube, HentaiPlayTube,
]

TUBE_SOURCES: dict[str, TubeSource] = {cls.id: cls() for cls in _CLASSES}
TUBE_SOURCE_IDS = list(TUBE_SOURCES)


def list_tube_sources() -> list[dict]:
    return [{"id": s.id, "name": s.name, "adult": s.adult, "base_url": s.base_url}
            for s in TUBE_SOURCES.values()]


def source_name(sid: str) -> str:
    src = TUBE_SOURCES.get(sid)
    return src.name if src else "yt-dlp"


def get_tube_source(sid: str) -> TubeSource:
    src = TUBE_SOURCES.get(sid)
    if not src:
        raise KeyError(f"unknown tube source: {sid}")
    return src


def source_for_url(url: str) -> TubeSource | None:
    for src in TUBE_SOURCES.values():
        try:
            if src.matches(url):
                return src
        except Exception:  # noqa: BLE001
            continue
    return None


# ---------------------------------------------------------------------------
# generic yt-dlp fallback
# ---------------------------------------------------------------------------
def _ytdlp_info(url: str, referer: str | None = None) -> dict | None:
    try:
        import yt_dlp
    except Exception:  # noqa: BLE001
        return None
    opts = {
        "quiet": True, "no_warnings": True, "skip_download": True,
        "noplaylist": True, "socket_timeout": 20,
        "extractor_args": {"generic": {"impersonate": "chrome"}},
        "http_headers": {"User-Agent": UA, **({"Referer": referer} if referer else {})},
    }
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
        if info and info.get("entries"):
            info = next((e for e in info["entries"] if e), None)
        return info
    except Exception as exc:  # noqa: BLE001
        log.debug("generic yt-dlp failed for %s: %s", url, exc)
        return None


def resolve_generic(url: str) -> ResolvedStream:
    """Resolve any page/URL with yt-dlp's generic extractor.

    Order: the page itself (yt-dlp knows hundreds of embed extractors), then
    direct mp4/m3u8 URLs found in the HTML, then non-ad iframes.
    """
    info = _ytdlp_info(url)
    if info:
        title = clean_title(str(info.get("title") or page_title("", url)))
        ext = str(info.get("ext") or "mp4")
        # direct URL info (generic on a media URL) → download that URL
        if info.get("url") == url or info.get("_type") == "url":
            return ResolvedStream(title=title, stream_url=url, page_url=url,
                                  source="generic", ext=ext, kind="ytdlp")
        if info.get("webpage_url") == url or info.get("id"):
            return ResolvedStream(title=title, stream_url=url, page_url=url,
                                  source=info.get("extractor_key", "generic").lower(),
                                  ext=ext, kind="ytdlp")
    try:
        r = http_get(url, timeout=20)
        html = r.text
        title = page_title(html)
        media = [m for m in find_media_urls(html)]
        chosen = pick_media(media)
        if chosen:
            ext = "m3u8" if ".m3u8" in chosen.lower() else "mp4"
            return ResolvedStream(title=title, stream_url=chosen, page_url=url,
                                  source="generic", ext=ext,
                                  headers={"Referer": url, "User-Agent": UA})
        for iframe in find_iframes(html, url)[:4]:
            info = _ytdlp_info(iframe, referer=url)
            if info:
                return ResolvedStream(
                    title=clean_title(str(info.get("title") or title)), stream_url=iframe,
                    page_url=url, source="generic", ext=str(info.get("ext") or "mp4"), kind="ytdlp",
                    headers={"Referer": url, "User-Agent": UA},
                )
            ir = http_get(iframe, referer=url, timeout=15)
            sub = pick_media(find_media_urls(ir.text))
            if sub:
                ext = "m3u8" if ".m3u8" in sub.lower() else "mp4"
                return ResolvedStream(title=title, stream_url=sub, page_url=url, source="generic",
                                      ext=ext, headers={"Referer": iframe, "User-Agent": UA})
    except Exception as exc:  # noqa: BLE001
        raise TubeError(f"generic resolve failed: {exc}") from exc
    raise TubeError("generic resolve found no playable stream (yt-dlp generic extractor)")


# ---------------------------------------------------------------------------
# public API
# ---------------------------------------------------------------------------
def resolve_tube(url: str, source_id: str | None = None) -> ResolvedStream:
    """Resolve a video page to a stream. Falls back to generic yt-dlp."""
    url = (url or "").strip()
    if not url:
        raise TubeError("empty tube URL")
    src = TUBE_SOURCES.get(source_id or "") or source_for_url(url)
    if src is not None:
        try:
            res = src.resolve(url)
            if res and res.stream_url:
                return res
        except Exception as exc:  # noqa: BLE001
            log.info("tube scraper %s failed for %s: %s — trying generic", src.id, url, exc)
    return resolve_generic(url)


def search_tube(query: str, sources: list[str] | None = None,
                 limit_per_source: int = 4, timeout: float = 25.0) -> list[TubeResult]:
    """Search every registered tube source (or the given subset) in parallel."""
    query = (query or "").strip()
    if not query:
        return []
    ids = [s for s in (sources or TUBE_SOURCE_IDS) if s in TUBE_SOURCES]
    results: list[TubeResult] = []

    def one(sid: str) -> list[TubeResult]:
        try:
            return TUBE_SOURCES[sid].search(query, limit=limit_per_source)
        except Exception as exc:  # noqa: BLE001
            log.debug("tube search %s failed: %s", sid, exc)
            return []

    with ThreadPoolExecutor(max_workers=min(8, max(1, len(ids)))) as ex:
        futs = {ex.submit(one, sid): sid for sid in ids}
        per: dict[str, list[TubeResult]] = {}
        for fut in as_completed(futs, timeout=timeout):
            sid = futs[fut]
            try:
                per[sid] = fut.result()
            except Exception:  # noqa: BLE001
                per[sid] = []
    # interleave so the first page mixes sources
    depth = max((len(v) for v in per.values()), default=0)
    for i in range(depth):
        for sid in ids:
            items = per.get(sid) or []
            if i < len(items):
                results.append(items[i])
    return results


__all__ = [
    "TUBE_SOURCES", "TUBE_SOURCE_IDS", "TubeResult", "ResolvedStream", "TubeSource",
    "TubeError", "list_tube_sources", "get_tube_source", "source_for_url",
    "source_name", "search_tube", "resolve_tube", "resolve_generic", "http_get",
]
