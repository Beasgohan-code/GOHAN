"""Tube-site scrapers for the adult list (pass 3, live-verified).

Every class here answered a live search → video page → stream check and the
resolved stream downloaded through yt-dlp.  Sites whose players sit behind a
proof-of-work gate (nhplayer.com) or a dead/parked domain are not registered.
"""

from __future__ import annotations

import html as html_lib
import json
import re
import urllib.parse

from tube_sources.base import (
    ResolvedStream, TubeError, TubeResult, TubeSource, UA, anchors, clean_title,
    find_iframes, find_media_urls, http_get, page_title, pick_media,
)


# ---------------------------------------------------------------------------
# HentaiCity — direct HLS master + mobile.mp4 fallback on the video page
# ---------------------------------------------------------------------------
class HentaiCityTube(TubeSource):
    id = "hentaicity"
    name = "HentaiCity"
    base_url = "https://www.hentaicity.com/"
    search_url = "https://www.hentaicity.com/customsearch.php?view=search&search_type=video&search={q}"
    search_re = r"/video/[a-z0-9-]+\.html"
    exclude_re = r"/search/|/videos/|/galleries/"

    def parse_stream(self, html: str, url: str) -> ResolvedStream:
        h = html_lib.unescape(html)
        m = re.search(r'<source[^>]+src=["\'](https://hls\.hentaicity\.com/[^"\']+master\.m3u8[^"\']*)["\']', h)
        if not m:
            m = re.search(r'(https://hls\.hentaicity\.com/[^"\'\s<>]+master\.m3u8[^"\'\s<>]*)', h)
        if m:
            return self._resolved(m.group(1), page_url=url, title=page_title(html))
        m = re.search(r'og:video(?::secure_url|:url)?["\'][^>]+content=["\']([^"\']+\.mp4[^"\']*)["\']', h)
        if not m:
            m = re.search(r'(https://www\.hentaicity\.com/flv/[^"\'\s<>]+\.mp4)', h)
        if m:
            return self._resolved(m.group(1), page_url=url, title=page_title(html), ext="mp4")
        return super().parse_stream(html, url)


# ---------------------------------------------------------------------------
# HentaiOcean network — jsondata.mirrors → wN.hentaiocean.com/download/<vid>
# Also resolves HentaiCheeks (embeds ocean) and HentaiHaven.li (embeds ocean).
# ---------------------------------------------------------------------------
_OCEAN_JSON_RE = re.compile(r"var\s+jsondata\s*=\s*(\{.*?\})\s*;?\s*</script>", re.S)


def _ocean_parse(html: str, page_url: str, source_id: str) -> ResolvedStream | None:
    m = _OCEAN_JSON_RE.search(html)
    if not m:
        return None
    try:
        data = json.loads(m.group(1))
    except Exception:
        return None
    mirrors = data.get("mirrors") or []
    info = (data.get("info") or [{}])[0]
    title = info.get("videoname") or info.get("urlname") or "HentaiOcean"
    prefer, others = [], []
    for mir in mirrors:
        url = str(mir.get("mirrorurl") or "")
        mm = re.match(r"https?://([a-z0-9.-]*hentaiocean\.com)/play\?vid=(.+)$", url)
        if mm:
            host, vid = mm.group(1), mm.group(2)
            (prefer if host.startswith("w") else others).append((host, vid))
    for host, vid in prefer + others:
        download = f"https://{host}/download/{vid}"
        return ResolvedStream(
            title=clean_title(title) if title else "HentaiOcean",
            stream_url=urllib.parse.quote(download, safe=":/?&=%#+,;@!$'()*[]~"),
            page_url=page_url, source=source_id, ext="mp4",
            headers={"Referer": "https://hentaiocean.com/", "User-Agent": UA},
        )
    return None


class HentaiOceanTube(TubeSource):
    id = "hentaiocean"
    name = "HentaiOcean"
    base_url = "https://hentaiocean.com/"
    search_url = "https://hentaiocean.com/?s={q}"
    search_re = r"/watch/[a-z0-9-]+"
    exclude_re = r"/view/|/manhwa/|/genre/|/tag/|/upload/"

    def parse_stream(self, html: str, url: str) -> ResolvedStream:
        # watch page or embed page: jsondata may be inline; otherwise follow the embed iframe
        res = _ocean_parse(html, url, self.id)
        if res:
            res.headers["Referer"] = "https://hentaiocean.com/"
            res.headers["User-Agent"] = self._ua()
            return res
        for iframe in find_iframes(html, url):
            if "hentaiocean.com/embed/" in iframe or "hentaiocean.com/play" in iframe:
                r = http_get(iframe, referer=url)
                res = _ocean_parse(r.text, url, self.id)
                if res:
                    res.headers["Referer"] = "https://hentaiocean.com/"
                    res.headers["User-Agent"] = self._ua()
                    return res
        return super().parse_stream(html, url)

    @staticmethod
    def _ua() -> str:
        return UA


