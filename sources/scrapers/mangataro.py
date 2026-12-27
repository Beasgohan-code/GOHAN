"""MangaTaro sites: WordPress JSON endpoints + a token-checked chapter API.

Search is ``POST /auth/search``; details come from the WP REST API
(``/wp-json/wp/v2/manga/<id>?_embed``); chapters from
``/auth/manga-chapters`` guarded by an MD5 token keyed to the server
clock (corrected from the ``Date`` header on 403); pages from
``/auth/chapter-content``. ``S:mangataro/<site>``.
"""

import hashlib
import html as html_lib
import time
from asyncio import to_thread
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote, urlparse

from bs4 import BeautifulSoup

from sources.base.scraper import Scraper
from sources.base.utils import DEAULT_MSG_FORMAT

_PLACEHOLDERS = (None, "", "N/A", "—")


def _clean(url: str) -> str:
    parsed = urlparse(url)
    return parsed._replace(path=quote(parsed.path)).geturl()


def _unescape(text) -> str:
    return html_lib.unescape(str(text or ""))


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


class MangaTaroWebs(Scraper):
    def __init__(self, base_url: str = "", sf: str = "", lang: str = "en"):
        super().__init__()
        self.url = base_url.rstrip("/") + "/"
        self.sf = sf or "mangataro"
        self.lang = (lang or "en").lower()
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Referer": self.url,
        }
        self._offset = 0

    @staticmethod
    def _status(value) -> str:
        return {"ongoing": "Ongoing", "completed": "Completed"}.get(
            str(value or "").strip().lower(), "N/A")

    async def search(self, query: str = ""):
        payload = await self.post(
            f"{self.url}auth/search", json={"limit": 25, "query": query.strip()},
            rjson=True, headers=self.headers)
        rows = payload.get("results") if isinstance(payload, dict) else None
        out = []
        for item in rows or []:
            if not isinstance(item, dict) or item.get("type") == "Novel" or not item.get("slug"):
                continue
            out.append({
                "title": " ".join(_unescape(item.get("title")).split()),
                "url": f"{self.url}manga/{item['slug']}#{item.get('id')}",
                "poster": _clean(str(item["thumbnail"])) if item.get("thumbnail") else None,
            })
        return out

    async def get_chapters(self, data, page: int = 1):
        results = data
        parsed = urlparse(str(results.get("url") or ""))
        manga_id = parsed.fragment
        slug = parsed.path.rstrip("/").rsplit("/", 1)[-1]
        chapters = []
        if manga_id:
            detail = await self.get(
                f"{self.url}wp-json/wp/v2/manga/{manga_id}?_embed",
                rjson=True, headers=self.headers)
            if isinstance(detail, dict):
                title = detail.get("title") or {}
                if title.get("rendered"):
                    results["title"] = " ".join(_unescape(title["rendered"]).split())
                embedded = detail.get("_embedded") or {}
                media = embedded.get("wp:featuredmedia") or []
                if not results.get("poster") and media and isinstance(media[0], dict):
                    if media[0].get("source_url"):
                        results["poster"] = _clean(str(media[0]["source_url"]))
                content = (detail.get("content") or {}).get("rendered") or ""
                summary = " ".join(BeautifulSoup(content, "html.parser").get_text(" ", strip=True).split()) if content else ""
                summary = _unescape(summary)
                terms = embedded.get("wp:term") or []

                def term_names(taxonomy):
                    names = []
                    for group in terms:
                        for term in group or []:
                            if isinstance(term, dict) and term.get("taxonomy") == taxonomy and term.get("name"):
                                names.append(str(term["name"]))
                    return names

                author = ", ".join(term_names("manga_author"))
                if author:
                    summary = (f"Author: {author} - " + summary) if summary else f"Author: {author}"
                genres = term_names("post_tag")
                type_name = str(detail.get("type") or "")
                if type_name and type_name not in genres \
                        and not any(g in ("Manhwa", "Manhua", "Manga") for g in genres):
                    genres.append(type_name)
                results["msg"] = DEAULT_MSG_FORMAT.format(
                    title=results.get("title", ""), status=self._status(detail.get("status")),
                    genres=", ".join(genres) or "N/A",
                    summary=" ".join(summary.split())[:200] or "N/A", url=results["url"])
            collected = []
            offset = 0
            while offset <= 5000:
                block = await self._chapter_page(manga_id, offset)
                if not block:
                    break
                rows = block.get("chapters") or []
                collected.extend(r for r in rows if isinstance(r, dict))
                if not block.get("has_more") or not rows:
                    break
                offset += len(rows)
            for item in collected:
                if str(item.get("language") or "").lower() != self.lang:
                    continue
                name = f"Chapter {item.get('chapter')}"
                title = item.get("title")
                if title and title not in _PLACEHOLDERS:
                    name += f": {_unescape(title)}"
                group = item.get("group_name")
                chapters.append({
                    "title": name.strip(),
                    "url": str(item.get("url") or ""),
                    "group": "" if group in _PLACEHOLDERS else str(group),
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

    def _token_url(self, manga_id: str, offset: int) -> str:
        now = int(time.time()) + self._offset
        stamp = datetime.fromtimestamp(now, tz=timezone.utc).strftime("%Y%m%d%H")
        token = hashlib.md5(f"{now}mng_ch_{stamp}".encode()).hexdigest()[:16]
        return (f"{self.url}auth/manga-chapters?manga_id={manga_id}&offset={offset}"
                f"&limit=500&order=DESC&_t={token}&_ts={now}")

    async def _chapter_page(self, manga_id: str, offset: int):
        def fetch(url):
            return self.session.get(url, headers=self.headers, timeout=30)

        resp = await to_thread(fetch, self._token_url(manga_id, offset))
        if resp is None:
            return None
        if resp.status_code == 403:
            date_header = resp.headers.get("Date") or ""
            try:
                server_ts = int(parsedate_to_datetime(date_header).timestamp())
                self._offset = server_ts - int(time.time())
            except Exception:
                return None
            resp = await to_thread(fetch, self._token_url(manga_id, offset))
            if resp is None or resp.status_code != 200:
                return None
        if resp.status_code != 200:
            return None
        try:
            return resp.json()
        except ValueError:
            return None

    async def get_pictures(self, url, data=None):
        segment = urlparse(url).path.rstrip("/").rsplit("/", 1)[-1]
        chapter_id = segment.rsplit("-", 1)[-1]
        if not chapter_id:
            return []
        payload = await self.get(
            f"{self.url}auth/chapter-content?chapter_id={quote(chapter_id)}",
            rjson=True, headers=self.headers)
        rows = payload.get("images") if isinstance(payload, dict) else None
        return [_clean(str(p)) for p in rows or [] if p]
