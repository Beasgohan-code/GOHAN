"""Video-tube source base: search → video page → stream URL.

Tube sites are a third source kind next to manga (image pages) and anime
(provider streams).  A site scraper turns a search into video-page links and
a video page into a direct stream (mp4 / m3u8).  Downloading is done by
yt-dlp in ``autoanime.services.tube``; any URL that has no site scraper falls
back to yt-dlp's generic extractor.
"""

from __future__ import annotations

import html as html_lib
import re
import urllib.parse
from dataclasses import dataclass, field

from bs4 import BeautifulSoup
from curl_cffi import requests as cr

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

MEDIA_RE = re.compile(
    r"""https?://[^\s"'<>\\]+?\.(?:m3u8|mp4)(?:\?[^\s"'<>\\]*)?|(?:file|src|source)\s*[:=]\s*["']([^"']+?\.(?:m3u8|mp4)[^"']*)["']""",
    re.I,
)
AD_HOST_RE = re.compile(
    r"adtng|greentrafsa|a-ads|exoclick|juicyads|trafficjunky|popads|propeller|hilltopads|"
    r"realsrv|tsyndicate|googletagmanager|doubleclick|adsterra|mgid|onclickads|pemsrv|magsrv",
    re.I,
)
IFRAME_RE = re.compile(r"""<iframe[^>]+src=["']([^"']+)["']""", re.I)


@dataclass
class TubeResult:
    title: str
    url: str
    source: str = ""
    source_name: str = ""
    poster: str = ""

    def as_dict(self) -> dict:
        return {
            "title": self.title, "url": self.url, "source": self.source,
            "source_name": self.source_name, "poster": self.poster,
        }


@dataclass
class ResolvedStream:
    title: str
    stream_url: str
    page_url: str
    source: str = ""
    ext: str = "mp4"
    headers: dict = field(default_factory=dict)
    kind: str = "direct"        # direct | ytdlp

    def as_dict(self) -> dict:
        return {
            "title": self.title, "stream_url": self.stream_url, "page_url": self.page_url,
            "source": self.source, "ext": self.ext, "headers": self.headers, "kind": self.kind,
        }


class TubeError(RuntimeError):
    pass


def http_get(url: str, referer: str | None = None, timeout: int = 20, **kw):
    headers = {"User-Agent": UA}
    if referer:
        headers["Referer"] = referer
    headers.update(kw.pop("headers", None) or {})
    return cr.get(url, impersonate="chrome", timeout=timeout, headers=headers, **kw)


def post_get(url: str, data: dict | None = None, referer: str | None = None, timeout: int = 20):
    headers = {"User-Agent": UA}
    if referer:
        headers["Referer"] = referer
    return cr.post(url, data=data, impersonate="chrome", timeout=timeout, headers=headers)


def clean_title(text: str) -> str:
    text = html_lib.unescape(text or "")
    text = re.sub(r"\s+", " ", text).strip()
    return text[:160] or "Untitled"


def page_title(html: str, fallback: str = "") -> str:
    m = re.search(r"<title[^>]*>(.*?)</title>", html or "", re.S | re.I)
    if m:
        return clean_title(re.sub(r"<[^>]+>", " ", m.group(1)))
    m = re.search(r'property=["\']og:title["\'][^>]+content=["\']([^"\']+)', html or "", re.I)
    if m:
        return clean_title(m.group(1))
    return clean_title(fallback)


def find_media_urls(html: str) -> list[str]:
    """All mp4 / m3u8 URLs in a page (HTML, JS strings and JSON)."""
    text = html_lib.unescape(html or "").replace("\\/", "/").replace("\\u0026", "&")
    out: list[str] = []
    for m in MEDIA_RE.finditer(text):
        url = m.group(0)
        mm = re.match(r"""(?:file|src|source)\s*[:=]\s*["']([^"']+)["']""", url, re.I)
        if mm:
            url = mm.group(1)
        if url.startswith("//"):
            url = "https:" + url
        if not url.startswith("http") or AD_HOST_RE.search(url):
            continue
        if "{{" in url or "}}" in url:
            continue
        if url not in out:
            out.append(url)
    return out


def pick_media(urls: list[str], prefer: tuple[str, ...] = ("m3u8",)) -> str:
    if not urls:
        return ""
    for kind in prefer:
        for u in urls:
            if f".{kind}" in u.lower() and "preview" not in u.lower():
                return u
    for u in urls:
        if "preview" not in u.lower():
            return u
    return urls[0]


def find_iframes(html: str, base_url: str) -> list[str]:
    out: list[str] = []
    for src in IFRAME_RE.findall(html or ""):
        src = html_lib.unescape(src).strip()
        if not src or src.startswith("about:") or src.startswith("javascript:"):
            continue
        if src.startswith("//"):
            src = "https:" + src
        src = urllib.parse.urljoin(base_url, src)
        if AD_HOST_RE.search(src) or src in out:
            continue
        out.append(src)
    return out


def parse_html(html: str) -> BeautifulSoup:
    return BeautifulSoup(html or "", "lxml")