class HentaiCheeksTube(TubeSource):
    """Mirror of HentaiOcean; search runs on the ocean index and embeds ocean."""

    id = "hentaicheeks"
    name = "HentaiCheeks"
    base_url = "https://hentaicheeks.com/"
    search_url = "https://hentaiocean.com/?s={q}"
    search_re = r"/watch/[a-z0-9-]+"
    hosts = ("hentaicheeks.com", "hentaiocean.com")

    def _parse_search(self, html: str, page_url: str, limit: int) -> list[TubeResult]:
        out = []
        for r in super()._parse_search(html, page_url, limit):
            slug = r.url.rstrip("/").rsplit("/", 1)[-1]
            out.append(TubeResult(title=r.title, url=f"https://hentaicheeks.com/watch/{slug}",
                                  source=self.id, source_name=self.name, poster=r.poster))
        return out

    @staticmethod
    def _finish(res: ResolvedStream | None) -> ResolvedStream | None:
        if res:
            res.headers["Referer"] = "https://hentaiocean.com/"
            res.headers["User-Agent"] = HentaiOceanTube._ua()
        return res

    def parse_stream(self, html: str, url: str) -> ResolvedStream:
        res = self._finish(_ocean_parse(html, url, self.id))
        if res:
            return res
        slug = url.rstrip("/").rsplit("/", 1)[-1].split("?", 1)[0]
        candidates = [f for f in find_iframes(html, url) if "hentaiocean.com/embed/" in f]
        candidates += [f"https://hentaiocean.com/embed/{slug}", f"https://hentaiocean.com/watch/{slug}"]
        for cand in dict.fromkeys(candidates):
            for _attempt in range(2):
                try:
                    r = http_get(cand, referer=url)
                    res = self._finish(_ocean_parse(r.text, url, self.id))
                    if res:
                        return res
                except Exception:  # noqa: BLE001
                    continue
        return super().parse_stream(html, url)


class HentaiHavenLiTube(TubeSource):
    """HentaiHaven .li: series search, watch pages embed HentaiOcean."""

    id = "hentaihavenli"
    name = "HentaiHaven.li"
    base_url = "https://hentaihaven.li/"
    search_url = "https://hentaihaven.li/series?q={q}"
    search_re = r"/series/[a-z0-9-]+"
    exclude_re = r"/watch/|/search"
    hosts = ("hentaihaven.li",)

    def parse_stream(self, html: str, url: str) -> ResolvedStream:
        for iframe in find_iframes(html, url):
            if "hentaiocean.com/embed/" in iframe:
                r = http_get(iframe, referer=url)
                res = _ocean_parse(r.text, url, self.id)
                if res:
                    res.headers["Referer"] = "https://hentaiocean.com/"
                    res.headers["User-Agent"] = HentaiOceanTube._ua()
                    return res
        res = _ocean_parse(html, url, self.id)
        if res:
            res.headers["Referer"] = "https://hentaiocean.com/"
            res.headers["User-Agent"] = HentaiOceanTube._ua()
            return res
        # series page → first episode watch link
        for link, _text, _poster in anchors(html, url):
            if "/watch/" in link:
                r = http_get(link, referer=self.base_url)
                return self.parse_stream(r.text, link)
        return super().parse_stream(html, url)


# ---------------------------------------------------------------------------
# Hentai.sh — HLS master on edge1.hentai.sh
# ---------------------------------------------------------------------------
class HentaiShTube(TubeSource):
    id = "hentaish"
    name = "Hentai.sh"
    base_url = "https://hentai.sh/"
    search_url = "https://hentai.sh/browse?q={q}"
    search_re = r"/video/[a-z0-9-]+"
    exclude_re = r"/browse|/genre|/tag"

    def parse_stream(self, html: str, url: str) -> ResolvedStream:
        h = html_lib.unescape(html).replace("\\/", "/")
        m = re.search(r"(https://edge\d*\.hentai\.sh/v/[^\"'\s<>]+/master\.m3u8[^\"'\s<>]*)", h)
        if not m:
            m = re.search(r"(https://edge\d*\.hentai\.sh/v/[^\"'\s<>]+/preview\.mp4[^\"'\s<>]*)", h)
        if m:
            stream = re.sub(r"[\\\"'<>\s]+$", "", m.group(1))
            return self._resolved(stream, page_url=url, title=page_title(html), referer="https://hentai.sh/")
        return super().parse_stream(html, url)


