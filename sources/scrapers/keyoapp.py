"""KeyoApp sites (asmotoon, erisscans, grimscans, ...).

One platform, three generations, picked per site by the ``variant``
option: ``v1`` (``/series?q=`` listing, ``#pages`` uid images on a CDN
named in a script), ``livewire`` (Laravel Livewire ``/search?title=``,
pages in an ``x-data`` JSON blob) and ``v2`` (AJAX search + chapters
HTML endpoints). ``S:keyoapp/<site>``.
"""

import json
import re
from urllib.parse import parse_qsl, quote, urlencode, urljoin, urlparse

from bs4 import BeautifulSoup, NavigableString

from sources.base.scraper import Scraper
from sources.base.utils import DEAULT_MSG_FORMAT

_BG = re.compile(r"url\(['\"]?([^(['\")]+)")
_CDN = re.compile(r"realUrl\s*=\s*`[^`]+//([^/]+)")
_TEMPLATE = re.compile(r"\$\{[^}]*\}")
_OLD_CDN = re.compile(r"^(https?:)?//cdn\d*\.keyoapp\.com")
_STATUS_WORDS = ("ongoing", "completed", "dropped", "paused", "hiatus")


def _clean(url: str) -> str:
    parsed = urlparse(url)
    return parsed._replace(path=quote(parsed.path)).geturl()


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


def _own_text(node) -> str:
    if node is None:
        return ""
    return "".join(c for c in node.contents if isinstance(c, NavigableString)).strip()


def _pic(img) -> str:
    if img is None:
        return ""
    for attr in ("data-backup", "data-lazy-src", "data-src", "data-cfsrc", "data-original", "src"):
        value = (img.get(attr) or "").strip()
        if value:
            return value
    return ""


def _status_of(text: str) -> str:
    word = (text or "").strip().split(" ")[0].lower()
    return word.capitalize() if word in _STATUS_WORDS else "N/A"


def _split_group(title: str):
    title = " ".join(title.split())
    if title.endswith(")") and " (" in title:
        head, _, group = title[:-1].rpartition(" (")
        return head.strip(), group.strip()
    return title, ""


