"""HeanCMS sites: a JSON API on the ``api.`` subdomain (luacomic.org).

Search is ``GET {api}/query?...``; details ``{api}/series/<slug>``;
chapters ``{api}/chapter/query?series_id=``; pages
``{api}/chapter/<slug>/<chapter>`` returning image paths resolved
against the API host. Paid chapters are hidden. ``S:heancms/<site>``.
"""

import time
from urllib.parse import quote, urljoin, urlparse

from bs4 import BeautifulSoup

from sources.base.scraper import Scraper
from sources.base.utils import DEAULT_MSG_FORMAT

_WEEKDAYS = {"mon": "Monday", "tue": "Tuesday", "wed": "Wednesday",
             "thu": "Thursday", "fri": "Friday", "sat": "Saturday", "sun": "Sunday"}


def _clean(url: str) -> str:
    parsed = urlparse(url)
    return parsed._replace(path=quote(parsed.path)).geturl()


def _status(value) -> str:
    return {"ongoing": "Ongoing", "hiatus": "Hiatus", "dropped": "Cancelled",
            "completed": "Completed", "finished": "Completed"}.get(
        str(value or "").strip().lower(), "N/A")


def _format(badge) -> str:
    text = str(badge or "").strip().lower()
    if text.startswith("douj"):
        return "Doujinshi"
    return "Manga" if text == "manga" else "Manhwa"


def _instant(value):
    """ISO instant -> epoch seconds (or 0)."""
    if not value:
        return 0
    text = str(value).strip()
    try:
        from datetime import datetime, timezone
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return int(parsed.timestamp())
    except Exception:
        return 0


class HeanCmsWebs(Scraper):
    def __init__(self, base_url: str = "", sf: str = ""):
        super().__init__()
        self.url = base_url.rstrip("/") + "/"
        self.sf = sf or "heancms"
        parsed = urlparse(self.url)
        self.api = parsed._replace(netloc="api." + parsed.netloc).geturl().rstrip("/") + "/"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Referer": self.url,
        }

    def _abs(self, path) -> str:
        value = str(path or "")
        if not value:
            return ""
        if value.startswith("http"):
            return _clean(value)
        return _clean(urljoin(self.api, value.lstrip("/")))

    @staticmethod
    def _card(item: dict, base: str, api: str):
        slug = item.get("series_slug") or item.get("slug") or ""
        if not slug or not item.get("title"):
            return None
        thumb = item.get("thumbnail") or ""
        poster = _clean(urljoin(api, thumb.lstrip("/"))) if thumb else None
        return {
            "title": " ".join(str(item["title"]).split()),
            "url": f"{base}series/{slug}#{item.get('id')}",
            "poster": poster,
        }

    async def search(self, query: str = ""):
        payload = await self.get(
            f"{self.api}query?query_string={quote(query)}&status=All&order=desc"
            f"&orderBy=total_views&series_type=Comic&page=1&perPage=12&tags_ids=[]&adult=true",
            rjson=True, headers=self.headers)
        rows = payload.get("data") if isinstance(payload, dict) else None
        out = []
        for item in rows or []:
            if isinstance(item, dict):
                card = self._card(item, self.url, self.api)
                if card:
                    out.append(card)
        return out

    async def get_chapters(self, data, page: int = 1):
        results = data
        parsed = urlparse(str(results.get("url") or ""))
        slug = parsed.path.rstrip("/").rsplit("/", 1)[-1]
        series_id = parsed.fragment
        chapters = []
        if slug:
            detail = await self.get(f"{self.api}series/{slug}", rjson=True, headers=self.headers)
            if isinstance(detail, dict):
                if detail.get("title"):
                    results["title"] = " ".join(str(detail["title"]).split())
                if not series_id and detail.get("id") is not None:
                    series_id = str(detail["id"])
                if not results.get("poster") and detail.get("thumbnail"):
                    results["poster"] = self._abs(detail["thumbnail"])
                summary = ""
                raw_desc = str(detail.get("description") or "")
                if raw_desc:
                    soup = BeautifulSoup(raw_desc, "html.parser")
                    paras = [" ".join(p.get_text(" ", strip=True).split()) for p in soup.select("p")]
                    paras = [p for p in paras if p]
                    summary = "\n\n".join(paras) if paras else " ".join(soup.get_text(" ", strip=True).split())
                bits = []
                if detail.get("rating") is not None:
                    bits.append(f"Rating: {float(detail['rating']):.2f}"
                                + (f" ({detail['ratings_count']} ratings)" if detail.get("ratings_count") else ""))
                schedule = detail.get("release_schedule") or {}
                if detail.get("status") == "Ongoing" and isinstance(schedule, dict):
                    days = sorted((_WEEKDAYS.get(str(k)[:3].lower()) for k, v in schedule.items() if v),
                                  key=lambda d: list(_WEEKDAYS.values()).index(d) if d in _WEEKDAYS.values() else 9)
                    days = [d for d in days if d]
                    if days:
                        bits.append("Updates: " + ", ".join(days))
                if detail.get("release_year"):
                    bits.append(f"Released: {detail['release_year']}")
                if summary and bits:
                    summary = summary + "\n\n" + "\n".join(bits)
                alts = [a.strip() for a in str(detail.get("alternative_names") or "").split("|")]
                alts = [a for a in alts if a and a != detail.get("title")]
                if alts:
                    summary = (summary + "\n\nAlternative names:\n"
                               + "\n".join(f"- {a}" for a in alts)).strip()
                author = str(detail.get("author") or "").strip()
                artist = str(detail.get("studio") or "").strip()
                if author or artist:
                    who = f"Author: {author}" if author else ""
                    if artist:
                        who = (who + ", Artist: " + artist) if who else "Artist: " + artist
                    summary = (who + " - " + summary) if summary else who
                genres = sorted(str(t.get("name")) for t in detail.get("tags") or []
                                if isinstance(t, dict) and t.get("name"))
                genres.append(_format(detail.get("badge")))
                results["msg"] = DEAULT_MSG_FORMAT.format(
                    title=results.get("title", ""), status=_status(detail.get("status")),
                    genres=", ".join(genres) or "N/A",
                    summary=" ".join(summary.split())[:200] or "N/A", url=results["url"])
            if series_id:
                now = int(time.time())
                payload = await self.get(
                    f"{self.api}chapter/query?page=1&perPage=1000&series_id={series_id}",
                    rjson=True, headers=self.headers)
                rows = payload.get("data") if isinstance(payload, dict) else None
                for item in rows or []:
                    if not isinstance(item, dict):
                        continue
                    if item.get("price"):
                        continue
                    stamp = _instant(item.get("created_at"))
                    if stamp and stamp > now:
                        continue
                    name = str(item.get("chapter_name") or "").strip()
                    if item.get("chapter_title"):
                        name += f" - {str(item['chapter_title']).strip()}"
                    cslug = item.get("chapter_slug") or ""
                    chapters.append({
                        "title": name or "Chapter",
                        "url": f"{self.url}series/{slug}/{cslug}#{item.get('id')}",
                        "group": "",
                    })
                chapters.reverse()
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
        parsed = urlparse(url)
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) < 3:
            return []
        api_url = f"{self.api}chapter/{parts[-2]}/{parts[-1]}"
        payload = await self.get(api_url, rjson=True, headers=self.headers)
        chapter = payload.get("chapter") if isinstance(payload, dict) else None
        cdata = chapter.get("chapter_data") if isinstance(chapter, dict) else None
        if not isinstance(cdata, dict):
            return []
        return [self._abs(p) for p in cdata.get("images") or [] if p]