# ---------------------------------------------------------------------------
# HenVids — og:video playlist.m3u8 on cdn.henvids.com
# ---------------------------------------------------------------------------
class HenVidsTube(TubeSource):
    id = "henvids"
    name = "HenVids"
    base_url = "https://henvids.com/"
    search_url = "https://henvids.com/search?q={q}"
    search_re = r"/hentai/[a-z0-9-]+"
    exclude_re = r"/(search|series|genre|tag|category|new|popular|trending)(/|$|\?)"
    hosts = ("henvids.com",)

    def parse_stream(self, html: str, url: str) -> ResolvedStream:
        m = re.search(r'(https://cdn\.henvids\.com/hentai/[^"\'\s<>]+/playlist\.m3u8)', html)
        if not m:
            m = re.search(r'(https://cdn\.henvids\.com/hentai/[^"\'\s<>]+/thumbnail\.jpg)', html)
        if m and ".m3u8" in m.group(1):
            return self._resolved(m.group(1), page_url=url, title=page_title(html), referer="https://henvids.com/")
        return super().parse_stream(html, url)


# ---------------------------------------------------------------------------
# HentaiCab — HLS on frontseat.hentaicab.com
# ---------------------------------------------------------------------------
class HentaiCabTube(TubeSource):
    id = "hentaicab"
    name = "HentaiCab"
    base_url = "https://hentaicab.com/"
    search_url = "https://hentaicab.com/?s={q}"
    search_re = r"/catalogue/[a-z0-9-]+(?:/[a-z0-9-]+)?"
    exclude_re = r"/(search|genre|tag|category|actor|studio|year)(/|$|\?)"

    def parse_stream(self, html: str, url: str) -> ResolvedStream:
        h = html_lib.unescape(html).replace("\\/", "/")
        m = re.search(r"(https://frontseat\.hentaicab\.com/[^\"'\s<>]+\.m3u8[^\"'\s<>]*)", h)
        if not m:
            m = re.search(r"(https://[a-z0-9.-]*hentaicab\.com/[^\"'\s<>]+\.m3u8[^\"'\s<>]*)", h)
        if m:
            return self._resolved(m.group(1), page_url=url, title=page_title(html), referer="https://hentaicab.com/")
        # series catalogue page → first episode page
        for link, _text, _poster in anchors(html, url):
            if "/catalogue/" in link and link.rstrip("/") != url.rstrip("/") and "-episode-" in link:
                r = http_get(link, referer=self.base_url)
                return self.parse_stream(r.text, link)
        return super().parse_stream(html, url)


# ---------------------------------------------------------------------------
# HentaiGasm — jwplayer mp4 on hgasm*.com
# ---------------------------------------------------------------------------
class HentaiGasmTube(TubeSource):
    id = "hentaigasm"
    name = "HentaiGasm"
    base_url = "https://hentaigasm.com/"
    search_url = "https://hentaigasm.com/?s={q}"
    search_re = r"https?://hentaigasm\.com/[a-z0-9-]{4,}/$"

    def resolve(self, url: str) -> ResolvedStream:
        last: Exception | None = None
        for attempt in range(2):
            try:
                r = http_get(url, referer="https://hentaigasm.com/", timeout=40)
                if r.status_code >= 400:
                    raise TubeError(f"hentaigasm: page HTTP {r.status_code}")
                return self.parse_stream(r.text, r.url)
            except Exception as exc:  # noqa: BLE001
                last = exc
        raise TubeError(f"hentaigasm: {last}")

    def parse_stream(self, html: str, url: str) -> ResolvedStream:
        h = html_lib.unescape(html).replace("\\/", "/")
        m = re.search(r"(https?://hgasm\d*\.com/[^\"'\s<>]+?\.mp4)", h)
        if m:
            return self._resolved(m.group(1), page_url=url, title=page_title(html), referer="https://hentaigasm.com/")
        return super().parse_stream(html, url)


# ---------------------------------------------------------------------------
# HMVmania — mp4 under wp-content/uploads
# ---------------------------------------------------------------------------
class HMVmaniaTube(TubeSource):
    id = "hmvmania"
    name = "HMVmania"
    base_url = "https://hmvmania.com/"
    search_url = "https://hmvmania.com/?s={q}"
    search_re = r"/video/[a-z0-9%-]+"
    exclude_re = r"/(category|tag|genre|wp-login|feed)(/|$|\?)"

    def parse_stream(self, html: str, url: str) -> ResolvedStream:
        h = html_lib.unescape(html).replace("\\/", "/")
        m = re.search(r"(https://hmvmania\.com/wp-content/uploads/[^\"'\s<>]+?\.mp4)", h)
        if m:
            return self._resolved(m.group(1), page_url=url, title=page_title(html), referer="https://hmvmania.com/")
        return super().parse_stream(html, url)


