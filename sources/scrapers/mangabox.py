"""MangaBox sites (mangabats.com): modern and legacy MangaKakalot layouts.

Search is ``/search?q=`` (modern) or ``/search/story/<slug>``
(legacy); chapters come from ``{base}/api/manga/<slug>/chapters``;
chapter pages embed ``cdns``/``chapterImages`` script arrays or plain
``<img>`` lists. ``S:mangabox/<site>`` (``legacy`` option).
"""

import re
import unicodedata
from urllib.parse import quote, quote_plus, urljoin, urlparse

from bs4 import BeautifulSoup

from sources.base.scraper import Scraper
from sources.base.utils import DEAULT_MSG_FORMAT

_ARRAY = {
    "cdns": re.compile(r"cdns\s*=\s*\[([^]]+)]"),
    "backup": re.compile(r"backupImage\s*=\s*\[([^]]+)]"),
    "images": re.compile(r"chapterImages\s*=\s*\[([^]]+)]"),
}


def _clean(url: str) -> str:
    parsed = urlparse(url)
    return parsed._replace(path=quote(parsed.path)).geturl()


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


def _own_text(node) -> str:
    if node is None:
        return ""
    from bs4 import NavigableString
    return "".join(c for c in node.contents if isinstance(c, NavigableString)).strip()


def _status(value: str) -> str:
    if "Ongoing" in value:
        return "Ongoing"
    if "Completed" in value:
        return "Completed"
    return "N/A"


def _normalize(query: str) -> str:
    text = unicodedata.normalize("NFKD", query.lower())
    text = "".join(c for c in text if not unicodedata.combining(c)).replace("đ", "d")
    text = re.sub(r"[^a-z0-9]+", "_", text)
    return re.sub(r"_+", "_", text).strip("_")


def _array(text: str, pattern) -> list:
    match = pattern.search(text)
    if not match:
        return []
    out = []
    for piece in match.group(1).split(","):
        piece = piece.strip().strip('"').replace("\\/", "/").rstrip("/")
        if piece:
            out.append(piece)
    return out


