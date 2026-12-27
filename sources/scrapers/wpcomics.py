"""WPComics sites: Vietnamese WordPress comic themes (xoxocomic.com).

Search is ``/<search path>?keyword=``; details carry labelled rows in
``article#item-detail``; chapters are ``li.row`` entries (paginated
on XOXO); pages are ``div.page-chapter > img`` (XOXO appends ``/all``
to the chapter URL). ``S:wpcomics/<site>``.
"""

from urllib.parse import quote, quote_plus, urljoin, urlparse

from bs4 import BeautifulSoup

from sources.base.scraper import Scraper
from sources.base.utils import DEAULT_MSG_FORMAT

_ONGOING = ("đang tiến hành", "đang cập nhật", "ongoing", "in progress", "publishing")
_COMPLETED = ("hoàn thành", "completed", "finished", "complete")
_HIATUS = ("tạm ngừng", "hiatus", "on hold", "paused")


def _clean(url: str) -> str:
    parsed = urlparse(url)
    return parsed._replace(path=quote(parsed.path)).geturl()


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


def _pic(img) -> str:
    if img is None:
        return ""
    for attr in ("data-original", "data-src", "src"):
        value = (img.get(attr) or "").strip()
        if value:
            return value
    return ""


def _status(value: str) -> str:
    text = value.strip().lower()
    if any(word in text for word in _ONGOING):
        return "Ongoing"
    if any(word in text for word in _COMPLETED):
        return "Completed"
    if any(word in text for word in _HIATUS):
        return "Hiatus"
    return "N/A"


class WpcomicsWebs(Scraper):
    def __init__(self, base_url: str = "", sf: str = "", search_path: str = "tim-truyen",
                 pages_suffix: str = ""):
        super().__init__()
        self.url = base_url.rstrip("/") + "/"
        self.sf = sf or "wpcomics"
        self.search_path = search_path.strip("/")
        self.pages_suffix = pages_suffix or ""
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
            "Referer": self.url,
        }

    def _abs(self, url: str) -> str:
        return _clean(urljoin(self.url, url)) if url else ""

    def _cards(self, content: str):
        bs = BeautifulSoup(content, "html.parser")
        results, seen = [], set()
        items = bs.select("div.items div.item") or bs.select("li.row")
        for item in items:
            link = item.select_one("h3 a") or item.select_one("a[href]")
            if link is None or not link.get("href"):
                continue
            url = urljoin(self.url, link["href"].strip())
            if url in seen:
                continue
            seen.add(url)
            img = (item.select_one("div.image a img") or item.select_one("div.image:first-of-type img")
                   or item.select_one("img"))
            poster = _pic(img) if img is not None else ""
            results.append({
                "title": _text(link),
                "url": url,
                "poster": self._abs(poster) if poster else None,
            })
        return results

    async def search(self, query: str = ""):
        url = f"{self.url}{self.search_path}?keyword={quote_plus(query)}&page=1"
        content = await self.get(url, headers=self.headers)
        return self._cards(content) if content else []

    @staticmethod
    def _row_value(scope, selector: str) -> str:
        """Value in ``<selector> p.col-xs-8`` style labelled rows."""
        holder = scope.select_one(selector) if scope else None
        if holder is None:
            return ""
        value = holder.select_one("p.col-xs-8, p")
        return _text(value) if value is not None else _text(holder)

    async def get_chapters(self, data, page: int = 1):
        results = data
        chapters = []
        current_url = str(results.get("url") or "")
        for _ in range(30):
            content = await self.get(current_url, headers=self.headers)
            if not content:
                break
            bs = BeautifulSoup(content, "html.parser")
            if _ == 0:
                heading = bs.select_one("h1.title-detail, h1")
                if heading and _text(heading):
                    results["title"] = _text(heading)
                if not results.get("poster"):
                    img = bs.select_one("div.col-image img")
                    poster = _pic(img) if img is not None else ""
                    if poster:
                        results["poster"] = self._abs(poster)
                article = bs.select_one("article#item-detail") or bs
                status = _status(self._row_value(article, "li.status"))
                author = self._row_value(article, "li.author")
                genres = [_text(a) for a in article.select("li.kind p.col-xs-8 a, li.kind a")]
                desc_el = bs.select_one("div.detail-content div.shortened")
                summary = ""
                if desc_el is None:
                    desc_el = bs.select_one("div.detail-content")
                if desc_el is not None:
                    summary = " ".join(
                        _text(p) for p in desc_el.find_all(["p", "div"]) if _text(p))[:200]
                    if not summary:
                        summary = _text(desc_el)
                alt_el = bs.select_one("h2.other-name")
                if alt_el is not None and _text(alt_el):
                    summary = (summary + "\n\nAlternative names: " + _text(alt_el)).strip()
                if author:
                    summary = (f"Author: {author} - " + summary) if summary else f"Author: {author}"
                results["msg"] = DEAULT_MSG_FORMAT.format(
                    title=results.get("title", ""), status=status,
                    genres=", ".join(g for g in genres if g) or "N/A",
                    summary=" ".join(summary.split())[:200] or "N/A", url=results["url"])
            seen = {c["url"] for c in chapters}
            for item in bs.select("div.list-chapter li.row:not(.heading)"):
                link = item.select_one("a[href]")
                if link is None or not link.get("href"):
                    continue
                url = urljoin(current_url, link["href"].strip())
                if url in seen:
                    continue
                seen.add(url)
                name = _text(link)
                title, group = name, ""
                if title.endswith(")") and " (" in title:
                    title, _, group = title[:-1].rpartition(" (")
                    title, group = title.strip(), group.strip()
                chapters.append({"title": title, "url": url, "group": group})
            nxt = bs.select_one("ul.pagination a[rel='next']")
            if nxt is None or not nxt.get("href"):
                break
            current_url = urljoin(current_url, nxt["href"].strip())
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
        target = url
        if self.pages_suffix:
            target = url.rstrip("/") + self.pages_suffix
        content = await self.get(target, headers=self.headers)
        if not content:
            content = await self.get(url, headers=self.headers)
        if not content:
            return []
        bs = BeautifulSoup(content, "html.parser")
        out, seen = [], set()
        for img in bs.select("div.page-chapter > img, li.blocks-gallery-item img"):
            src = _pic(img)
            if not src or src.startswith("data:"):
                continue
            full = self._abs(src)
            if full.startswith("http") and full not in seen:
                seen.add(full)
                out.append(full)
        return out
