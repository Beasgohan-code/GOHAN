"""MangaReader sites (manganow.to): the ``ani_detail`` theme.

Search is ``/search?keyword=``; details carry labelled info rows;
chapter ids sit in ``li[data-id]`` and the page list comes from an
AJAX endpoint returning HTML. ``S:mangareader/<site>``.
"""

from urllib.parse import quote, quote_plus, urljoin, urlparse

from bs4 import BeautifulSoup

from sources.base.scraper import Scraper
from sources.base.utils import DEAULT_MSG_FORMAT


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


def _pic(img) -> str:
    if img is None:
        return ""
    for attr in ("data-lazy-src", "data-src", "data-url", "src"):
        value = (img.get(attr) or "").strip()
        if value:
            return value
    return ""


class MangaReaderWebs(Scraper):
    def __init__(self, base_url: str = "", sf: str = ""):
        super().__init__()
        self.url = base_url.rstrip("/") + "/"
        self.sf = sf or "mangareader"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
            "Referer": self.url,
        }

    def _abs(self, url: str) -> str:
        return _clean(urljoin(self.url, url)) if url else ""

    async def search(self, query: str = ""):
        content = await self.get(
            f"{self.url}search?keyword={quote_plus(query)}&page=1", headers=self.headers)
        if not content:
            return []
        bs = BeautifulSoup(content, "html.parser")
        results, seen = [], set()
        for poster_el in bs.select(".manga_list-sbs .manga-poster"):
            link = poster_el if poster_el.name == "a" else poster_el.select_one("a[href]")
            if link is None:
                continue
            href = (link.get("href") or "").strip()
            img = link.select_one("img") or poster_el.select_one("img")
            if not href or img is None:
                continue
            url = urljoin(self.url, href)
            if url in seen:
                continue
            seen.add(url)
            poster = _pic(img)
            results.append({
                "title": (img.get("alt") or "").strip() or _text(link),
                "url": url,
                "poster": self._abs(poster) if poster else None,
            })
        return results

    async def get_chapters(self, data, page: int = 1):
        results = data
        content = await self.get(results["url"], headers=self.headers)
        chapters = []
        if content:
            bs = BeautifulSoup(content, "html.parser")
            box = bs.select_one("#ani_detail")
            status = "N/A"
            genres = []
            summary = ""
            author = ""
            artist = ""
            if box is not None:
                name_el = box.select_one(".manga-name")
                if name_el and _own_text(name_el):
                    results["title"] = " ".join(_own_text(name_el).split())
                if not results.get("poster"):
                    poster = _pic(box.select_one("img"))
                    if poster:
                        results["poster"] = self._abs(poster)
                genres = [_own_text(a) for a in box.select(".genres > a")]
                genres = [g for g in genres if g]
                summary = _own_text(box.select_one(".description"))
                alt = _own_text(box.select_one(".manga-name-or"))
                if alt and alt != results.get("title"):
                    summary = (summary + "\n\nAlternative Title: " + alt).strip()
                for item in box.select(".anisc-info > .item"):
                    head = _own_text(item.select_one(".item-head")).lower()
                    if head.startswith("author"):
                        authors, artists = [], []
                        for link in item.select("a"):
                            text = _own_text(link).replace(",", "")
                            sibling = link.next_sibling
                            sib_text = str(sibling) if sibling else ""
                            (artists if "(Art)" in sib_text else authors).append(text)
                        author = ", ".join(authors)
                        artist = ", ".join(artists)
                    elif head.startswith("status"):
                        raw = _text(item.select_one(".name")).lower()
                        status = {"ongoing": "Ongoing", "publishing": "Ongoing",
                                  "releasing": "Ongoing", "completed": "Completed",
                                  "finished": "Completed", "on-hold": "Hiatus",
                                  "on_hiatus": "Hiatus", "canceled": "Cancelled",
                                  "discontinued": "Cancelled"}.get(raw, "N/A")
            if author or artist:
                who = f"Author: {author}" if author else ""
                if artist:
                    who = (who + ", Artist: " + artist) if who else "Artist: " + artist
                summary = (who + " - " + summary) if summary else who
            results["msg"] = DEAULT_MSG_FORMAT.format(
                title=results.get("title", ""), status=status,
                genres=", ".join(genres) or "N/A",
                summary=" ".join(summary.split())[:200] or "N/A", url=results["url"])
            for item in bs.select("#en-chapters > li.chapter-item"):
                link = item.select_one("a[href]")
                if link is None:
                    continue
                href = link["href"].strip()
                cid = (item.get("data-id") or "").strip()
                name = _text(link.select_one(".name")) or _text(link)
                if not href or not name:
                    continue
                url = urljoin(self.url, href)
                if cid:
                    url = url.rstrip("#") + "#" + cid
                title, group = name, ""
                if title.endswith(")") and " (" in title:
                    title, _, group = title[:-1].rpartition(" (")
                    title, group = title.strip(), group.strip()
                chapters.append({"title": title, "url": url, "group": group, "cid": cid})
        results["chapters"] = chapters
        return results

    def iter_chapters(self, data, page: int = 1):
        if not data or "chapters" not in data:
            return []
        rows = [{
            "title": card.get("title", ""),
            "url": card.get("url", ""),
            "group": card.get("group", ""),
            "cid": card.get("cid", ""),
            "manga_title": data.get("title", ""),
            "poster": data.get("poster"),
        } for card in data["chapters"] if card.get("url")]
        return rows[(page - 1) * 60:page * 60] if page != 1 else rows

    async def get_pictures(self, url, data=None):
        cid = str((data or {}).get("cid") or urlparse(url).fragment or "")
        if not cid:
            content = await self.get(url.split("#")[0], headers=self.headers)
            if not content:
                return []
            bs = BeautifulSoup(content, "html.parser")
            holder = bs.select_one("div[data-reading-id]")
            cid = (holder.get("data-reading-id") or "").strip() if holder else ""
        if not cid:
            return []
        referer = quote(url.split("#")[0], safe="")
        payload = await self.get(
            f"{self.url}ajax/image/list/{cid}?mode=vertical", rjson=True,
            headers={**self.headers, "Accept": "application/json, text/javascript, */*; q=0.01",
                     "Referer": referer, "X-Requested-With": "XMLHttpRequest"})
        html = payload.get("html") if isinstance(payload, dict) else None
        if not html:
            return []
        bs = BeautifulSoup(html, "html.parser")
        out, seen = [], set()
        for img in bs.select(".container-reader-chapter > div > img"):
            src = _pic(img) or _pic(img.select_one("img"))
            if not src or src.startswith("data:"):
                continue
            full = self._abs(src)
            if full not in seen:
                seen.add(full)
                out.append(full)
        return out
