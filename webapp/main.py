"""Web control panel for Auto-Anime-Bot.

Run with:  .venv/bin/uvicorn webapp.main:app --host 0.0.0.0 --port 8080
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
from pathlib import Path

import config
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi import Cookie
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates

ROOT = Path(__file__).resolve().parent.parent
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent / "templates"))

app = FastAPI(title="Auto-Anime-Bot Web", version="5.1")


def _supplied_token(request: Request, token: str | None = None,
                    x_panel_token: str | None = None, panel_token: str | None = None) -> str | None:
    return token or x_panel_token or panel_token or request.query_params.get("token")


def require_owner(request: Request,
                  token: str | None = Query(None),
                  x_panel_token: str | None = Header(None, alias="X-Panel-Token"),
                  panel_token: str | None = Cookie(None)) -> str:
    supplied = _supplied_token(request, token, x_panel_token, panel_token)
    expected = getattr(config, "WEB_PANEL_TOKEN", "") or ""
    if not expected or supplied != expected:
        raise HTTPException(status_code=401, detail="Authentication required")
    return supplied



logging.basicConfig(level=logging.INFO, format='{"ts":"%(asctime)s","lvl":"%(levelname)s","msg":"%(message)s"}')
log = logging.getLogger("aab.web")


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse(request, "index.html")


@app.get("/dashboard", response_class=HTMLResponse, dependencies=[Depends(require_owner)])
async def dashboard(request: Request):
    return templates.TemplateResponse(request, "dashboard.html")


@app.get("/search", response_class=HTMLResponse, dependencies=[Depends(require_owner)])
async def search_page(request: Request):
    return templates.TemplateResponse(request, "search.html")


@app.get("/api/health", dependencies=[Depends(require_owner)])
async def health():
    from autoanime.services import engines
    from autoanime.services.anime_search import available_anime_sources
    from autoanime.services import manga as manga_service
    return {
        "engines": engines.availability(),
        "anime_sources": [s[0] for s in available_anime_sources()],
        "manga_count": len(manga_service.list_manga_sources(include_adult=True)),
        "tube_count": 12,
    }


@app.get("/api/engines", dependencies=[Depends(require_owner)])
async def engines_stats():
    from autoanime.services import engines
    return {"stats": engines.stats(), "availability": engines.availability()}


@app.get("/api/search/anime", dependencies=[Depends(require_owner)])
async def search_anime(q: str = ""):
    if not q.strip():
        return {"results": []}
    from autoanime.services.anime_search import search_anime as _search
    try:
        hits = _search(q.strip())
    except Exception as exc:  # noqa: BLE001
        return JSONResponse({"error": str(exc)}, status_code=500)
    out = []
    for h in (hits or [])[:20]:
        out.append({"id": getattr(h, "id", None), "title": getattr(h, "title", str(h)),
                    "url": getattr(h, "url", None)})
    return {"results": out}


@app.get("/api/search/manga", dependencies=[Depends(require_owner)])
async def search_manga(q: str = ""):
    if not q.strip():
        return {"results": []}
    from autoanime.services.manga import search_manga as _search
    try:
        hits = _search(q.strip())
    except Exception as exc:  # noqa: BLE001
        return JSONResponse({"error": str(exc)}, status_code=500)
    out = []
    for h in (hits or [])[:20]:
        out.append({"id": getattr(h, "id", None), "title": getattr(h, "title", str(h)),
                    "source": getattr(h, "source", None)})
    return {"results": out}


@app.websocket("/ws/logs")
async def ws_logs(ws: WebSocket):
    supplied = ws.query_params.get("token") or ws.headers.get("x-panel-token") or ws.cookies.get("panel_token")
    expected = getattr(config, "WEB_PANEL_TOKEN", "") or ""
    if not expected or supplied != expected:
        await ws.close(code=1008)
        return
    await ws.accept()
    log_path = os.environ.get("LOG_FILE", str(ROOT / "AutoAnimeBot.log"))
    try:
        pos = 0
        if Path(log_path).exists():
            pos = Path(log_path).stat().st_size
        while True:
            await asyncio.sleep(1)
            p = Path(log_path)
            if not p.exists():
                continue
            size = p.stat().st_size
            if size < pos:
                pos = 0
            if size > pos:
                with open(p, "r", errors="replace") as fh:
                    fh.seek(pos)
                    chunk = fh.read()
                pos = size
                if chunk:
                    await ws.send_text(chunk)
    except WebSocketDisconnect:
        return
    except Exception:  # noqa: BLE001
        try:
            await ws.close()
        except Exception:  # noqa: BLE001
            pass


@app.get("/healthz")
async def healthz():
    return {"status": "ok"}


@app.get("/readyz")
async def readyz():
    from autoanime.services import engines
    from autoanime.services import manga as manga_service
    from autoanime.services.anime_search import available_anime_sources
    checks = {}
    try:
        import sqlite3
        db_path = os.environ.get("DB_PATH", str(ROOT / "data" / "autoanime.db"))
        conn = sqlite3.connect(db_path, timeout=2)
        conn.execute("SELECT 1")
        conn.close()
        checks["database"] = True
    except Exception:  # noqa: BLE001
        checks["database"] = False
    avail = engines.availability()
    checks["engines"] = any(v[0] for v in avail.values())
    checks["anime_sources"] = len(available_anime_sources()) > 0
    checks["manga_sources"] = len(manga_service.list_manga_sources(include_adult=True)) > 0
    ok = all(checks.values())
    return JSONResponse({"ready": ok, "checks": checks}, status_code=200 if ok else 503)


@app.get("/metrics", dependencies=[Depends(require_owner)])
async def metrics():
    from autoanime.services import engines
    from autoanime.services import manga as manga_service
    from autoanime.services.anime_search import available_anime_sources
    return {
        "engines": {k: {"ready": v[0], "detail": v[1]} for k, v in engines.availability().items()},
        "anime_sources": len(available_anime_sources()),
        "manga_sources": len(manga_service.list_manga_sources(include_adult=True)),
        "tube_sources": 12,
    }


@app.get("/api/premium/plans", dependencies=[Depends(require_owner)])
async def premium_plans():
    return {"plans": [
        {"id": "free", "name": "Free", "price_stars": 0, "features": ["5 downloads/day", "720p max"]},
        {"id": "pro", "name": "Pro", "price_stars": 250, "features": ["Unlimited downloads", "4K", "priority queue"]},
        {"id": "ultra", "name": "Ultra", "price_stars": 750, "features": ["Everything in Pro", "no ads", "custom branding"]},
    ]}
