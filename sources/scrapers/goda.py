"""GoDa sites (manhuascans.org): HTML listings, JSON chapter fragments.

Search lives at ``/s/<query>``; the series page carries its numeric
id in ``#mangachapters[data-mid]``; chapters come from
``/manga/get?mid=<id>&mode=all`` and pages from
``/chapter/getcontent?m=<mid>&c=<cid>``. ``S:goda/<site>``.
"""

from urllib.parse import parse_qs, quote, quote_plus, urljoin, urlparse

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


def _status(value: str) -> str:
    return {"ongoing": "Ongoing", "completed": "Completed", "cancelled": "Cancelled",
            "hiatus": "Hiatus", "連載中": "Ongoing", "完結": "Completed",
            "停止更新": "Cancelled", "休刊": "Hiatus"}.get(
        str(value or "").strip(), "N/A")


def _key(href: str) -> str:
    path = urlparse(href).path
    if "/manga/" in path:
        return path.split("/manga/", 1)[1].strip("/")
    return path.strip("/")


class GoDaWebs(Scraper):
    def __init__(self, base_url: str = "", sf: str = ""):
        super().__init__()
        self.url = base_url.rstrip("/") + "/"
        self.sf = sf or "goda"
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
        for link in bs.select(".container > .cardlist .pb-2 a"):
            href = (link.get("href") or "").strip()
            heading = link.select_one("h3")
            title = _own_text(heading) if heading else ""
            if not href or not title:
                continue
            key = _key(href)
            url = f"{self.url}manga/{key}"
            if url in seen:
                continue
            seen.add(url)
            poster = ""
            img = link.select_one("img")
            if img is not None and img.get("src"):
                src = img["src"]
                parsed = urlparse(src)
                params = parse_qs(parsed.query)
                proxied = (params.get("url") or [""])[0]
                poster = proxied or src
            results.append({
                "title": " ".join(title.split()),
                "url": url,
                "poster": self._abs(poster) if poster else None,
            })
        return results

    async def search(self, query: str = ""):
        content = await self.get(
            f"{self.url}s/{quote_plus(query)}?page=1", headers=self.headers)
        return self._cards(content) if content else []

    async def get_chapters(self, data, page: int = 1):
        results = data
        content = await self.get(results["url"], headers=self.headers)
        chapters = []
        if content:
            bs = BeautifulSoup(content, "html.parser")
            main = bs.select_one("main")
            heading = main.select_one("h1") if main else None
            if heading and _own_text(heading):
                results["title"] = " ".join(_own_text(heading).split())
            status = "N/A"
            author = ""
            genres = []
            summary = ""
            if heading is not None:
                badge = heading.find(string=True, recursive=False)
                # the status text is the h1's first element child (Kotlin child(0))
                first_child = heading.find(True, recursive=False)
                if first_child is not None:
                    status = _status(_text(first_child))
                block = heading.parent.parent if heading.parent and heading.parent.parent else heading
                elements = [c for c in block.find_all(recursive=False) if hasattr(c, "name")]
                if len(elements) > 4:
                    author = ", ".join(
                        t for t in (_text(c).removesuffix(" ,") for c in elements[1].find_all(recursive=False)[1:])
                        if t)
                    genres = [t for t in (_text(c).removesuffix(" ,") for c in elements[2].find_all(recursive=False)[1:]) if t]
                    genres += [t.lstrip("#") for t in (_text(c) for c in elements[3].find_all(recursive=False)) if t]
                    summary = _text(elements[4])[:200]
            if not results.get("poster") and main is not None:
                img = main.select_one("img.object-cover")
                if img is not None and img.get("src"):
                    results["poster"] = self._abs(img["src"])
            if author:
                summary = (f"Author: {author} - " + summary) if summary else f"Author: {author}"
            results["msg"] = DEAULT_MSG_FORMAT.format(
                title=results.get("title", ""), status=status,
                genres=", ".join(genres) or "N/A",
                summary=" ".join(summary.split())[:200] or "N/A", url=results["url"])
            holder = bs.select_one("#mangachapters")
            manga_id = (holder.get("data-mid") or "").strip() if holder is not None else ""
            if manga_id:
                frag = await self.get(
                    f"{self.url}manga/get?mid={manga_id}&mode=all",
                    headers={**self.headers, "Accept": "application/json"})
                if frag:
                    fbs = BeautifulSoup(frag, "html.parser")
                    rows = []
                    for item in fbs.select(".chapteritem"):
                        link = item.select_one("a[href]")
                        if link is None:
                            continue
                        key = _key(link["href"])
                        cs = (link.get("data-cs") or "").strip()
                        name = (link.get("data-ct") or "").strip() or _text(link)
                        if not key or not name:
                            continue
                        rows.append({
                            "title": name,
                            "url": f"{self.url}manga/{key}",
                            "group": "",
                            "mid": manga_id,
                            "cs": cs,
                        })
                    chapters = rows[::-1]
        results["chapters"] = chapters
        return results

    def iter_chapters(self, data, page: int = 1):
        if not data or "chapters" not in data:
            return []
        rows = [{
            "title": card.get("title", ""),
            "url": card.get("url", ""),
            "group": card.get("group", ""),
            "mid": card.get("mid", ""),
            "cs": card.get("cs", ""),
            "manga_title": data.get("title", ""),
            "poster": data.get("poster"),
        } for card in data["chapters"] if card.get("url")]
        return rows[(page - 1) * 60:page * 60] if page != 1 else rows

    async def get_pictures(self, url, data=None):
        mid = str((data or {}).get("mid") or "")
        cs = str((data or {}).get("cs") or "")
        if not mid or not cs:
            fragment = urlparse(url).fragment
            if "/" in fragment:
                mid, cs = fragment.split("/", 1)
        if not mid or not cs:
            return []
        content = await self.get(
            f"{self.url}chapter/getcontent?m={mid}&c={cs}", headers=self.headers)
        if not content:
            return []
        bs = BeautifulSoup(content, "html.parser")
        out, seen = [], set()
        for img in bs.select("#chapcontent > div > img"):
            src = (img.get("data-src") or img.get("src") or "").strip()
            if not src or src.startswith("data:"):
                continue
            full = self._abs(src)
            if full not in seen:
                seen.add(full)
                out.append(full)
        return out
