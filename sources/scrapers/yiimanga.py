"""One scraper for every site that runs the YiiManga WordPress theme.

Same idea as madara.py / mangathemesia.py: one theme, many addresses, passed
in options as ``S:yiimanga/<site>``. Search lives at ``/search/?s=...``,
cards are ``.latest-item``, chapters in ``ul.chapter-list`` and pages in
``.reading-content``.
"""

from urllib.parse import quote, quote_plus, urljoin, urlparse

from bs4 import BeautifulSoup

from sources.base.scraper import Scraper
from sources.base.utils import DEAULT_MSG_FORMAT


def _clean(url: str) -> str:
    parsed = urlparse(url)
    return parsed._replace(path=quote(parsed.path)).geturl()


def _pic(img) -> str:
    if img is None:
        return ""
    for attr in ("data-lazy-src", "data-src", "data-cfsrc", "src"):
        value = (img.get(attr) or "").strip()
        if value:
            return value
    return ""


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


class YiimangaWebs(Scraper):
    def __init__(self, base_url: str = "", sf: str = "", search_param: str = "s"):
        super().__init__()
        self.url = base_url.rstrip("/") + "/"
        self.sf = sf or "yiimanga"
        self.search_param = search_param or "s"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
            "Referer": self.url,
        }

    async def search(self, query: str = ""):
        content = await self.get(f"{self.url}search/?{self.search_param}={quote_plus(query)}&page=1",
                                 headers=self.headers)
        if not content:
            return []
        bs = BeautifulSoup(content, "html.parser")
        results, seen = [], set()
        for item in bs.select(".latest-list .latest-item, .list .list-item"):
            link = (item.select_one(".latest-right a:has(h3, h4), .item-title a")
                    or item.select_one("a"))
            if link is None or not link.get("href"):
                continue
            url = urljoin(self.url, link["href"].strip())
            if url in seen:
                continue
            seen.add(url)
            img = item.select_one(".latest-left img, .item-img img, img")
            poster = _pic(img)
            results.append({
                "title": _text(link),
                "url": url,
                "poster": _clean(urljoin(self.url, poster)) if poster else None,
            })
        return results

    def _info_node(self, bs, labels):
        """The value element of a labelled info row (Author/Genres/Status…)."""
        for heading in bs.select(".main-info-list li > h5, "
                                 ".post-content_item .summary-heading > h5, "
                                 ".info-item > span.sh"):
            if _text(heading).rstrip(":").rstrip(" -").strip() in labels:
                row = heading.parent
                for child in row.find_all(recursive=False):
                    if child is heading:
                        continue
                    if "summary-heading" in (child.get("class") or []):
                        continue
                    return child
                return row
        return None

    async def get_chapters(self, data, page: int = 1):
        results = data
        content = await self.get(results["url"], headers=self.headers)
        if not content:
            return results
        bs = BeautifulSoup(content, "html.parser")
        heading = bs.select_one("h1.main-info-title, .post-title h1, .manga-detail .info h1, "
                                ".entry-title")
        if heading and _text(heading):
            results["title"] = _text(heading)
        if not results.get("poster"):
            img = bs.select_one("img.img-cover, .summary_image img, .manga-detail .poster img")
            meta = bs.select_one('meta[property="og:image"]')
            poster = _pic(img) or (meta.get("content", "").strip() if meta else "")
            if poster:
                results["poster"] = _clean(urljoin(self.url, poster))
        chapters = []
        for item in bs.select("ul.chapter-list li, ul.row-content-chapter li, .list-items li.item"):
            link = item.select_one("a[href]")
            if link is None:
                continue
            name_node = (item.select_one(".chapter-name")
                         or item.select_one(".item a > span:first-child"))
            chapters.append({
                "title": _text(name_node) or _text(link),
                "url": urljoin(self.url, link["href"].strip()),
                "group": "",
            })
        results["chapters"] = chapters
        genre_node = self._info_node(bs, ("Genres", "Genre(s)", "Géneros", "Generos"))
        if genre_node is not None:
            links = [_text(a) for a in genre_node.select("a")]
            genres = " ".join(t for t in links if t) or _text(genre_node) or "N/A"
        else:
            genres = " ".join(_text(a) for a in bs.select(".genres-content a")) or "N/A"
        status_node = self._info_node(bs, ("Status", "Estado"))
        raw_status = _text(status_node).lower() if status_node is not None else ""
        if "ongoing" in raw_status or "en curso" in raw_status:
            status = "Ongoing"
        elif "completed" in raw_status or "completado" in raw_status:
            status = "Completed"
        else:
            status = _text(status_node) or "N/A"
        summary_el = bs.select_one(".short-desc-content, .dsct, .description-summary")
        if summary_el is not None:
            bits = [_text(p) for p in summary_el.select("p, li")]
            summary = " ".join(b for b in bits if b)[:200] or _text(summary_el)[:200] or "N/A"
        else:
            summary = "N/A"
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
        for img in bs.select(".reading-content img, .read-content img"):
            src = _pic(img)
            if not src or src.startswith("data:") or "blank" in src.lower():
                continue
            full = _clean(urljoin(self.url, src))
            if full not in seen:
                seen.add(full)
                out.append(full)
        return out
