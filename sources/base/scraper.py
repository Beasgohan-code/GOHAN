"""Shared sync HTTP helper for Manhua-Bot scrapers.

Uses a browser-impersonating ``curl_cffi`` session first (it passes most TLS
fingerprint and Cloudflare challenges that plain ``requests`` fails on), then
falls back to ``requests`` / ``cloudscraper``.  This mirrors the fix used by
AniwatchTvdl's ``base.py`` (``make_session(impersonate="chrome124")``).
"""

from __future__ import annotations

from asyncio import to_thread

import requests
from cloudscraper import create_scraper

try:  # curl_cffi is optional at import time; the requests fallback still works
    from curl_cffi import requests as curl_requests
except Exception:  # pragma: no cover - only when curl_cffi is not installed
    curl_requests = None

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


class Scraper:
    _shared_scraper = None
    _shared_session = None
    _shared_curl = None

    def __init__(self):
        if Scraper._shared_scraper is None:
            Scraper._shared_scraper = create_scraper()
        if Scraper._shared_curl is None and curl_requests is not None:
            try:
                Scraper._shared_curl = curl_requests.Session(impersonate="chrome")
                Scraper._shared_curl.headers.update(BROWSER_HEADERS)
            except Exception:  # pragma: no cover - older curl_cffi builds
                Scraper._shared_curl = None
        if Scraper._shared_session is None:
            Scraper._shared_session = requests.Session()
            Scraper._shared_session.headers.update(BROWSER_HEADERS)
        self.scraper = Scraper._shared_scraper
        self.session = Scraper._shared_curl or Scraper._shared_session
        self._requests = Scraper._shared_session

    def close(self):
        pass

    @staticmethod
    def _merge_headers(kwargs: dict, url: str) -> dict:
        headers = dict(BROWSER_HEADERS)
        headers.update(kwargs.get("headers") or {})
        # several sites check the referer for search / image endpoints
        headers.setdefault("Referer", url)
        kwargs = dict(kwargs)
        kwargs["headers"] = headers
        return kwargs

    @staticmethod
    def _ok(response) -> bool:
        return response is not None and 200 <= int(response.status_code) < 300

    async def _request(self, method: str, url: str, *args, rjson=None, cs=None,
                       timeout=30, **kwargs):
        kwargs = dict(kwargs)
        if "timeout" not in kwargs:
            kwargs["timeout"] = timeout
        kwargs = self._merge_headers(kwargs, url)
        # Browser-impersonating curl always goes first: it passes the TLS /
        # Cloudflare checks that make cloudscraper return a 403 HTML page
        # (a 403 is not an exception, so it would never fall through).
        # ``cs`` is kept for call-site compatibility and only documents which
        # client the scraper originally expected.
        del cs
        attempts = [c for c in (self._shared_curl, self.scraper) if c is not None]
        last = None
        for client in attempts:
            try:
                call = getattr(client, method)
                response = await to_thread(call, url, *args, **kwargs)
                if self._ok(response):
                    return response.json() if rjson else response.text
                last = response
            except Exception as exc:  # noqa: BLE001 - try the next client
                last = exc
        del last
        return None

    async def get(self, url, rjson=None, cs=None, timeout=30, *args, **kwargs):
        return await self._request("get", url, *args, rjson=rjson, cs=cs,
                                   timeout=timeout, **kwargs)

    async def post(self, url, rjson=None, cs=None, timeout=30, *args, **kwargs):
        return await self._request("post", url, *args, rjson=rjson, cs=cs,
                                   timeout=timeout, **kwargs)
