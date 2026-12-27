"""FoolSlide reader sites (the classic ``div.group`` reader software).

Search is a form POST to ``/search/``; series pages list chapters in
``div.element`` rows; chapter pages embed the page list as a JS array
(``var pages = [{"url": ...}]``). Adult sections answer only after a
POST of the ``adult`` flag, so details/pages retry that way when the
plain GET shows no content. Sites differ only in address:
``S:foolslide/<site>``.
"""

import json
import re
from urllib.parse import quote, urljoin

from bs4 import BeautifulSoup, NavigableString

from sources.base.scraper import Scraper
from sources.base.utils import DEAULT_MSG_FORMAT


def _clean(url: str) -> str:
    from urllib.parse import urlparse
    parsed = urlparse(url)
    return parsed._replace(path=quote(parsed.path)).geturl()


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


class FoolSlideWebs(Scraper):
    def __init__(self, base_url: str = "", sf: str = "", modifier: str = ""):
        super().__init__()
        self.url = base_url.rstrip("/") + "/"
        self.sf = sf or "foolslide"
        self.modifier = modifier.strip("/")
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
            "Referer": self.url,
        }

    def _abs(self, url: str) -> str:
        return _clean(urljoin(self.url, url))

    async def _page(self, url: str, marker: str) -> str:
        """A reader page; adult sections need the POSTed ``adult`` flag."""
        content = await self.get(url, headers=self.headers)
        if content and marker in content:
            return content
        retry = await self.post(url, data={"adult": "true"},
                                headers={**self.headers, "Origin": self.url.rstrip("/")})
        return retry or content or ""

    async def search(self, query: str = ""):
        content = await self.post(f"{self.url}{self.modifier + '/' if self.modifier else ''}search/",
                                  data={"search": query}, headers=self.headers)
        if not content:
            return []
        bs = BeautifulSoup(content, "html.parser")
        results, seen = [], set()
        for item in bs.select("div.group"):
            link = item.select_one("a[title]") or item.select_one("a[href]")
            if link is None or not link.get("href"):
                continue
            url = urljoin(self.url, link["href"].strip())
            if url in seen:
                continue
            seen.add(url)
            img = item.select_one("img")
            poster = ""
            if img is not None:
                poster = (img.get("src") or "").replace("/thumb_", "/")
            results.append({
                "title": _text(link) or link.get("title") or "",
                "url": url,
                "poster": self._abs(poster) if poster else None,
            })
        return results

    def _info(self, bs) -> dict:
        """``<b>Author</b>: value`` rows inside ``div.info``."""
        fields = {}
        box = bs.select_one("div.info")
        if box is None:
            return fields
        for bold in box.select("b"):
            label = _text(bold).lower().rstrip(":")
            sibling = bold.next_sibling
            value = ""
            if isinstance(sibling, NavigableString):
                value = str(sibling).strip().lstrip(":").strip()
            if not value:
                continue
            if "author" in label or "autore" in label or "autor" in label:
                fields.setdefault("author", value)
            elif "artist" in label or "artista" in label:
                fields.setdefault("artist", value)
            elif any(word in label for word in ("synopsis", "description", "trama", "descripci")):
                fields.setdefault("summary", value)
        if "summary" not in fields:  # Spanish installs label it in a list item
            for item in box.select("li"):
                bold = item.select_one("b")
                if bold and _text(bold).lower().startswith("descripci"):
                    own = "".join(c for c in item.contents if isinstance(c, str)).strip()
                    own = own.lstrip(":").strip()
                    if own:
                        fields["summary"] = own
                    break
        return fields

    async def get_chapters(self, data, page: int = 1):
        results = data
        content = await self._page(results["url"], "element")
        chapters = []
        if content:
            bs = BeautifulSoup(content, "html.parser")
            heading = bs.select_one("h1.title, h1")
            if heading and _text(heading):
                results["title"] = _text(heading)
            if not results.get("poster"):
                img = bs.select_one("div.thumbnail img, table.thumb img")
                if img is not None and img.get("src"):
                    results["poster"] = self._abs(img["src"].replace("/thumb_", "/"))
            fields = self._info(bs)
            author = fields.get("author", "")
            summary = fields.get("summary", "")
            if author:
                summary = f"Author: {author}\n{summary}" if summary else f"Author: {author}"
            results["msg"] = DEAULT_MSG_FORMAT.format(
                title=results.get("title", ""), status="N/A", genres="N/A",
                summary=" ".join(summary.split())[:200] or "N/A", url=results["url"])
            for item in bs.select("div.group div.element, div.list div.element"):
                link = item.select_one("a[title]") or item.select_one("a[href]")
                if link is None or not link.get("href"):
                    continue
                title = _text(link)
                group = ""
                if title.endswith(")") and " (" in title:
                    title, _, group = title[:-1].rpartition(" (")
                    title, group = title.strip(), group.strip()
                chapters.append({
                    "title": title,
                    "url": urljoin(self.url, link["href"].strip()),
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
        content = await self._page(url, "var pages")
        if not content:
            return []
        match = re.search(r"var pages\s*=\s*(\[.*?\]);", content, re.S)
        if match:
            try:
                parsed = json.loads(match.group(1))
            except ValueError:
                parsed = None
            if isinstance(parsed, list):
                out = []
                for item in parsed:
                    if isinstance(item, dict) and item.get("url"):
                        out.append(self._abs(str(item["url"])))
                if out:
                    return out
        bs = BeautifulSoup(content, "html.parser")
        out, seen = [], set()
        for img in bs.select("img[src]"):
            src = (img.get("src") or "").strip()
            if not src or src.startswith("data:"):
                continue
            full = self._abs(src)
            if full not in seen:
                seen.add(full)
                out.append(full)
        return out
