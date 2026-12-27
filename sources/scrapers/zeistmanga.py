"""ZeistManga sites: Blogger blogs read through the Blogger JSON feeds.

Series are feed entries (labels filter manga vs anime/novel posts);
the chapter feed URL is discovered from a script on the series page
(``clwd.run('<feed>')`` and variants); chapter pages are plain HTML
galleries. ``S:zeistmanga/<site>``.
"""

import re
from urllib.parse import quote, urljoin, urlparse

from bs4 import BeautifulSoup

from sources.base.scraper import Scraper
from sources.base.utils import DEAULT_MSG_FORMAT

_INCLUDED = ('label:"Series" label:"Manga" label:"Manhwa" label:"Manhua" '
             'label:"Doujinshi" label:"Web Novel (JP)" label:"Web Novel (KR)" '
             'label:"Web Novel (CN)"')
_EXCLUDED = '-label:"Anime" -label:"Novel" -label:"Novela" -label:"Chapter"'
_CLWD = re.compile(r"""clwd\.run\(["'](.*?)["']\)""")
_LABEL = re.compile(r"""label\s*=\s*'([^']+)'""")
_OLD = re.compile(r"([^']+)\?")
_SIZE1 = re.compile(r"/s.+?-c/")
_SIZE2 = re.compile(r"=s(?!.*=s).+?-c$")

_ONGOING = ("ongoing", "en curso", "en emisión", "em lançamento", "activo", "ativo",
            "lançando", "مستمر", "مستمرة")
_COMPLETED = ("completed", "completo", "finalizado", "مكتمل", "مكتملة")
_HIATUS = ("hiatus", "pausado")
_CANCELLED = ("cancelled", "dropped", "dropado", "abandonado", "cancelado")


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
    text = (value or "").strip().lower()
    if text in _ONGOING:
        return "Ongoing"
    if text in _COMPLETED:
        return "Completed"
    if text in _HIATUS:
        return "Hiatus"
    if text in _CANCELLED:
        return "Cancelled"
    return "N/A"


def _alternate(links) -> str:
    for link in links or []:
        if isinstance(link, dict) and link.get("rel") == "alternate" and link.get("href"):
            return str(link["href"])
    return ""


def _big_thumb(url: str) -> str:
    return _SIZE2.sub("=w600", _SIZE1.sub("/w600/", url))


