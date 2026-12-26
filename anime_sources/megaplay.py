# ============================================================================
#  Anikoto + AnimeSalt providers (ported from abhinai2244/AniwatchTvdl, GPL-3.0)
# ============================================================================
#  Both sites sit behind the megaplay player. The site clients and the
#  megaplay resolver are vendored in ``cantarella/scraper/`` (base.py,
#  anikoto.py, animesalt.py) with the original license kept in LICENSES/.
#  This module adapts them to the AnimeDL BaseProvider interface.
# ============================================================================

from __future__ import annotations

from anime_sources.base import (
    BaseProvider, Episode, ResolvedEpisode, SearchResult, SourceError, Stream,
)

ANIKOTO_BASE = "https://anikototv.to"
ANIMESALT_BASE = "https://animesalt.to"


class _MegaPlayProvider(BaseProvider):
    scheme = "anikoto"
    base = ANIKOTO_BASE
    client_cls = None

    def __init__(self):
        if self.client_cls is None:
            from cantarella.scraper.anikoto import AnikotoClient as _C
            self.client_cls = _C
        self.client = self.client_cls(timeout=30)

    # -- interface ----------------------------------------------------------
    def search(self, query: str) -> list:
        results = self.client.search(query, limit=24)
        out = []
        for r in results:
            slug = r.get("slug") or ""
            if not slug:
                continue
            out.append(SearchResult(
                id=slug, title=r.get("title") or slug, provider=self.id,
                type=r.get("type") or "TV",
            ))
        return out

    def episodes(self, anime_id: str) -> list:
        url = anime_id if str(anime_id).startswith("http") else f"{self.base}/watch/{anime_id}"
        meta = self.client.watch_meta(url)
        eps = self.client.episodes(meta["anime_id"])
        slug = meta.get("slug") or str(anime_id)
        return [
            Episode(
                number=str(e.get("num")),
                url=f"{self.scheme}://{slug}/{e.get('num')}",
                title=e.get("title") or f"Episode {e.get('num')}",
                data_id=str(e.get("ep_id") or ""),
            )
            for e in eps
        ]

    def resolve(self, url: str, audio: str = "sub") -> ResolvedEpisode:
        from urllib.parse import urlparse
        rest = url.split("://", 1)[-1]
        slug, _, ep_num = rest.partition("/")
        ep_num = ep_num.split("?", 1)[0]
        try:
            meta = self.client.watch_meta(f"{self.base}/watch/{slug}")
            eps = self.client.episodes(meta["anime_id"])
        except Exception as exc:  # noqa: BLE001
            raise SourceError(f"{self.name}: {exc}") from exc
        if not eps:
            raise SourceError(f"{self.name}: no episodes listed")
        ep = next((e for e in eps if str(e.get("num")) == str(ep_num)), None) or eps[0]

        streams, tracks = [], []
        for kind in ([audio] if audio in ("sub", "dub") else ["sub", "dub"]):
            src = self._first_source(ep, kind)
            if not src:
                continue
            headers = {"Referer": src.get("referer") or "https://megaplay.buzz/"}
            streams.append(Stream(
                url=src["file"], quality="auto", audio=kind, headers=headers,
            ))
            if not tracks and src.get("tracks"):
                tracks = src["tracks"]
        if not streams:
            raise SourceError(f"{self.name}: no playable stream for episode {ep.get('num')}")
        subs = []
        for t in tracks or []:
            if t.get("file") or t.get("url"):
                if (t.get("kind") or "").lower() in ("", "captions", "subtitles"):
                    subs.append(t.get("file") or t.get("url"))
        return ResolvedEpisode(
            title=meta.get("title") or slug,
            ep_num=str(ep.get("num")),
            streams=streams,
            subtitles=subs,
        )

    def _first_source(self, ep: dict, kind: str):
        ids = ep.get("ids") or ep.get("ep_id")
        if not ids:
            return None
        try:
            servers = self.client.servers(ids, kind)
        except Exception:  # noqa: BLE001
            servers = []
        for srv in servers:
            if srv.get("type") != kind:
                continue
            try:
                embed = self.client.embed(srv["link_id"])
                src = self.client.sources(embed)
                if src.get("file"):
                    return src
            except Exception:  # noqa: BLE001
                continue
        return None


class AnikotoProvider(_MegaPlayProvider):
    id = "anikoto"
    name = "Anikoto"
    scheme = "anikoto"
    base = ANIKOTO_BASE

    def __init__(self):
        from cantarella.scraper.anikoto import AnikotoClient
        self.client_cls = AnikotoClient
        super().__init__()


class AnimeSaltProvider(_MegaPlayProvider):
    id = "animesalt"
    name = "AnimeSalt"
    scheme = "animesalt"
    base = ANIMESALT_BASE

    def __init__(self):
        from cantarella.scraper.animesalt import AnimeSaltClient
        self.client_cls = AnimeSaltClient
        super().__init__()