class MangaBoxWebs(Scraper):
    def __init__(self, base_url: str = "", sf: str = "", legacy: bool = False):
        super().__init__()
        self.url = base_url.rstrip("/") + "/"
        self.sf = sf or "mangabox"
        self.legacy = bool(legacy)
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
            "Referer": self.url,
        }

    def _abs(self, url: str) -> str:
        return _clean(urljoin(self.url, url)) if url else ""

    def _slug(self, url: str) -> str:
        return urlparse(url).path.rstrip("/").rsplit("/", 1)[-1]

    def _cards(self, content: str):
        bs = BeautifulSoup(content, "html.parser")
        selector = (".panel_story_list .story_item, div.list-truyen-item-wrap, "
                    "div.list-comic-item-wrap" if self.legacy else "div.grid > div.group")
        results, seen = [], set()
        for item in bs.select(selector):
            link = item.select_one("h3 a") or item.select_one("a[href]")
            if link is None or not link.get("href"):
                continue
            url = urljoin(self.url, link["href"].strip())
            if url in seen:
                continue
            seen.add(url)
            img = item.select_one("img")
            poster = ""
            if img is not None:
                poster = (img.get("src") or img.get("data-src") or "").strip()
            results.append({
                "title": _text(link),
                "url": url,
                "poster": self._abs(poster) if poster else None,
            })
        return results

    async def search(self, query: str = ""):
        if self.legacy:
            url = f"{self.url}search/story/{_normalize(query)}?page=1"
        else:
            url = f"{self.url}search?q={quote_plus(query.strip())}&page=1"
        content = await self.get(url, headers=self.headers)
        return self._cards(content) if content else []

    @staticmethod
    def _label_value(scope, label: str) -> str:
        """Text after ``<label>`` in span/li/td rows (modern + legacy)."""
        for tag in scope.find_all(["span", "li", "td"]):
            if _own_text(tag).lower() == label.lower() or _text(tag).lower().startswith(label.lower() + ":"):
                sibling = tag.find_next_sibling()
                if sibling is not None and sibling.name in ("span", "td"):
                    return _text(sibling)
                text = _text(tag)
                if ":" in text:
                    return text.split(":", 1)[1].strip()
        return ""

    async def get_chapters(self, data, page: int = 1):
        results = data
        slug = self._slug(str(results.get("url") or ""))
        chapters = []
        content = await self.get(results["url"], headers=self.headers)
        if content:
            bs = BeautifulSoup(content, "html.parser")
            if self.legacy:
                main = bs.select_one("div.manga-info-top, div.panel-story-info")
            else:
                main = None
                for div in bs.select("div.relative.overflow-hidden"):
                    if div.select_one("h1"):
                        main = div
                        break
            status = "N/A"
            author = ""
            genres = []
            if main is not None:
                heading = main.select_one("h1, h2")
                if heading and _text(heading):
                    results["title"] = _text(heading)
                if self.legacy:
                    author = self._label_value(main, "author").lstrip(":").strip()
                    status = _status(self._label_value(main, "status"))
                    genres = [_text(a) for a in main.select("li a")]
                    thumb = main.select_one("div.manga-info-pic img, span.info-image img")
                else:
                    author = self._label_value(main, "Author")
                    status = _status(self._label_value(main, "Status"))
                    genres = [_text(a) for a in main.select("a[href^='/genre/']")]
                    thumb = main.select_one("img")
                if not results.get("poster") and thumb is not None:
                    poster = (thumb.get("src") or "").strip()
                    if poster:
                        results["poster"] = self._abs(poster)
            desc_el = bs.select_one(
                "div#noidungm, div#panel-story-info-description, div#contentBox" if self.legacy
                else "div.prose-summary")
            summary = ""
            if desc_el is not None:
                for h2 in desc_el.select("h2"):
                    h2.decompose()
                summary = _text(desc_el)
            alt = ""
            if self.legacy:
                alt_el = bs.select_one(".story-alternative")
                if alt_el is None:
                    row = bs.find("tr")
                    alt_el = row.select_one("h2") if row else None
                alt = re.sub(r"^Alternative\s*:\s*", "", _own_text(alt_el)) if alt_el is not None else ""
            elif main is not None:
                heading = main.select_one("h1")
                sibling = heading.find_next_sibling("p") if heading else None
                alt = _own_text(sibling) if sibling is not None else ""
                alt = re.sub(r"^Alternative\s*:\s*", "", alt)
            if alt:
                summary = (summary + "\n\nAlternative names: " + alt).strip()
            if author:
                summary = (f"Author: {author} - " + summary) if summary else f"Author: {author}"
            results["msg"] = DEAULT_MSG_FORMAT.format(
                title=results.get("title", ""), status=status,
                genres=", ".join(g for g in genres if g) or "N/A",
                summary=" ".join(summary.split())[:200] or "N/A", url=results["url"])
        if slug:
            payload = await self.get(
                f"{self.url}api/manga/{slug}/chapters?limit=-1",
                rjson=True, headers={**self.headers, "Referer": results["url"]})
            if isinstance(payload, dict) and payload.get("success"):
                block = payload.get("data") or {}
                for item in block.get("chapters") or []:
                    if not isinstance(item, dict) or not item.get("chapter_slug") or not item.get("chapter_name"):
                        continue
                    group = ""
                    name = str(item["chapter_name"]).strip()
                    if name.endswith(")") and " (" in name:
                        name, _, group = name[:-1].rpartition(" (")
                        name, group = name.strip(), group.strip()
                    chapters.append({
                        "title": name,
                        "url": f"{self.url}manga/{slug}/{item['chapter_slug']}",
                        "group": group,
                    })
        results["chapters"] = chapters
        return results

    def iter_chapters(self, data, page: int = 1):
        if not data or "chapters" not in data:
            return []
        rows = [{
            "title": card.get("title", ""),
            "url": card.get("url", ""),
            "group": card.get("group", ""),
            "manga_title": data.get("title", ""),
            "poster": data.get("poster"),
        } for card in data["chapters"] if card.get("url")]
        return rows[(page - 1) * 60:page * 60] if page != 1 else rows

    async def get_pictures(self, url, data=None):
        content = await self.get(url, headers=self.headers)
        if not content:
            return []
        bs = BeautifulSoup(content, "html.parser")
        out = []
        if bs.select_one("div[data-page]") is not None:
            for img in bs.select("div[data-page] > img"):
                src = (img.get("src") or "").strip()
                if src:
                    out.append(self._abs(src))
            return out
        scripts = "\n".join(s.get_text() for s in bs.select("script") if "cdns =" in s.get_text())
        cdns = _array(scripts, _ARRAY["cdns"]) + _array(scripts, _ARRAY["backup"])
        images = _array(scripts, _ARRAY["images"])
        if images and cdns:
            cdn = cdns[0].rstrip("/")
            return [f"{cdn}/{'/'.join(p.strip('/').split('/'))}" for p in images]
        for img in bs.select("div.container-chapter-reader > img"):
            src = (img.get("src") or "").strip()
            if src:
                out.append(self._abs(src))
        return out
