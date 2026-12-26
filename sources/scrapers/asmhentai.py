# Manhua-Bot - AsmHentai (adult)
from sources.base.scraper import Scraper
from bs4 import BeautifulSoup
from loguru import logger
from urllib.parse import quote_plus, urljoin
import re


class AsmHentaiWebs(Scraper):
    def __init__(self):
        super().__init__()
        self.url = "https://asmhentai.com"
        self.sf = "asmh"
        self.headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36", "Referer": self.url + "/"}

    async def search(self, query: str = ""):
        try:
            html = await self.get(f"{self.url}/search/?q={quote_plus(query)}", headers=self.headers)
            if not html:
                return []
            soup = BeautifulSoup(html, "lxml")
            out, seen = [], set()
            for a in soup.select("a[href]"):
                href = a.get("href") or ""
                m = re.search(r"/g/(\d+)/?", href)
                if not m:
                    continue
                gid = m.group(1)
                if gid in seen:
                    continue
                img = a.find("img")
                title = (a.get_text(" ", strip=True)
                         or (img.get("alt") if img else "")
                         or a.get("title") or "")
                if len(title) < 2:
                    title = f"AsmHentai #{gid}"
                seen.add(gid)
                cover = None
                if img and (img.get("data-src") or img.get("src")):
                    cover = urljoin(self.url, img.get("data-src") or img.get("src"))
                out.append({
                    "id": gid,
                    "title": title[:120],
                    "url": f"{self.url}/g/{gid}/",
                    "poster": cover,
                    "src": self.sf,
                })
                if len(out) >= 20:
                    break
            if not out:
                # some layouts only expose ids in the gallery links
                for gid in list(dict.fromkeys(re.findall(r"/g/(\d+)/", html)))[:20]:
                    out.append({
                        "id": gid,
                        "title": f"AsmHentai #{gid}",
                        "url": f"{self.url}/g/{gid}/",
                        "src": self.sf,
                    })
            return out
        except Exception as e:
            logger.error(f"[asmh] search: {e}")
            return []

    async def get_manga(self, manga_id: str):
        url = manga_id if str(manga_id).startswith("http") else f"{self.url}/g/{manga_id}/"
        try:
            html = await self.get(url, headers=self.headers)
            if not html:
                return None
            soup = BeautifulSoup(html, "lxml")
            title_el = soup.select_one("h1, h2.title, .book_name, .title")
            title = title_el.get_text(" ", strip=True) if title_el else str(manga_id)
            cover = None
            m = re.search(r"https?://images\.asmhentai\.com/[^\"'\s]+cover\.jpg", html)
            if m:
                cover = m.group(0)
            return {
                "id": str(manga_id),
                "title": title,
                "url": url,
                "cover": cover,
                "poster": cover,
                "chapters": [{"id": "1", "title": title, "url": url, "num": "1"}],
                "src": self.sf,
            }
        except Exception as e:
            logger.error(f"[asmh] get_manga: {e}")
            return None

    async def get_chapter(self, chapter_url: str):
        try:
            html = await self.get(chapter_url, headers=self.headers)
            if not html:
                return []
            # thumbnails: https://images.asmhentai.com/019/689347/1t.jpg -> full: .../1.jpg
            pairs = re.findall(r"(https?://images\.asmhentai\.com/\d+/\d+/)(\d+)t\.(jpg|jpeg|png|webp)", html)
            if not pairs:
                return []
            base = pairs[0][0]
            last = max(int(p[1]) for p in pairs)
            ext = pairs[0][2]
            return [f"{base}{i}.{ext}" for i in range(1, last + 1)]
        except Exception as e:
            logger.error(f"[asmh] get_chapter: {e}")
            return []
