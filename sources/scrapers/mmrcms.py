"""MMRCMS sites: Laravel manga readers (readcomicsonline.ru, anzmanga).

Text search hits ``/search?query=`` which answers with a JSON
suggestion list; details and chapters share one HTML page with
labelled ``dl-horizontal`` info rows; pages are ``#all > img``.
AnzManga hosts pages on Google Drive (rewrite to ``lh3.../d/<id>``).
``S:mmrcms/<site>``.
"""

import re
from urllib.parse import quote, quote_plus, urljoin, urlparse

from bs4 import BeautifulSoup

from sources.base.scraper import Scraper
from sources.base.utils import DEAULT_MSG_FORMAT

_DRIVE = re.compile(r"drive\.google\.com/(?:uc\?(?:.*&)?id=|file/d/|open\?id=)([A-Za-z0-9_-]{10,})")

_AUTHOR_LABELS = {"author(s)", "autor(es)", "auteur(s)", "автор", "著作", "yazar(lar)",
                  "mangaka(lar)", "pengarang/penulis", "pengarang", "penulis", "autor",
                  "المؤلف", "перевод", "autor/autorzy"}
_ARTIST_LABELS = {"artist(s)", "artiste(s)", "sanatçi(lar)", "artista(s)",
                  "artist(s)/ilustrator", "الرسام", "seniman", "rysownik/rysownicy", "artista"}
_GENRE_LABELS = {"categories", "categorías", "catégories", "ジャンル", "kategoriler",
                 "categorias", "kategorie", "التصنيفات", "жанр", "kategori", "tagi", "género"}
_STATUS_LABELS = {"status", "statut", "estado", "статус"}
_COMPLETE = {"complete", "complet", "completo", "completado", "finalizado", "concluído"}
_ONGOING = {"ongoing", "en cours", "activo", "publicándose", "publicandose", "en curso",
            "en publicación", "en publicacion", "en emisión", "en emision",
            "em andamento", "em lançamento", "prace w toku", "ativo"}


def _clean(url: str) -> str:
    parsed = urlparse(url)
    return parsed._replace(path=quote(parsed.path)).geturl()


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


def _pic(img) -> str:
    if img is None:
        return ""
    for attr in ("data-background-image", "data-cfsrc", "data-lazy-src", "data-src", "src"):
        value = (img.get(attr) or "").strip()
        if value:
            return value
    return ""


def _status(value: str) -> str:
    text = value.strip().lower()
    if text in _COMPLETE:
        return "Completed"
    if text in _ONGOING:
        return "Ongoing"
    if text == "dropped":
        return "Cancelled"
    return "N/A"


class MMRcmsWebs(Scraper):
    def __init__(self, base_url: str = "", sf: str = "", lang: str = "en"):
        super().__init__()
        self.url = base_url.rstrip("/") + "/"
        self.sf = sf or "mmrcms"
        self.lang = (lang or "en").lower()
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
            "Referer": self.url,
        }

    def _abs(self, url: str) -> str:
        return _clean(urljoin(self.url, url)) if url else ""

    def _cover(self, manga_url: str, found: str) -> str:
        if not found or found.endswith("no-image.png"):
            slug = urlparse(manga_url).path.rstrip("/").rsplit("/", 1)[-1]
            return f"{self.url}uploads/manga/{slug}/cover/cover_250x350.jpg"
        return self._abs(found)

    async def search(self, query: str = ""):
        payload = await self.get(
            f"{self.url}search?query={quote_plus(query)}", rjson=True, headers=self.headers)
        out = []
        rows = payload.get("suggestions") if isinstance(payload, dict) else None
        for item in rows or []:
            if not isinstance(item, dict) or not item.get("data"):
                continue
            url = f"{self.url}manga/{item['data']}"
            out.append({
                "title": " ".join(str(item.get("value") or "").split()),
                "url": url,
                "poster": self._cover(url, ""),
            })
        return out

    def _clean_chapter_name(self, manga_title: str, name: str) -> str:
        prefix = "Capítulo" if self.lang == "es" else "Chapter"
        initial = name.replace(manga_title, prefix, 1) if manga_title else name
        splits = [s.strip() for s in initial.split(":", 1)]
        if len(splits) < 2 or splits[0] == splits[1]:
            return splits[0]
        return f"{splits[0]}: {splits[1]}"

    async def get_chapters(self, data, page: int = 1):
        results = data
        content = await self.get(results["url"], headers=self.headers)
        chapters = []
        if content:
            bs = BeautifulSoup(content, "html.parser")
            heading = bs.select_one(".listmanga-header, .widget-title, h1")
            title = _text(heading)
            if title:
                results["title"] = title
            if not results.get("poster"):
                poster = _pic(bs.select_one(".row img.img-responsive"))
                if poster:
                    results["poster"] = self._cover(results["url"], poster)
            status = "N/A"
            author = ""
            artist = ""
            genres = []
            for dt in bs.select(".row .dl-horizontal dt"):
                label = _text(dt).lower().rstrip(":")
                dd = dt.find_next_sibling("dd")
                if dd is None:
                    continue
                if label in _AUTHOR_LABELS:
                    author = _text(dd)
                elif label in _ARTIST_LABELS:
                    artist = _text(dd)
                elif label in _GENRE_LABELS:
                    genres = [_text(a) for a in dd.select("a")]
                elif label in _STATUS_LABELS:
                    status = _status(_text(dd))
            well = bs.select_one(".row .well")
            summary = ""
            if well is not None:
                for h5 in well.select("h5"):
                    h5.decompose()
                summary = _text(well)
            if author or artist:
                who = f"Author: {author}" if author else ""
                if artist:
                    who = (who + ", Artist: " + artist) if who else "Artist: " + artist
                summary = (who + " - " + summary) if summary else who
            results["msg"] = DEAULT_MSG_FORMAT.format(
                title=results.get("title", ""), status=status,
                genres=", ".join(g for g in genres if g) or "N/A",
                summary=" ".join(summary.split())[:200] or "N/A", url=results["url"])
            seen = set()
            for item in bs.select("ul.chapters > li:not(.btn)"):
                wrapper = item.select_one(".chapter-title-rtl")
                if wrapper is None:
                    continue
                link = wrapper.select_one("a[href]")
                if link is None:
                    continue
                url = urljoin(self.url, link["href"].strip())
                if url in seen:
                    continue
                seen.add(url)
                name = self._clean_chapter_name(title, _text(wrapper))
                title_part, group = name, ""
                if title_part.endswith(")") and " (" in title_part:
                    title_part, _, group = title_part[:-1].rpartition(" (")
                    title_part, group = title_part.strip(), group.strip()
                chapters.append({"title": title_part, "url": url, "group": group})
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
        out = []
        for img in bs.select("#all > img.img-responsive"):
            src = _pic(img)
            if not src:
                continue
            full = self._abs(src)
            match = _DRIVE.search(full)
            if match:
                full = f"https://lh3.googleusercontent.com/d/{match.group(1)}"
            out.append(full)
        return out
