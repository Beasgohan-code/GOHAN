"""One scraper for every site that runs the Madara WordPress manga theme.

Those sites differ only in their address, so engine.py passes the address
(and a short code) in options: ``S:madara/<site>``.
"""

import re
from urllib.parse import quote, quote_plus, urljoin, urlparse

from bs4 import BeautifulSoup

from sources.base.scraper import Scraper
from sources.base.utils import DEAULT_MSG_FORMAT


def _clean(url: str) -> str:
    parsed = urlparse(url)
    return parsed._replace(path=quote(parsed.path)).geturl()


def _pic(img) -> str:
    """The lazy-load attributes first (same priority as the other shared scrapers),
    then a plain src, then the first srcset candidate."""
    if img is None:
        return ""
    for attr in ("data-backup", "data-lazy-src", "data-src", "data-cfsrc", "data-original", "src"):
        value = (img.get(attr) or "").strip()
        if value:
            return value
    srcset = (img.get("srcset") or "").strip()
    if srcset:
        return srcset.split(",", 1)[0].strip().split(" ", 1)[0]
    return ""


class MadaraWebs(Scraper):
    def __init__(self, base_url: str = "", sf: str = ""):
        super().__init__()
        self.url = base_url.rstrip("/") + "/"
        self.sf = sf or "madara"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
            "Referer": self.url,
        }

    async def search(self, query: str = ""):
        content = await self.get(f"{self.url}?s={quote_plus(query)}", headers=self.headers)
        if not content:
            return []
        bs = BeautifulSoup(content, "html.parser")
        results, seen = [], set()
        for item in bs.select(".c-tabs-item__content, .tab-item, div.page-item-detail"):
            link = item.select_one(".post-title a, a")
            if link is None or not link.get("href"):
                continue
            url = urljoin(self.url, link["href"].strip())
            if url in seen:
                continue
            seen.add(url)
            img = item.select_one("img")
            poster = _pic(img) if img else ""
            results.append({
                "title": " ".join(link.get_text(" ", strip=True).split()),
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
        chapters = self._chapter_rows(bs)
        if not chapters:  # some Madara installs load the list by AJAX instead
            chapters = await self._ajax_chapters(results["url"], bs, content)
        results["chapters"] = chapters
        img = bs.select_one(".summary_image img")
        if img and _pic(img):
            results["poster"] = _clean(urljoin(self.url, _pic(img)))
        heading = bs.select_one(".post-title h1, .entry-title")
        if heading:
            results["title"] = " ".join(heading.get_text(" ", strip=True).split())
        genres = " ".join(a.get_text(" ", strip=True) for a in bs.select(".genres-content a")) or "N/A"
        status = "N/A"
        for row in bs.select(".post-content_item"):
            head = row.select_one("h5")
            if head and head.get_text(" ", strip=True).lower().startswith("status"):
                value = row.select_one(".manga-status, .summary-content")
                if value:
                    status = value.get_text(" ", strip=True)
        summary_el = bs.select_one(".summary__content, .description-summary")
        summary = (" ".join(summary_el.get_text(" ", strip=True).split())[:200]
                   if summary_el else "N/A")
        results["msg"] = DEAULT_MSG_FORMAT.format(
            title=results.get("title", ""), status=status, genres=genres,
            summary=summary, url=results["url"])
        return results

    def _chapter_rows(self, bs) -> list:
        anchors = (bs.select("li.wp-manga-chapter a") or bs.select(".chapter-item a")
                   or bs.select("#chapterlist a, .listing-chapters_wrap a"))
        chapters = []
        for anchor in anchors:
            href = (anchor.get("href") or "").strip()
            if not href:
                continue
            title = " ".join(anchor.get_text(" ", strip=True).split())
            group = ""
            if title.endswith(")") and " (" in title:
                title, _, group = title[:-1].rpartition(" (")
                title, group = title.strip(), group.strip()
            chapters.append({"title": title, "url": urljoin(self.url, href), "group": group})
        return chapters

    async def _ajax_chapters(self, manga_url: str, bs, content: str) -> list:
        """The ways Madara installs hide the chapter list behind AJAX."""
        headers = {**self.headers, "Referer": manga_url, "X-Requested-With": "XMLHttpRequest"}
        node = bs.select_one("[data-post-id]")
        manga_id = (node.get("data-post-id") or "").strip() if node is not None else ""
        if not manga_id:
            match = re.search(r"data-post-id=[\"']?(\d+)|post_id[\"']?\s*:\s*\"?(\d+)"
                              r"|\"manga_id\"\s*:\s*\"?(\d+)|name=[\"']manga_id[\"']\s+value=[\"'](\d+)",
                              content)
            if match:
                manga_id = next((g for g in match.groups() if g), "")
        attempts = []
        if manga_id:
            attempts.append((f"{self.url}wp-admin/admin-ajax.php",
                             {"action": "manga_get_chapters", "manga": manga_id}))
            attempts.append((f"{self.url}wp-admin/admin-ajax.php",
                             {"action": "wp-manga-get-chapters", "manga_id": manga_id, "offset": "0"}))
        attempts.append((f"{manga_url.rstrip('/')}/ajax/chapters/", {}))
        slug = urlparse(manga_url).path.rstrip("/").rsplit("/", 1)[-1]
        if slug:
            attempts.append((f"{self.url}index.php",
                             {"manga-core": slug, "manga_ajax": "1", "maction": "get_chapters"}))
        for url, data in attempts:
            try:
                response = await self.post(url, headers=headers, data=data)
            except Exception:
                continue
            if not response or not isinstance(response, str):
                continue
            chapters = self._chapter_rows(BeautifulSoup(response, "html.parser"))
            if chapters:
                return chapters
        return []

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
        imgs = (bs.select(".reading-content img") or bs.select(".page-break img")
                or bs.select("img.wp-manga-chapter-img"))
        out, seen = [], set()
        for img in imgs:
            src = _pic(img)
            if not src or src.startswith("data:") or not re.search(r"\.(jpe?g|png|webp|avif)", src, re.I):
                continue
            full = _clean(urljoin(self.url, src))
            if full not in seen:
                seen.add(full)
                out.append(full)
        return out
