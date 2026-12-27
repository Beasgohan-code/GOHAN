"""Iken sites: a JSON API on the ``api.`` subdomain.

Search/details/chapters/pages are JSON (``/api/query``, ``/api/post``,
``/api/chapters``, ``/api/chapter``); novels are filtered out and
locked chapters are hidden. ``S:iken/<site>``.
"""

from urllib.parse import quote, urljoin, urlparse

from sources.base.scraper import Scraper
from sources.base.utils import DEAULT_MSG_FORMAT


def _clean(url: str) -> str:
    parsed = urlparse(url)
    return parsed._replace(path=quote(parsed.path)).geturl()


def _num(value) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value or "")
    return str(int(number)) if number == int(number) else str(number)


def _status(value) -> str:
    return {"ongoing": "Ongoing", "completed": "Completed", "hiatus": "Hiatus",
            "cancelled": "Cancelled"}.get(str(value or "").strip().lower(), "N/A")


def _locked(chapter: dict) -> bool:
    if chapter.get("isLocked") or chapter.get("isTimeLocked"):
        return True
    price = chapter.get("price") or 0
    return bool(price) and not chapter.get("chapterPurchased")


class IkenWebs(Scraper):
    def __init__(self, base_url: str = "", sf: str = ""):
        super().__init__()
        self.url = base_url.rstrip("/") + "/"
        self.sf = sf or "iken"
        parsed = urlparse(self.url)
        self.api = parsed._replace(netloc="api." + parsed.netloc).geturl().rstrip("/") + "/"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Referer": self.url,
        }
        self._novels: set | None = None

    async def _novel_ids(self) -> set:
        if self._novels is None:
            payload = await self.get(f"{self.api}api/posts?type=novels&limit=1000",
                                     rjson=True, headers=self.headers)
            ids = set()
            rows = payload.get("posts") if isinstance(payload, dict) else None
            for item in rows or []:
                if isinstance(item, dict) and item.get("id") is not None:
                    ids.add(item["id"])
            self._novels = ids
        return self._novels

    def _abs(self, url) -> str:
        return _clean(urljoin(self.url, str(url))) if url else ""

    async def search(self, query: str = ""):
        payload = await self.get(
            f"{self.api}api/query?perPage=20&searchTerm={quote(query)}&page=1",
            rjson=True, headers=self.headers)
        rows = payload.get("posts") if isinstance(payload, dict) else None
        novels = await self._novel_ids()
        out = []
        for item in rows or []:
            if not isinstance(item, dict) or not item.get("slug"):
                continue
            if item.get("isNovel") or item.get("id") in novels:
                continue
            out.append({
                "title": " ".join(str(item.get("postTitle") or "").split()),
                "url": f"{self.url}series/{item['slug']}",
                "poster": self._abs(item.get("featuredImage")) or None,
            })
        return out

    async def get_chapters(self, data, page: int = 1):
        results = data
        slug = urlparse(str(results.get("url") or "")).path.rstrip("/").rsplit("/", 1)[-1]
        chapters = []
        if slug:
            payload = await self.get(
                f"{self.api}api/post?postSlug={slug}", rjson=True, headers=self.headers)
            detail = payload.get("post") if isinstance(payload, dict) else None
            total = payload.get("totalChapterCount") or 0 if isinstance(payload, dict) else 0
            if isinstance(detail, dict):
                if detail.get("postTitle"):
                    results["title"] = " ".join(str(detail["postTitle"]).split())
                if not results.get("poster") and detail.get("featuredImage"):
                    results["poster"] = self._abs(detail["featuredImage"])
                from bs4 import BeautifulSoup
                summary = BeautifulSoup(str(detail.get("postContent") or ""), "html.parser").get_text(" ", strip=True)
                summary = " ".join(summary.split())
                alts = detail.get("alternativeTitles") or []
                if alts:
                    summary += "\n\nAlternative titles: " + ", ".join(str(a) for a in alts)
                author = str(detail.get("author") or "").strip()
                artist = str(detail.get("artist") or "").strip()
                if author or artist:
                    who = f"Author: {author}" if author else ""
                    if artist:
                        who = (who + ", Artist: " + artist) if who else "Artist: " + artist
                    summary = (who + " - " + summary) if summary else who
                genres = ", ".join(str(g.get("name")) for g in detail.get("genres") or []
                                     if isinstance(g, dict) and g.get("name"))
                results["msg"] = DEAULT_MSG_FORMAT.format(
                    title=results.get("title", ""), status=_status(detail.get("seriesStatus")),
                    genres=genres or "N/A",
                    summary=summary[:200] or "N/A", url=results["url"])
                rows = detail.get("chapters") or []
                if total and total > len(rows):
                    extra = await self.get(
                        f"{self.api}api/chapters?postId={detail.get('id')}",
                        rjson=True, headers=self.headers)
                    post = extra.get("post") if isinstance(extra, dict) else None
                    if isinstance(post, dict) and post.get("chapters"):
                        rows = post["chapters"]
                for item in reversed(rows):
                    if not isinstance(item, dict) or _locked(item):
                        continue
                    name = f"Chapter {_num(item.get('number'))}"
                    if item.get("title"):
                        name += f" - {item['title']}"
                    chapters.append({
                        "title": name.strip(),
                        "url": f"{self.url}series/{slug}/{item.get('slug') or ''}",
                        "group": "",
                        "cid": str(item.get("id") or ""),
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
            "cid": card.get("cid", ""),
            "manga_title": data.get("title", ""),
            "poster": data.get("poster"),
        } for card in data["chapters"] if card.get("url")]
        return rows[(page - 1) * 60:page * 60] if page != 1 else rows

    async def get_pictures(self, url, data=None):
        cid = str((data or {}).get("cid") or "")
        if not cid:
            return []
        payload = await self.get(f"{self.api}api/chapter?chapterId={cid}",
                                 rjson=True, headers=self.headers)
        detail = payload.get("chapter") if isinstance(payload, dict) else None
        if not isinstance(detail, dict):
            return []
        if detail.get("isPermanentlyLocked") or detail.get("isLockedByCoins") or detail.get("isShortLinkLocked"):
            return []
        rows = detail.get("images") or []
        keyed = []
        for item in rows:
            if isinstance(item, dict) and item.get("url"):
                keyed.append((item.get("order") or 0, str(item["url"])))
            elif isinstance(item, str) and item:
                keyed.append((len(keyed), item))
        keyed.sort(key=lambda pair: pair[0])
        return [_clean(u) for _, u in keyed]
