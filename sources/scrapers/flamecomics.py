
from sources.base.scraper import Scraper
import json
from bs4 import BeautifulSoup
from urllib.parse import urlparse, urljoin, quote, quote_plus
import re
from loguru import logger
from sources.base.utils import DEAULT_MSG_FORMAT
class FlameComicsWebs(Scraper):
    def __init__(self):
      super().__init__()
      self.url = "https://flamecomics.xyz"
      self.sf = "fc"
      self.thumbnail = 'https://flamecomics.xyz/_next/image?url=https%3A%2F%2Fcdn.flamecomics.xyz%2Fseries%2F{id}%2Fthumbnail.png&w=1920&q=100'
      self.manga_url = "https://flamecomics.xyz/series/{id}"
      self.manga_api_id = "https://flamecomics.xyz/_next/data/CCokIcwOARfLGc-auhM_F/series/{id}.json"
      self.page_image = "https://cdn.flamecomics.xyz/uploads/images/series/{id}/{token}/{name}"
      self.sm_data = "CCokIcwOARfLGc-auhM_F"
      self.bg = True
      self.headers = {
        "Accept": "*/*",
        "Host": "flamecomics.xyz",
        "Connection": "keep-alive",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36",
      }
    def normalize(self, text):
      return ' '.join(text.lower().strip().split())
    async def search(self, query: str = ""):
      url = "https://flamecomics.xyz/api/series"
      content = await self.get(url, rjson=True, headers=self.headers)
      results = []
      search_normalized = self.normalize(query)
      if isinstance(content, list):
        for data in content:
          if not isinstance(data, dict) or "label" not in data:
            continue
          title_normalized = self.normalize(data["label"])
          if search_normalized in title_normalized:
            data['title'] = data["label"]
            data['poster'] = self.thumbnail.format(id = str(data["id"]))
            data['url'] = self.manga_url.format(id = str(data["id"]))
            results.append(data)
      return results
    async def get_chapters(self, data, page: int=1):
      results = data
      content = await self.get(results['url'], headers=self.headers)
      if content:
        bs = BeautifulSoup(content, "html.parser")
        container = bs.find("script", {"id": "__NEXT_DATA__"})
        content = json.loads(container.text.strip()) if container else None
        if content:
          results['chapters'] = content['props']['pageProps']['chapters']
          content = content['props']['pageProps']['series']
          results['id'] = content['series_id']
          description = content['description']
          geners = ", ".join([g for g in content['tags']])
          results['msg'] = DEAULT_MSG_FORMAT.format(
            title=results['title'],
            status=results['status'] if "status" in results else "N/A",
            genres=geners,
            summary=description[:200],
            url=results['url']
          )
      return results
    def iter_chapters(self, data, page: int=1):
      chapters_list = []
      if not data or 'chapters' not in data or not data['chapters']:
        return []
      for card in data['chapters']:
        chapters_list.append({
            "title": f"Chapter {card['chapter']}",
            "url": f"{data['url']}/{card['token']}",
            "token": card['token'],
            "images": card.get('images') or {},
            "sid": card['series_id'],
            "manga_title": data['title'],
            "poster": data['poster'] if 'poster' in data else None,
        })
      return chapters_list[(page - 1) * 60:page * 60] if page != 1 else chapters_list
    async def get_pictures(self, data, url=None):
      # resolve_pages calls get_pictures(chapter_url, legacy_data) while older
      # callers pass (data, url) — accept either order.
      legacy = data if isinstance(data, dict) else (url if isinstance(url, dict) else {})
      page_url = data if isinstance(data, str) and data.startswith("http") else (
        url if isinstance(url, str) and url.startswith("http") else "")
      # legacy: chapter objects carried the image map inline
      try:
        if isinstance(legacy.get('images'), dict) and legacy['images']:
          sid = legacy.get('sid') or legacy.get('series_id')
          return [
            self.page_image.format(token=legacy['token'], id=sid, name=str(img["name"]))
            for img in legacy['images'].values()
          ]
      except Exception:
        pass
      # 2026: fetch the chapter page and read __NEXT_DATA__.props.pageProps.chapter
      chap_url = page_url
      if not chap_url and legacy.get('token'):
        chap_url = f"{self.url}/series/{legacy.get('sid') or legacy.get('series_id')}/{legacy['token']}"
      if not chap_url:
        return []
      try:
        content = await self.get(chap_url, headers=self.headers)
        if not content:
          return []
        bs = BeautifulSoup(content, "html.parser")
        container = bs.find("script", {"id": "__NEXT_DATA__"})
        if not container:
          return []
        pp = json.loads(container.text.strip()).get('props', {}).get('pageProps', {})
        chapter = pp.get('chapter') or {}
        images = chapter.get('images') or {}
        sid = chapter.get('series_id') or legacy.get('sid')
        token = pp.get('token') or legacy.get('token')
        if not images or not sid or not token:
          return []
        return [
          self.page_image.format(token=token, id=sid, name=str(img["name"]))
          for img in images.values() if isinstance(img, dict) and img.get("name")
        ]
      except Exception as exc:
        logger.warning(f"[flamecomics] get_pictures: {exc}")
        return []
    async def get_updates(self):
        return []