# ---------------------------------------------------------------------------
# MyHentaiMovie — <source> mp4 on myhentaimovie.com/upload/videos
# ---------------------------------------------------------------------------
class MyHentaiMovieTube(TubeSource):
    id = "myhentaimovie"
    name = "MyHentaimovie"
    base_url = "https://myhentaimovie.com/"
    search_url = "https://myhentaimovie.com/search?keyword={q}"
    search_re = r"/watch/[^/\"']+\.html"
    exclude_re = r"/(login|register|latest|videos|category|tag|actors|search)(/|$|\?)"

    def parse_stream(self, html: str, url: str) -> ResolvedStream:
        h = html_lib.unescape(html).replace("\\/", "/")
        m = re.search(r'(https://myhentaimovie\.com/upload/videos/[^"\'\s<>]+?\.mp4)', h)
        if m:
            return self._resolved(m.group(1), page_url=url, title=page_title(html), referer="https://myhentaimovie.com/")
        return super().parse_stream(html, url)


# ---------------------------------------------------------------------------
# OnlyHentaiStuff — get_file/<hash>/<id>/<id>[_720p].mp4 (skip preview/gif)
# ---------------------------------------------------------------------------
class OnlyHentaiStuffTube(TubeSource):
    id = "onlyhentaistuff"
    name = "OnlyHentaiStuff"
    base_url = "https://www.onlyhentaistuff.com/"
    search_url = "https://www.onlyhentaistuff.com/search/?q={q}"
    search_re = r"/videos/\d+/[a-z0-9-]+"
    exclude_re = r"/(latest-updates|top-rated|categories|tags|search|login|register|actors)(/|$|\?)"

    @staticmethod
    def pick_file(html: str) -> str:
        h = html_lib.unescape(html).replace("\\/", "/")
        urls = re.findall(r"https?://(?:www\.)?onlyhentaistuff\.com/get_file/[^\"'\s<>]+", h)
        cands: list[tuple[int, str]] = []
        for u in dict.fromkeys(urls):
            if "/preview" in u.lower() or u.endswith(".jpg") or u.endswith(".gif"):
                continue
            m = re.search(r"/(\d+)_(\d+)p\.mp4", u)
            score = int(m.group(2)) if m else 10      # plain <id>.mp4 can be a decoy
            cands.append((score, u))
        if not cands:
            return ""
        cands.sort(key=lambda x: x[0], reverse=True)
        return cands[0][1]

    def parse_stream(self, html: str, url: str) -> ResolvedStream:
        best = self.pick_file(html)
        if best:
            return self._resolved(best, page_url=url, title=page_title(html),
                                  referer="https://www.onlyhentaistuff.com/", ext="mp4")
        return super().parse_stream(html, url)


# ---------------------------------------------------------------------------
# HentaiPlay — fluidplayer <source src="...mp4"> on hentaiplanet.info
# ---------------------------------------------------------------------------
class HentaiPlayTube(TubeSource):
    id = "hentaiplay"
    name = "HentaiPlay"
    base_url = "https://hentaiplay.net/"
    search_url = "https://hentaiplay.net/?s={q}"
    search_re = r"https?://hentaiplay\.net/[a-z0-9-]{5,}/$"
    search_limit = 8

    def _parse_search(self, html: str, page_url: str, limit: int) -> list[TubeResult]:
        out, seen = [], set()
        rx = re.compile(self.search_re, re.I)
        for url, text, poster in anchors(html, page_url):
            if not rx.search(url):
                continue
            path = urllib.parse.urlparse(url).path.strip("/")
            if "/" in path or re.match(
                r"^(hentai|genre|tag|category|page|feed|wp-|episodes|advanced-search|upcoming|contact|dmca|about|login|register|random|request|schedule|terms|privacy|report|faq)", path
            ):
                continue
            key = url.rstrip("/")
            if key in seen:
                continue
            seen.add(key)
            if not text or text == "Untitled":
                text = clean_title(path.replace("-", " "))
            out.append(TubeResult(title=text, url=url, source=self.id,
                                  source_name=self.name, poster=poster))
            if len(out) >= limit:
                break
        return out

    def parse_stream(self, html: str, url: str) -> ResolvedStream:
        h = html_lib.unescape(html).replace("\\/", "/")
        m = re.search(r'<source[^>]+src=["\'](https?://[^"\']+?\.mp4[^"\']*)["\']', h)
        if not m:
            m = re.search(r"(https?://hentaiplanet\.info/[^\"'\s<>]+?\.mp4)", h)
        if m:
            return self._resolved(m.group(1), page_url=url, title=page_title(html), referer="https://hentaiplay.net/")
        return super().parse_stream(html, url)
