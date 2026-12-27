"""One scraper for every site that runs the MangaThemesia WordPress theme.

Like the Madara sites (madara.py) they differ only in address, passed in
options: ``S:mangathemesia/<site>``. Selectors follow the theme itself:
search at ``/manga/?title=...``, cards ``.listupd .bs .bsx``, chapters in
``div.bxcl``, pages in ``div#readerarea`` (with the ts_reader JS fallback).
"""

import base64
import json
import re
from urllib.parse import quote, quote_plus, urljoin, urlparse

from bs4 import BeautifulSoup

from sources.base.scraper import Scraper
from sources.base.utils import DEAULT_MSG_FORMAT


def _clean(url: str) -> str:
    parsed = urlparse(url)
    return parsed._replace(path=quote(parsed.path)).geturl()


def _pic(img) -> str:
    """The theme's own priority: data-lazy-src, data-src, data-cfsrc, src."""
    if img is None:
        return ""
    for attr in ("data-lazy-src", "data-src", "data-cfsrc", "src"):
        value = (img.get(attr) or "").strip()
        if value:
            return value
    return ""


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


class MangaThemesiaWebs(Scraper):
    def __init__(self, base_url: str = "", sf: str = "", directory: str = "manga"):
        super().__init__()
        self.url = base_url.rstrip("/") + "/"
        self.sf = sf or "mangathemesia"
        self.directory = directory.strip("/") or "manga"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
            "Referer": self.url,
        }

    async def search(self, query: str = ""):
        content = await self.get(f"{self.url}{self.directory}/?title={quote_plus(query)}&page=1",
                                 headers=self.headers)
        results = self._cards(content) if content else []
        if not results:  # some installs only answer the plain WordPress search
            content = await self.get(f"{self.url}?s={quote_plus(query)}", headers=self.headers)
            results = self._cards(content) if content else []
        return results

    def _cards(self, content: str):
        bs = BeautifulSoup(content, "html.parser")
        results, seen = [], set()
        for item in bs.select(".utao .uta .imgu, .listupd .bs .bsx, .listo .bs .bsx"):
            link = item.select_one("a")
            if link is None or not link.get("href"):
                continue
            url = urljoin(self.url, link["href"].strip())
            if url in seen:
                continue
            seen.add(url)
            img = item.select_one("img")
            poster = _pic(img)
            results.append({
                "title": link.get("title") or _text(link) or _text(item.select_one(".tt, h3, h2")),
                "url": url,
                "poster": _clean(urljoin(self.url, poster)) if poster else None,
            })
        return results

    async def get_chapters(self, data, page: int = 1):
        results = data
        content = await self.get(results["url"], headers=self.headers)
        if not content:
            return results
        bs = BeautifulSoup(content, "html.parser")
        box = (bs.select_one("div.bigcontent, div.animefull, div.main-info, div.postbody")
               or bs)
        heading = box.select_one(".entry-title, .ts-breadcrumb li:last-child span") \
            or bs.select_one(".entry-title")
        if heading and _text(heading):
            results["title"] = _text(heading)
        if not results.get("poster"):
            img = box.select_one(".thumbook img, .thumb img, .seriestucon img, .ims img, "
                                 "img.wp-post-image")
            meta = bs.select_one('meta[property="og:image"]')
            poster = _pic(img) or (meta.get("content", "").strip() if meta else "")
            if poster:
                results["poster"] = _clean(urljoin(self.url, poster))
        chapters = []
        for item in bs.select("div.bxcl li, div.cl li, #chapterlist li"):
            link = item.select_one("a")
            if link is None or not link.get("href"):
                continue
            name_node = item.select_one(".lch a, .chapternum")
            title = _text(name_node) or _text(link)
            chapters.append({"title": title, "url": urljoin(self.url, link["href"].strip()),
                             "group": ""})
        results["chapters"] = chapters
        genres = " ".join(_text(a) for a in box.select("div.gnr a, .mgen a, .seriestugenre a")) or "N/A"
        status = "N/A"
        info = _text(box).lower()
        for words, label in ((("ongoing", "on going", "en curso", "ativo", "publishing"), "Ongoing"),
                             (("completed", "completo", "finished"), "Completed"),
                             (("hiatus", "on hold"), "Hiatus")):
            if any(word in info for word in words):
                status = label
                break
        summary_el = box.select_one(".desc, .entry-content[itemprop=description], .entry-content")
        summary = _text(summary_el)[:200] if summary_el else "N/A"
        results["msg"] = DEAULT_MSG_FORMAT.format(
            title=results.get("title", ""), status=status, genres=genres,
            summary=summary, url=results["url"])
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
        response = await self.get(url, headers=self.headers)
        if not response:
            return []
        bs = BeautifulSoup(response, "html.parser")
        out, seen = [], set()
        for img in bs.select("div#readerarea img, #readerarea img, .reading-content img"):
            src = _pic(img)
            if not src or src.startswith("data:") or "blank" in src.lower():
                continue
            full = _clean(urljoin(self.url, src))
            if full not in seen:
                seen.add(full)
                out.append(full)
        if out:
            return out
        # Pages loaded by the ts_reader script: a base64 blob holding the image list.
        decoded = ""
        for script in bs.find_all("script", src=True):
            src = script["src"]
            if src.startswith("data:text/javascript;base64,"):
                try:
                    decoded = base64.b64decode(src.split(",", 1)[1]).decode("utf-8", "replace")
                    break
                except Exception:
                    continue
        match = re.search(r"""["']?(?:images|imageUrls)["']?\s*[:=]\s*(\[.*?\])""",
                          decoded or response, re.S)
        if match:
            try:
                for src in json.loads(match.group(1)):
                    if isinstance(src, str) and src.startswith("http"):
                        full = _clean(src)
                        if full not in seen:
                            seen.add(full)
                            out.append(full)
            except ValueError:
                pass
        return out
