"""One scraper for the manga sites that moved to the new shared platform.

MangaKakalot, Manganato, Manganelo and ManhwaClan all ended up on the same
new software (MangaGoku, SaiyanManga, ManhwaFan): series live at
/manga/<slug>, chapters at /manga/<slug>/chapter-<n>, page images under
/<slug>/<chapter>/<page>.webp on an image host, and search answers at
/search/story/<query_with_underscores>. The sites differ only in address,
so engine.py passes it in options: ``S:goku/<site>``.

Entries are recognised by their link shape rather than CSS classes, which
change between skins: an anchor to /manga/<slug> together with its cover.
"""

import re
from urllib.parse import quote_plus, urljoin, urlparse

from bs4 import BeautifulSoup

from sources.base.scraper import Scraper
from sources.base.utils import DEAULT_MSG_FORMAT

_MANGA = re.compile(r"/manga/[^/\s]+/?$")
_CHAPTER = re.compile(r"/chapter-([0-9]+(?:-[0-9]+)?)/?$")
_PAGE = re.compile(r"^/[^/\s]+/[^/\s]+/\d+\.(?:webp|jpe?g|png)(?:\?.*)?$", re.I)


def _pic(img) -> str:
    return ((img.get("data-src") or img.get("src") or "").strip()) if img else ""


def _label_score(text: str) -> int:
    """How chapter-like an anchor label looks: 'Ch. 12' beats 'Latest: Ch. 12' beats 'Start Reading'."""
    if re.match(r"ch\.?\s*\d", text.lower()):
        return 2
    return 1 if re.search(r"\d", text) else 0


class GokuWebs(Scraper):
    def __init__(self, base_url: str = "", sf: str = ""):
        super().__init__()
        self.url = base_url.rstrip("/") + "/"
        self.sf = sf or "goku"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
            "Referer": self.url,
        }

    def _cards(self, bs) -> list[dict]:
        results, seen = [], set()
        for anchor in bs.find_all("a", href=True):
            if not _MANGA.search(urlparse(anchor["href"]).path):
                continue
            url = urljoin(self.url, anchor["href"])
            if url in seen:
                continue
            img = anchor.find("img") or anchor.find_previous("img")
            title = (anchor.get_text(" ", strip=True) or anchor.get("title") or ""
                     or (img.get("alt") if img else ""))
            if not title:
                continue
            seen.add(url)
            results.append({"title": title, "url": url, "poster": _pic(img) or None})
        return results

    async def search(self, query: str = ""):
        word = quote_plus(query.strip().replace(" ", "_"))
        for path in (f"search/story/{word}", f"?s={quote_plus(query)}"):
            content = await self.get(urljoin(self.url, path), headers=self.headers)
            if not content:
                continue
            found = self._cards(BeautifulSoup(content, "html.parser"))
            if found:
                return found
        return []

    async def get_chapters(self, data, page: int = 1):
        results = data
        content = await self.get(results["url"], headers=self.headers)
        chapters = []
        if content:
            bs = BeautifulSoup(content, "html.parser")
            by_url: dict[str, dict] = {}
            for anchor in bs.find_all("a", href=True):
                match = _CHAPTER.search(urlparse(anchor["href"]).path)
                if not match:
                    continue
                url = urljoin(self.url, anchor["href"])
                parts = [part for part in
                         (s.get_text(" ", strip=True) for s in anchor.find_all(["span", "div"])) if part]
                label = parts[0] if parts else anchor.get_text(" ", strip=True)
                if not re.search(r"\d", label):
                    label = f"Chapter {match.group(1).replace('-', '.')}"
                old = by_url.get(url)
                if old is None or _label_score(label) > _label_score(old["title"]):
                    by_url[url] = {"title": label, "url": url,
                                   "manga_title": results.get("title", ""),
                                   "poster": results.get("poster")}
            chapters = list(by_url.values())
            genres = ", ".join(a.get_text(" ", strip=True) for a in bs.find_all("a", href=True)
                               if "/genre/" in urlparse(a["href"]).path)
            status = re.search(r"\b(Ongoing|Completed|Complete|Hiatus)\b", bs.get_text(" ", strip=True))
            summary = ""
            for para in bs.find_all("p"):
                text = para.get_text(" ", strip=True)
                if len(text) > 80:
                    summary = text
                    break
            if not results.get("poster"):
                for img in bs.find_all("img"):
                    if "/thumb/" in _pic(img):
                        results["poster"] = _pic(img)
                        break
            results["msg"] = DEAULT_MSG_FORMAT.format(
                title=results.get("title", ""),
                status=status.group(1) if status else "N/A",
                genres=genres or "N/A",
                summary=summary[:400] or "N/A",
                url=results.get("url", ""))
        results["chapters"] = chapters
        return results

    def iter_chapters(self, data, page: int = 1):
        rows = data.get("chapters") or []
        return rows[(page - 1) * 60:page * 60] if page != 1 else rows

    async def get_pictures(self, url, data=None):
        content = await self.get(url, headers=self.headers)
        if not content:
            return []
        bs = BeautifulSoup(content, "html.parser")
        links, seen = [], set()
        for img in bs.find_all("img"):
            src = urljoin(self.url, _pic(img)) if _pic(img) else ""
            path = urlparse(src).path
            if not src or src in seen or "/thumb/" in path or not _PAGE.search(path):
                continue
            seen.add(src)
            links.append(src)
        return links
