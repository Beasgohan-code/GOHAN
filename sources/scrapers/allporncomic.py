# AllPornComic (adult) — rewritten in pass 2 for the current site layout
from sources.base.scraper import Scraper
from bs4 import BeautifulSoup
from loguru import logger
from urllib.parse import quote_plus, urljoin
import re


class AllPornComicWebs(Scraper):
    def __init__(self):
        super().__init__()
        self.url = "https://allporncomic.com"
        self.sf = "apc"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Referer": self.url + "/",
        }

    async def search(self, query: str = ""):
        try:
            html = await self.get(f"{self.url}/?s={quote_plus(query)}", headers=self.headers)
            if not html:
                return []
            soup = BeautifulSoup(html, "lxml")
            out, seen = [], set()
            for a in soup.select("a[href*='/porncomic/']"):
                href = (a.get("href") or "").split("?")[0]
                if not href or href.rstrip("/").endswith("/porncomic"):
                    continue
                parts = [p for p in href.rstrip("/").split("/") if p]
                # series URL: /porncomic/<slug>/ ; chapter URL: /porncomic/<slug>/<n>-...
                if len(parts) < 3 or len(parts) > 4:
                    continue
                series = "/".join(href.rstrip("/").split("/")[:0])  # placeholder
                base = "/".join(href.split("/")[:5]) + "/"  # https://host/porncomic/<slug>/
                if base in seen:
                    continue
                img = a.find("img")
                title = (a.get_text(" ", strip=True)
                         or (img.get("alt") if img else "")
                         or a.get("title") or "")
                title = re.sub(r"\s+", " ", title).strip()
                if not title:
                    slug = parts[1]
                    title = slug.replace("-", " ").title()
                poster = None
                if img and (img.get("data-src") or img.get("src")):
                    poster = urljoin(self.url, img.get("data-src") or img.get("src"))
                seen.add(base)
                out.append({
                    "id": parts[1],
                    "title": title[:120],
                    "url": base,
                    "poster": poster,
                    "src": self.sf,
                })
                if len(out) >= 20:
                    break
            return out
        except Exception as e:
            logger.error(f"[apc] search: {e}")
            return []

    async def get_manga(self, manga_id: str):
        url = manga_id if str(manga_id).startswith("http") else f"{self.url}/porncomic/{manga_id}/"
        if not url.endswith("/"):
            url += "/"
        try:
            html = await self.get(url, headers=self.headers)
            if not html:
                return None
            soup = BeautifulSoup(html, "lxml")
            title_el = soup.select_one("h1, .post-title h1")
            title = (title_el.get_text(" ", strip=True) if title_el else "") or str(manga_id)
            cover = None
            og = soup.select_one("meta[property='og:image']")
            if og:
                cover = og.get("content")
            chapters, seen = [], set()
            for a in soup.select("a[href]"):
                href = (a.get("href") or "").split("?")[0]
                if not href.startswith(url):
                    continue
                tail = href[len(url):].strip("/")
                if not tail or tail in seen:
                    continue
                text = a.get_text(" ", strip=True)
                if not text:
                    continue
                seen.add(tail)
                num = re.search(r"(\d+(?:\.\d+)?)", tail)
                chapters.append({
                    "id": tail,
                    "title": text[:120],
                    "url": href,
                    "num": num.group(1) if num else "1",
                })
            return {
                "id": str(manga_id),
                "title": title,
                "url": url,
                "cover": cover,
                "poster": cover,
                "chapters": chapters,
                "src": self.sf,
            }
        except Exception as e:
            logger.error(f"[apc] get_manga: {e}")
            return None

    async def get_chapter(self, chapter_url: str):
        try:
            html = await self.get(chapter_url, headers=self.headers)
            if not html:
                return []
            soup = BeautifulSoup(html, "lxml")
            pages = []
            for img in soup.select(".reading-content img, .page-break img, .entry-content img"):
                src = (img.get("data-src") or img.get("src") or "").strip()
                if src.startswith("//"):
                    src = "https:" + src
                if src.startswith("http") and src not in pages:
                    pages.append(src)
            if not pages:
                for src in re.findall(r"https?://[^\"'\s<>]+/WP-manga/[^\"'\s<>]+\.(?:jpg|jpeg|png|webp)", html):
                    if src not in pages:
                        pages.append(src)
            return pages
        except Exception as e:
            logger.error(f"[apc] get_chapter: {e}")
            return []