class KeyoappWebs(Scraper):
    def __init__(self, base_url: str = "", sf: str = "", variant: str = "v1"):
        super().__init__()
        self.url = base_url.rstrip("/") + "/"
        self.sf = sf or "keyoapp"
        self.variant = (variant or "v1").lower()
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
            "Referer": self.url,
        }

    def _abs(self, url: str) -> str:
        return _clean(urljoin(self.url, url)) if url else ""

    def _bg_url(self, root) -> str:
        """Cover from a ``background-image`` style, resized like the theme does."""
        if root is None:
            return ""
        candidates = [root] + list(root.find_all(attrs={"style": re.compile("background-image")}))
        for node in candidates:
            match = _BG.search(node.get("style") or "")
            if not match:
                continue
            parsed = urlparse(match.group(1))
            params = [(k, v) for k, v in parse_qsl(parsed.query) if k != "w"]
            params.append(("w", "480"))
            rebuilt = parsed._replace(query=urlencode(params))
            return self._abs(rebuilt.geturl())
        return ""

    @staticmethod
    def _is_novel(element) -> bool:
        if element is None:
            return False
        if (element.get("data-type") or "").strip().lower() == "novel":
            return True
        if (element.get("aria-label") or "").strip().lower() == "novel":
            return True
        return any(_own_text(span).lower() == "novel" for span in element.select("span"))

    # ------------------------------------------------------------------ search
    async def search(self, query: str = ""):
        if self.variant == "v2":
            return await self._search_v2(query)
        if self.variant == "livewire":
            return await self._search_livewire(query)
        return await self._search_v1(query)

    async def _search_v1(self, query: str):
        content = await self.get(f"{self.url}series?q={quote(query)}", headers=self.headers)
        if not content:
            return []
        bs = BeautifulSoup(content, "html.parser")
        results, seen = [], set()
        for entry in bs.select("#searched_series_page > button"):
            if self._is_novel(entry):
                continue
            link = entry.select_one("a[href]")
            if link is None or not link.get("href"):
                continue
            title = link.get("title") or entry.get("title") or _text(link)
            if query and query.lower() not in title.lower():
                continue
            url = urljoin(self.url, link["href"].strip())
            if url in seen:
                continue
            seen.add(url)
            poster = self._bg_url(entry)
            results.append({"title": title.strip(), "url": url, "poster": poster or None})
        return results

    async def _search_livewire(self, query: str):
        content = await self.get(
            f"{self.url}search?title={quote(query[:100])}", headers=self.headers)
        if not content:
            return []
        bs = BeautifulSoup(content, "html.parser")
        root = bs.select_one("main#main-content") or bs
        results, seen = [], set()
        for entry in root.find_all(lambda t: "serie" in (t.get("wire:key") or "")):
            if self._is_novel(entry):
                continue
            link = entry.select_one("a[href]")
            if link is None or not link.get("href"):
                continue
            url = urljoin(self.url, link["href"].strip())
            if url in seen:
                continue
            seen.add(url)
            title = link.get("title") or _text(link)
            img = next((i for i in entry.select("img") if (i.get("alt") or "").endswith(" cover")), None)
            poster = self._abs(_pic(img)) if img is not None else ""
            results.append({"title": title.strip(), "url": url, "poster": poster or None})
        return results

    async def _search_v2(self, query: str):
        payload = await self.get(
            f"{self.url}?_ajax=search&q={quote(query)}&offset=0",
            rjson=True, headers={**self.headers, "X-Requested-With": "XMLHttpRequest"})
        html = payload.get("html") if isinstance(payload, dict) else None
        if not html:
            return []
        bs = BeautifulSoup(html, "html.parser")
        results, seen = [], set()
        for link in bs.select("a.group[href]"):
            if self._is_novel(link):
                continue
            url = urljoin(self.url, link["href"].strip())
            if url in seen:
                continue
            seen.add(url)
            heading = link.select_one("h2")
            poster = _pic(link.select_one("img"))
            results.append({
                "title": _text(heading) or _text(link),
                "url": url,
                "poster": self._abs(poster) if poster else None,
            })
        return results

    # ------------------------------------------------------------------ details
    def _label_value(self, bs, label: str) -> str:
        """V1 info layout: a div holding ``<span>Label</span>``, value in the next div."""
        for span in bs.select("span"):
            if _own_text(span).lower() == label.lower():
                holder = span.parent
                nxt = holder.find_next_sibling("div") if holder else None
                if nxt is not None and _text(nxt):
                    return _text(nxt)
        return ""

    def _dt_value(self, bs, label: str) -> str:
        for dt in bs.select("dt"):
            if label.lower() in _text(dt).lower():
                dd = dt.find_next_sibling("dd")
                if dd is not None:
                    return _text(dd)
        return ""

    def _genre_links(self, bs, marker: str) -> list:
        heading = bs.select_one("h1")
        scope = heading.parent if heading else bs
        out = []
        for link in scope.select("a[href]"):
            if marker in (link.get("href") or ""):
                text = _text(link).strip(", ")
                if text:
                    out.append(text)
        return out

    def _alt_names(self, bs) -> list:
        if self.variant == "livewire":
            box = bs.select_one('details[data-testid="series-other-names"]')
            if box:
                return [_text(li) for li in box.select("li.select-all") if _text(li)]
            return []
        for node in bs.select("div.font-medium"):
            if "alternative titles" in _own_text(node).lower():
                sib = node.find_next_sibling("div")
                if sib is not None:
                    return [_text(s) for s in sib.select("span") if _text(s)]
        return []

    def _details_v1(self, bs, results):
        heading = bs.select_one("div.grid > h1, h1")
        if heading and _text(heading):
            results["title"] = _text(heading)
        if not results.get("poster"):
            if self.variant == "livewire":
                img = next((i for i in bs.select("img") if (i.get("alt") or "").endswith(" cover")), None)
                poster = self._abs(_pic(img)) if img is not None else ""
            else:
                poster = ""
                for node in bs.find_all(True):
                    style = node.get("style") or ""
                    classes = " ".join(node.get("class") or [])
                    if "photoURL" in style or "photoURL" in classes:
                        poster = self._bg_url(node)
                        break
            if poster:
                results["poster"] = poster
        livewire = self.variant == "livewire"
        if livewire:
            status_el = bs.select_one('a[aria-label="Status"]')
            status = _status_of(_text(status_el))
            author = self._dt_value(bs, "Author")
            artist = self._dt_value(bs, "Artist")
            type_el = bs.select_one('a[aria-label="Type"]')
            kind = _text(type_el)
            genres = self._genre_links(bs, "/genres/")
        else:
            status = _status_of(self._label_value(bs, "Status"))
            author = self._label_value(bs, "Author")
            artist = self._label_value(bs, "Artist")
            kind_raw = self._label_value(bs, "Type")
            kind = kind_raw[:1].upper() + kind_raw[1:] if kind_raw else ""
            genres = self._genre_links(bs, "genre=")
        description = " ".join(_text(p) for p in bs.select("#expand_content p"))
        alts = [a for a in self._alt_names(bs) if a != "No alternative titles."]
        bits = []
        if alts:
            bits.append("Alternative names: " + ", ".join(alts))
        summary = " ".join((description + "\n\n" + " ".join(bits)).split())
        if author or artist:
            who = "Author: " + author if author else ""
            if artist:
                who = (who + ", Artist: " + artist) if who else "Artist: " + artist
            summary = (who + " - " + summary) if summary else who
        all_genres = ([kind] if kind else []) + genres
        results["msg"] = DEAULT_MSG_FORMAT.format(
            title=results.get("title", ""), status=status,
            genres=", ".join(g for g in all_genres if g) or "N/A",
            summary=summary[:200] or "N/A", url=results["url"])
        return self._chapters_v1(bs)

    def _chapters_v1(self, bs) -> list:
        box = bs.select_one("#chapters")
        if box is None:
            return []
        chapters = []
        for entry in box.find_all(["a", "div"], recursive=False):
            label_el = entry.select_one(".text-sm")
            label = _text(label_el) if label_el else ""
            if label_el and any("upcoming" in _text(s).lower() for s in label_el.select("span")):
                continue
            paid = any("coin" in (img.get("alt") or "").lower()
                       or "star-circle" in (img.get("src") or "")
                       for img in entry.select("img"))
            if paid:
                continue
            link = entry if entry.name == "a" and entry.get("href") else entry.select_one("a[href]")
            if link is None or not link.get("href"):
                continue
            name = label or _text(link)
            if not name:
                continue
            title, group = _split_group(name)
            chapters.append({
                "title": title,
                "url": urljoin(self.url, link["href"].strip()),
                "group": group,
            })
        return chapters

    def _meta_value(self, bs, label: str) -> str:
        for span in bs.select("span.text-xs"):
            if _own_text(span).lower() == label.lower():
                parent = span.parent
                sib = parent.find_next_sibling() if parent else None
                if sib is not None and _text(sib):
                    return _text(sib)
        for person in bs.select(".l3-person"):
            role = person.select_one(".l3-role")
            if role and _own_text(role).lower() == label.lower():
                name = person.select_one(".truncate")
                if name is not None:
                    return _text(name)
        return ""

    async def _chapters_v2(self, bs, results, slug: str) -> list:
        results["msg"] = results.get("msg") or DEAULT_MSG_FORMAT.format(
            title=results.get("title", ""), status="N/A", genres="N/A",
            summary="N/A", url=results["url"])
        payload = await self.get(
            f"{self.url}?_chapters_html=1&series_slug={quote(slug)}",
            rjson=True, headers=self.headers)
        html = payload.get("rows_html") if isinstance(payload, dict) else None
        if not html:
            return []
        rows = BeautifulSoup(html, "html.parser")
        chapters = []
        for link in rows.select("a.chapter-row[href]"):
            if link.get("data-ch-locked") == "1":
                continue
            name = (link.get("data-ch-label") or "").strip() or _text(link)
            if not name:
                continue
            title, group = _split_group(name)
            chapters.append({
                "title": title,
                "url": urljoin(self.url, link["href"].strip()),
                "group": group,
            })
        return chapters

    async def get_chapters(self, data, page: int = 1):
        results = data
        if self.variant == "v2":
            slug = urlparse(str(results.get("url") or "")).path.rstrip("/").rsplit("/", 1)[-1]
            content = await self.get(f"{self.url}{slug}", headers=self.headers)
            chapters = []
            if content:
                bs = BeautifulSoup(content, "html.parser")
                slug_node = bs.select_one("[data-series-slug]")
                real_slug = (slug_node.get("data-series-slug") if slug_node is not None else None) or slug
                heading = bs.select_one("h1")
                if heading and _text(heading):
                    results["title"] = _text(heading)
                if not results.get("poster"):
                    meta = bs.select_one('meta[property="og:image"]')
                    if meta is not None and meta.get("content"):
                        results["poster"] = self._abs(meta["content"])
                status = "N/A"
                words = {"ongoing", "completed", "dropped", "paused", "hiatus"}
                for node in bs.find_all(True):
                    own = _own_text(node).lower()
                    if own in words or own.rsplit(" series", 1)[0] in words and own.endswith(" series"):
                        status = _status_of(own)
                        break
                author = self._meta_value(bs, "Author")
                artist = self._meta_value(bs, "Artist")
                if not author and not artist:
                    byline = bs.select_one("p.l2-by")
                    text = _text(byline)
                    if text.lower().startswith("by "):
                        text = text[3:]
                    if "," in text:
                        author, _, artist = text.partition(",")
                        author, artist = author.strip(), artist.strip()
                    elif text:
                        author = text
                genres = [_text(a) for a in bs.select('a[href*="?browse&tag"]')]
                summary = _text(bs.select_one("#series-desc"))
                if author or artist:
                    who = "Author: " + author if author else ""
                    if artist:
                        who = (who + ", Artist: " + artist) if who else "Artist: " + artist
                    summary = (who + " - " + summary) if summary else who
                results["msg"] = DEAULT_MSG_FORMAT.format(
                    title=results.get("title", ""), status=status,
                    genres=", ".join(g for g in genres if g) or "N/A",
                    summary=" ".join(summary.split())[:200] or "N/A", url=results["url"])
                chapters = await self._chapters_v2(bs, results, real_slug)
            results["chapters"] = chapters
            return results
        content = await self.get(results["url"], headers=self.headers)
        chapters = []
        if content:
            bs = BeautifulSoup(content, "html.parser")
            chapters = self._details_v1(bs, results)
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

    # ------------------------------------------------------------------ pages
    async def get_pictures(self, url, data=None):
        if self.variant == "v2":
            return await self._pictures_v2(url)
        if self.variant == "livewire":
            return await self._pictures_livewire(url)
        return await self._pictures_v1(url)

    async def _pictures_v1(self, url):
        content = await self.get(url, headers=self.headers)
        if not content:
            return []
        bs = BeautifulSoup(content, "html.parser")
        cdn = None
        for script in bs.select("script"):
            match = _CDN.search(script.string or script.get_text())
            if match:
                host = _TEMPLATE.sub("", match.group(1))
                cdn = f"https://{host}/uploads"
                break
        out, seen = [], set()
        if cdn:
            for img in bs.select("#pages > img"):
                uid = (img.get("uid") or "").strip()
                if uid:
                    full = f"{cdn}/{uid}"
                    if full not in seen:
                        seen.add(full)
                        out.append(full)
            if out:
                return out
        for img in bs.select("#pages > img"):
            src = _pic(img)
            if src and _OLD_CDN.match(src):
                full = self._abs(src)
                if full not in seen:
                    seen.add(full)
                    out.append(full)
        return out

    async def _pictures_livewire(self, url):
        content = await self.get(url, headers=self.headers)
        if not content:
            return []
        bs = BeautifulSoup(content, "html.parser")
        node = next((n for n in bs.find_all(True)
                     if (n.get("x-data") or "").startswith("immersiveReader")), None)
        if node is None:
            return []
        raw = node.get("x-data") or ""
        start = raw.find("JSON.parse('")
        if start < 0:
            return []
        inner = raw[start + len("JSON.parse('"):]
        end = inner.find("')")
        if end < 0:
            return []
        try:
            decoded = json.loads('"' + inner[:end] + '"')
            pages = json.loads(decoded)
        except ValueError:
            return []
        out = []
        if isinstance(pages, list):
            for item in pages:
                if isinstance(item, dict) and item.get("path"):
                    out.append(self._abs(str(item["path"])))
        return out

    async def _pictures_v2(self, url):
        content = await self.get(url, headers=self.headers)
        if not content:
            return []
        bs = BeautifulSoup(content, "html.parser")
        out, seen = [], set()
        for img in bs.select("#strip-reader img.reader-page"):
            src = _pic(img)
            if not src:
                continue
            full = self._abs(src)
            if full not in seen:
                seen.add(full)
                out.append(full)
        return out
