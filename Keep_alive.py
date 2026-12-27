"""Small keep-alive web server for Render / Koyeb / Railway hosts.

Started from ``bot.py`` only when ``PORT`` or ``KEEP_ALIVE`` is set, so local
runs stay unchanged. Provides a health page and a self-ping loop.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Optional

log = logging.getLogger("keep_alive")

# Optional alternative HTTP clients (tests may patch these).
try:
    import requests as requests  # noqa: F401
except Exception:  # pragma: no cover - requests is in requirements
    requests = None  # type: ignore[assignment]
try:
    import httpx as httpx  # noqa: F401
except Exception:  # pragma: no cover
    httpx = None  # type: ignore[assignment]


def _port() -> int:
    raw = os.getenv("PORT") or os.getenv("KEEP_ALIVE_PORT") or "0"
    try:
        return int(float(raw))
    except (TypeError, ValueError):
        return 0


def health_payload() -> dict:
    """JSON body returned by the health endpoint."""
    return {"status": "ok", "service": "auto-anime-bot"}


def health_page() -> str:
    """Small HTML health page."""
    return (
        "<!DOCTYPE html><html><head><title>Auto Anime Bot</title></head>"
        "<body><h1>Auto Anime Bot</h1><p>Status: OK</p></body></html>"
    )


class _HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        if self.path in ("/health", "/healthz", "/"):
            body = health_page().encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/json":
            body = json.dumps(health_payload()).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_response(404)
        self.end_headers()

    def log_message(self, *args):  # noqa: D401
        return


def start_health_server(port: Optional[int] = None) -> Optional[HTTPServer]:
    """Start the health HTTP server in a daemon thread. Returns the server or None."""
    port = port if port is not None else _port()
    if not port:
        return None
    try:
        srv = HTTPServer(("0.0.0.0", port), _HealthHandler)
    except OSError as exc:
        log.warning("health server could not bind on %s: %s", port, exc)
        return None
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    log.info("keep-alive health server on :%s", port)
    return srv


def ping(url: str, timeout: float = 10.0) -> Optional[int]:
    """Make one HTTP GET to *url* and return the status code (or None on error)."""
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return getattr(resp, "status", None) or getattr(resp, "code", None)
    except Exception as exc:  # noqa: BLE001
        log.debug("keep-alive ping failed: %s", exc)
        return None


def self_ping_loop(url: str, interval: float = 300.0, *, stop_event: threading.Event | None = None) -> None:
    """Ping *url* every *interval* seconds until *stop_event* is set."""
    stop_event = stop_event or threading.Event()
    while not stop_event.is_set():
        ping(url)
        stop_event.wait(interval)


def start(url: str | None = None, port: int | None = None, interval: float = 300.0) -> Optional[HTTPServer]:
    """Start the health server and (optionally) the self-ping loop."""
    srv = start_health_server(port)
    target = url or os.getenv("KEEP_ALIVE") or os.getenv("KEEP_ALIVE_URL") or ""
    if target and (target.startswith("http://") or target.startswith("https://")):
        threading.Thread(target=self_ping_loop, args=(target, interval), daemon=True).start()
        log.info("keep-alive self-ping to %s every %ss", target, interval)
    elif target and target.lower() in ("1", "true", "yes", "on"):
        p = port if port is not None else _port()
        if p:
            threading.Thread(
                target=self_ping_loop, args=(f"http://127.0.0.1:{p}/", interval), daemon=True
            ).start()
    return srv
