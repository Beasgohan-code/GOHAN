# HentaiFox (adult) scraper — new source added in pass 2
from sources.base.scraper import Scraper
from bs4 import BeautifulSoup
from loguru import logger
from urllib.parse import quote_plus, urljoin
import re


class HentaiFoxWebs(Scraper):
    def __init__(self):
        super().__init__()
        self.url = "https://hentaifox.com"
        self.sf = "hfox"
        self.headers = {"User-Agent": "Mozilla/5.0", "Referer": self.url + "/"}

    async def search(self, query: str = ""):
        try:
            html = await self.get(f"{self.url}/search/?q={quote_plus(query)}", headers=self.headers)
            if not html:
                return []
            soup = BeautifulSoup(html, "lxml")
            out, seen = [], set()
            for a in soup.select("a[href]"):
                m = re.search(r"/gallery/(\d+)/?", a.get("href") or "")
                if not m:
                    continue
                gid = m.group(1)
                if gid in seen:
                    continue
                img = a.find("img")
                title = (a.get_text(" ", strip=True)
                         or (img.get("alt") if img else "")
                         or a.get("title") or "")
                title = re.sub(r"\s+", " ", title).strip()
                if len(title) < 2:
                    continue  # skip thumbnail-only links; the title link comes next
                cover = None
                if img and (img.get("data-src") or img.get("src")):
                    cover = urljoin(self.url, img.get("data-src") or img.get("src"))
                seen.add(gid)
                out.append({
                    "id": gid,
                    "title": title[:120],
                    "url": f"{self.url}/gallery/{gid}/",
                    "poster": cover,
                    "src": self.sf,
                })
                if len(out) >= 20:
                    break
            return out
        except Exception as e:
            logger.error(f"[hfox] search: {e}")
            return []

    async def get_manga(self, manga_id: str):
        m = re.search(r"/gallery/(\d+)", str(manga_id))
        gid = m.group(1) if m else str(manga_id)
        url = f"{self.url}/gallery/{gid}/"
        try:
            html = await self.get(url, headers=self.headers)
            if not html:
                return None
            soup = BeautifulSoup(html, "lxml")
            title_el = soup.select_one("h1")
            title = title_el.get_text(" ", strip=True) if title_el else f"HentaiFox #{gid}"
            cover = None
            mc = re.search(r"https?://[^\"'\s]+/cover\.(?:jpg|webp|png)", html)
            if mc:
                cover = mc.group(0)
            return {
                "id": gid,
                "title": title,
                "url": url,
                "cover": cover,
                "poster": cover,
                "chapters": [{"id": "1", "title": title, "url": url, "num": "1"}],
                "src": self.sf,
            }
        except Exception as e:
            logger.error(f"[hfox] get_manga: {e}")
            return None

    async def get_chapter(self, chapter_url: str):
        try:
            html = await self.get(chapter_url, headers=self.headers)
            if not html:
                return []
            mt = re.search(r"Pages:\s*(\d+)", html)
            thumbs = re.findall(r"(https?://i\d+\.hentaifoxcd\.com/[^\"'\s]+/)\d+t\.(?:jpg|webp|png)", html)
            if not thumbs:
                return []
            base = thumbs[0]
            count = int(mt.group(1)) if mt else len(set(thumbs))
            count = max(1, min(count, 300))
            return [f"{base}{i}.webp" for i in range(1, count + 1)]
        except Exception as e:
            logger.error(f"[hfox] get_chapter: {e}")
            return []