class ZeistMangaWebs(Scraper):
    def __init__(self, base_url: str = "", sf: str = "", lang: str = "es"):
        super().__init__()
        self.url = base_url.rstrip("/") + "/"
        self.sf = sf or "zeistmanga"
        self.lang = (lang or "es").lower()
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Referer": self.url,
        }

    def _feed_url(self, feed_path: str = "") -> str:
        base = f"{self.url}feeds/posts/default/"
        if feed_path:
            base += "-/" + "/".join(quote(seg) for seg in feed_path.strip("/").split("/")) + "/"
        return base + "?alt=json"

    def _thumb(self, entry: dict) -> str:
        thumb = entry.get("media$thumbnail")
        if isinstance(thumb, dict) and thumb.get("url"):
            return _big_thumb(str(thumb["url"]))
        content = (entry.get("content") or {}).get("$t") or ""
        if content:
            img = BeautifulSoup(content, "html.parser").select_one("img")
            if img is not None and img.get("src"):
                return img["src"]
        return ""

    async def search(self, query: str = ""):
        q = "{" + _INCLUDED + "} " + _EXCLUDED
        if query.strip():
            q += " " + query.strip()
        url = (f"{self._feed_url()}ORDERBY".replace("ORDERBY", "&orderby=published")
               + f"&max-results=21&start-index=1&q={quote(q)}")
        payload = await self.get(url, rjson=True, headers=self.headers)
        entries = (payload.get("feed") or {}).get("entry") if isinstance(payload, dict) else None
        out = []
        for entry in entries or []:
            if not isinstance(entry, dict):
                continue
            title = ((entry.get("title") or {}).get("$t") or "").strip()
            href = _alternate(entry.get("link"))
            if not title or not href:
                continue
            thumb = self._thumb(entry)
            out.append({
                "title": " ".join(title.split()),
                "url": href,
                "poster": _clean(thumb) if thumb else None,
            })
        return out

    def _chapter_feed(self, bs, manga_title: str) -> str:
        script = bs.select_one("#clwd > script")
        if script is not None:
            match = _CLWD.search(script.get_text() or script.decode_contents() or "")
            if match:
                feed = match.group(1)
                return self._feed_url(f"Chapter/{feed}")
        old_script = bs.select_one("#myUL > script")
        if old_script is not None and old_script.get("src"):
            match = _OLD.search(old_script["src"])
            if match:
                return urljoin(self.url, match.group(1)) + "?alt=json"
        new_script = bs.select_one("#latest > script")
        if new_script is not None:
            match = _LABEL.search(new_script.get_text() or new_script.decode_contents() or "")
            if match:
                return self._feed_url(match.group(1))
        return self._feed_url(f"Chapter/{manga_title}")

    async def get_chapters(self, data, page: int = 1):
        results = data
        content = await self.get(results["url"], headers=self.headers)
        chapters = []
        if content:
            bs = BeautifulSoup(content, "html.parser")
            profile = bs.select_one(".grid.gtc-235fr")
            status = "N/A"
            author = ""
            artist = ""
            genres = []
            summary = ""
            if profile is not None:
                if not results.get("poster"):
                    img = profile.select_one("img")
                    if img is not None and img.get("src"):
                        results["poster"] = _clean(urljoin(results["url"], img["src"]))
                summary = _text(profile.select_one("#synopsis"))
                alt_el = profile.select_one("header > p")
                alt = _text(alt_el) if alt_el is not None else ""
                if alt:
                    summary = (summary + "\n\nAlternative names: " + alt).strip()
                genres = [_text(a) for a in profile.select("div.mt-15 > a[rel='tag']")]
                author = _text(profile.select_one("span#author"))
                artist = _text(profile.select_one("span#artist"))
                status_el = profile.select_one("span[data-status]")
                if status_el is not None:
                    status = _status(_text(status_el))
                for row in profile.select(".y6x11p"):
                    strong = row.select_one("strong")
                    label = _own_text(row) or (_text(strong) if strong else "")
                    value = _text(row.select_one("span.dt"))
                    low = label.lower()
                    if status == "N/A" and any(s in label for s in ("Status", "Estado", "الحالة")):
                        status = _status(value)
                    elif not author and any(s in label for s in ("Author", "Autor", "Mangaka", "الكاتب", "Yazar")):
                        author = value
                    elif not artist and any(s in label for s in ("Artist", "Artista", "الرسام", "Çizer")):
                        artist = value
            if author or artist:
                who = f"Author: {author}" if author else ""
                if artist:
                    who = (who + ", Artist: " + artist) if who else "Artist: " + artist
                summary = (who + " - " + summary) if summary else who
            results["msg"] = DEAULT_MSG_FORMAT.format(
                title=results.get("title", ""), status=status,
                genres=", ".join(g for g in genres if g) or "N/A",
                summary=" ".join(summary.split())[:200] or "N/A", url=results["url"])
            feed_url = self._chapter_feed(bs, results.get("title") or "")
            collected = []
            start = 1
            while start <= 5000:
                sep = "&" if "?" in feed_url else "?"
                payload = await self.get(
                    f"{feed_url}{sep}start-index={start}&max-results=150",
                    rjson=True, headers=self.headers)
                feed = payload.get("feed") if isinstance(payload, dict) else None
                entries = (feed or {}).get("entry") or []
                if not entries:
                    break
                collected.extend(e for e in entries if isinstance(e, dict))
                total = int((((feed or {}).get("openSearch$totalResults") or {}).get("$t") or 0))
                start += len(entries)
                if total and len(collected) >= total:
                    break
            for entry in collected:
                cats = [c.get("term") for c in entry.get("category") or [] if isinstance(c, dict)]
                if "Chapter" not in cats:
                    continue
                title = ((entry.get("title") or {}).get("$t") or "").strip()
                href = _alternate(entry.get("link"))
                if title and href:
                    chapters.append({"title": title, "url": href, "group": ""})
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
        content = await self.get(url, headers=self.headers)
        if not content:
            return []
        bs = BeautifulSoup(content, "html.parser")
        out, seen = [], set()
        for img in bs.select("div.check-box div.separator img[src]"):
            src = (img.get("src") or "").strip()
            if not src:
                continue
            full = _clean(urljoin(url, src))
            if full not in seen:
                seen.add(full)
                out.append(full)
        return out