def anchors(html: str, base_url: str) -> list[tuple[str, str, str]]:
    """[(absolute_url, anchor_text, poster)] for every <a href>."""
    soup = parse_html(html)
    out = []
    for a in soup.select("a[href]"):
        href = (a.get("href") or "").strip()
        if not href or href.startswith(("javascript:", "#", "mailto:")):
            continue
        url = urllib.parse.urljoin(base_url, href)
        text = clean_title(a.get_text(" ", strip=True) or a.get("title") or "")
        img = a.find("img")
        poster = ""
        if img is not None:
            poster = img.get("data-src") or img.get("src") or ""
            if not text or text == "Untitled":
                text = clean_title(img.get("alt") or "")
            if poster:
                poster = urllib.parse.urljoin(base_url, poster)
        out.append((url, text, poster))
    return out


def quote_url(url: str) -> str:
    """Percent-encode spaces and non-ASCII characters, keep URL syntax."""
    return urllib.parse.quote(url, safe=":/?&=%#+,;@!$'()*[]~")


class TubeSource:
    """A scraper for one tube site.

    Subclasses set ``id / name / base_url / search_url / search_re`` and may
    override ``search`` or ``parse_stream`` for site-specific players.
    """

    id: str = ""
    name: str = ""
    base_url: str = ""
    adult: bool = True
    search_url: str = ""                 # template with {q} (already url-encoded)
    search_re: str = r"/watch/|/video/|/hentai/|/episode/"
    exclude_re: str = (
        r"/(genre|genres|tag|tags|category|categories|series|videos?|hentai|uncensored|new|new-release|"
        r"about|dmca|contact|login|register|random|top|trending|popular|latest|search|terms|privacy|"
        r"my-list|account|legal|orderby|sort|page|playlists?)(/|\?|$)"
    )
    search_limit: int = 8
    prefer: tuple[str, ...] = ("m3u8",)
    hosts: tuple[str, ...] = ()

    # ------------------------------------------------------------------ search
    def matches(self, url: str) -> bool:
        host = urllib.parse.urlparse(url).netloc.lower().replace("www.", "")
        if self.hosts:
            return any(host.endswith(h) for h in self.hosts)
        base_host = urllib.parse.urlparse(self.base_url).netloc.lower().replace("www.", "")
        return host.endswith(base_host) if base_host else False

    def search(self, query: str, limit: int | None = None) -> list[TubeResult]:
        if not self.search_url:
            raise TubeError(f"{self.id}: no search URL")
        url = self.search_url.format(q=urllib.parse.quote_plus(query.strip()))
        r = http_get(url, referer=self.base_url)
        if r.status_code >= 400:
            raise TubeError(f"{self.id}: search HTTP {r.status_code}")
        limit = limit or self.search_limit
        return self._parse_search(r.text, r.url, limit)

    def _parse_search(self, html: str, page_url: str, limit: int) -> list[TubeResult]:
        out: list[TubeResult] = []
        seen: set[str] = set()
        rx = re.compile(self.search_re, re.I)
        for url, text, poster in anchors(html, page_url):
            url = url.split("#", 1)[0]
            path = urllib.parse.urlparse(url).path
            if not rx.search(url):
                continue
            if self.exclude_re and re.search(self.exclude_re, path, re.I):
                continue
            key = url.rstrip("/")
            fallback = clean_title(urllib.parse.unquote(path.rstrip("/").rsplit("/", 1)[-1].replace("-", " ")))
            title = text if text and text != "Untitled" else fallback
            if key in seen:
                # duplicate anchor (e.g. duration badge first, title second)
                if re.match(r"^[\d:. ]+$", title or ""):
                    continue
                for prev in out:
                    if prev.url.rstrip("/") == key and re.match(r"^[\d:. ]+$", prev.title or ""):
                        prev.title, prev.poster = title, poster or prev.poster
                        break
                continue
            seen.add(key)
            out.append(TubeResult(title=title, url=url, source=self.id, source_name=self.name, poster=poster))
            if len(out) >= limit:
                break
        return out

    # ----------------------------------------------------------------- resolve
    def resolve(self, url: str) -> ResolvedStream:
        r = http_get(url, referer=self.base_url)
        if r.status_code >= 400:
            raise TubeError(f"{self.id}: page HTTP {r.status_code}")
        return self.parse_stream(r.text, r.url)

    def parse_stream(self, html: str, url: str) -> ResolvedStream:
        media = find_media_urls(html)
        chosen = pick_media(media, self.prefer)
        if not chosen:
            raise TubeError(f"{self.id}: no playable stream found in the page")
        ext = "m3u8" if ".m3u8" in chosen.lower() else "mp4"
        return ResolvedStream(
            title=page_title(html, self.name), stream_url=quote_url(chosen),
            page_url=url, source=self.id, ext=ext,
            headers={"Referer": self.base_url, "User-Agent": UA},
        )

    def _resolved(self, stream_url: str, *, page_url: str, title: str = "",
                  referer: str | None = None, ext: str | None = None) -> ResolvedStream:
        stream_url = quote_url(html_lib.unescape(stream_url))
        ext = ext or ("m3u8" if ".m3u8" in stream_url.lower() else "mp4")
        return ResolvedStream(
            title=clean_title(title) if title else self.name,
            stream_url=stream_url, page_url=page_url, source=self.id, ext=ext,
            headers={"Referer": referer or self.base_url, "User-Agent": UA},
        )
