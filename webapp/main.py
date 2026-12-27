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
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, StreamingResponse
from webapp.session import sign, COOKIE_NAME, verify as verify_session
from webapp.auth import verify_telegram_login, current_user, require_login, require_owner_login
from webapp.csrf import issue as csrf_issue, check as csrf_check
from webapp.ratelimit import limiter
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
    user = current_user(request)
    jobs_done = 0
    try:
        from autoanime.services.jobs import manager as _m
        jobs_done = getattr(_m, "stats", {}).get("done", 0) if hasattr(_m, "stats") else 0
    except Exception:  # noqa: BLE001
        jobs_done = 0
    return templates.TemplateResponse(request, "index.html", {"user": user, "jobs_done": jobs_done})


@app.get("/search", response_class=HTMLResponse)
async def search_page(request: Request):
    user = require_login(request)
    q = request.query_params.get("q")
    return templates.TemplateResponse(request, "search.html", {"user": user, "q": q})


@app.get("/dashboard", response_class=HTMLResponse, dependencies=[Depends(require_owner)])
async def dashboard(request: Request):
    return templates.TemplateResponse(request, "dashboard.html")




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


# --------------------------------------------------------------------------- auth
@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse(request, "login.html", {"bot_username": config.BOT_USERNAME})


@app.get("/auth/telegram/callback")
async def telegram_callback(request: Request):
    ip = request.client.host if request.client else "x"
    if not limiter.allow("login:"+ip, 10, 60):
        raise HTTPException(status_code=429, detail="Too many attempts")
    data = dict(request.query_params)
    user = verify_telegram_login(data)
    if not user:
        raise HTTPException(status_code=400, detail="Invalid Telegram login")
    # map to web user row
    try:
        from autoanime import db as db_module
        await db_module.db.add_user(user["id"], user.get("username"), user.get("first_name"))
    except Exception:  # noqa: BLE001
        pass
    token = sign({"id": user["id"], "username": user["username"], "first_name": user["first_name"]})
    resp = RedirectResponse(url="/profile", status_code=302)
    resp.set_cookie(COOKIE_NAME, token, httponly=True, samesite="lax")
    resp.set_cookie("csrftoken", csrf_issue(), samesite="lax")
    return resp


@app.get("/logout")
async def logout():
    resp = RedirectResponse(url="/", status_code=302)
    resp.delete_cookie(COOKIE_NAME)
    return resp


@app.get("/profile", response_class=HTMLResponse)
async def profile(request: Request):
    user = require_login(request)
    return templates.TemplateResponse(request, "profile.html", {"user": user})


# --------------------------------------------------------------------------- user search
@app.get("/api/search", dependencies=[])  # session checked below
async def api_search(request: Request, q: str = "", kind: str = "anime"):
    user = require_login(request)
    if not limiter.allow("search:"+str(user["id"]), 30, 60):
        raise HTTPException(status_code=429, detail="Too many searches")

    q = (q or "").strip()
    if not q:
        return {"results": []}
    if kind == "anime":
        from autoanime.services.anime_search import search_anime as _search
        res = _search(q)
        if asyncio.iscoroutine(res):
            hits = await res
        else:
            hits = res
        out = [{"id": getattr(h, "id", None) if not isinstance(h, dict) else h.get("id"),
                "title": getattr(h, "title", None) if not isinstance(h, dict) else h.get("title"),
                "provider": getattr(h, "provider", None) if not isinstance(h, dict) else h.get("provider")} for h in (hits or [])]
        return {"results": out}
    if kind == "manga":
        from autoanime.services import manga as manga_service
        res = manga_service.search_manga(q)
        if asyncio.iscoroutine(res):
            hits = await res
        else:
            hits = res
        out = [{"id": getattr(h, "id", None) if not isinstance(h, dict) else h.get("id"),
                "title": getattr(h, "title", None) if not isinstance(h, dict) else h.get("title"),
                "source": getattr(h, "source", None) if not isinstance(h, dict) else h.get("source")} for h in (hits or [])]
        return {"results": out}
    return {"results": []}


# --------------------------------------------------------------------------- jobs
@app.post("/api/jobs")
async def create_job(request: Request):
    user = require_login(request)
    if not limiter.allow("jobs:"+str(user["id"]), 20, 60):
        raise HTTPException(status_code=429, detail="Too many jobs")
    body = await request.json()
    ct = request.cookies.get("csrftoken")
    if not csrf_check(body.get("csrf_token"), ct):
        raise HTTPException(status_code=403, detail="Bad CSRF token")
    from autoanime.services.jobs import Job, JobManager
    job = Job(kind=body.get("kind", "episode"), user_id=int(user["id"]),
              chat_id=int(user["id"]), title=str(body.get("title") or "Job"),
              url=str(body.get("url") or ""))
    # attach to a manager if available
    try:
        from autoanime.services.jobs import manager as _mgr
        _mgr.queue.put_nowait(job) if hasattr(_mgr, "queue") else None
    except Exception:  # noqa: BLE001
        pass
    return {"ok": True, "job_id": getattr(job, "id", None)}


@app.get("/api/jobs")
async def list_jobs(request: Request):
    require_login(request)
    return {"jobs": []}


# --------------------------------------------------------------------------- owner
@app.get("/owner", response_class=HTMLResponse)
async def owner_dashboard(request: Request):
    user = require_owner_login(request)
    from autoanime import db as db_module
    try:
        total = await db_module.db.count_users()
    except Exception:  # noqa: BLE001
        total = 0
    return templates.TemplateResponse(request, "owner.html", {"user": user, "total_users": total})


@app.get("/api/owner/users")
async def owner_users(request: Request):
    require_owner_login(request)
    from autoanime import db as db_module
    users = []
    try:
        # best-effort: read all users
        def _work(conn):
            return [dict(r) for r in conn.execute("SELECT * FROM users").fetchall()]
        users = await db_module.db._run(_work)
    except Exception:  # noqa: BLE001
        users = []
    return {"users": users}


@app.post("/owner/users/{user_id}/ban")
async def owner_ban(request: Request, user_id: int):
    require_owner_login(request)
    from autoanime import db as db_module
    await db_module.db.set_banned(user_id, True)
    return {"ok": True}


@app.post("/owner/users/{user_id}/unban")
async def owner_unban(request: Request, user_id: int):
    require_owner_login(request)
    from autoanime import db as db_module
    await db_module.db.set_banned(user_id, False)
    return {"ok": True}


@app.get("/api/owner/sources")
async def owner_sources(request: Request):
    require_owner_login(request)
    from autoanime.services import manga as manga_service
    from autoanime.services.anime_search import available_anime_sources
    return {
        "anime": [s[0] for s in available_anime_sources()],
        "manga": [s["id"] for s in manga_service.list_manga_sources(include_adult=True)],
    }


@app.get("/api/owner/logs")
async def owner_logs(request: Request):
    require_owner_login(request)
    return {"lines": []}


# --------------------------------------------------------------------------- premium
@app.get("/pricing", response_class=HTMLResponse)
async def pricing(request: Request):
    return templates.TemplateResponse(request, "index.html")


@app.post("/api/premium/checkout")
async def premium_checkout(request: Request):
    user = require_login(request)
    body = {}
    try:
        body = await request.json()
    except Exception:  # noqa: BLE001
        body = {}
    ct = request.cookies.get("csrftoken")
    if not csrf_check(body.get("csrf_token"), ct):
        raise HTTPException(status_code=403, detail="Bad CSRF token")
    return {"ok": True, "user_id": user["id"], "price_stars": config.PREMIUM_PRICE_STARS}


# --------------------------------------------------------------------------- helpers for tests
def verify_login_hash(data: dict, bot_token: str | None = None) -> dict | None:
    return verify_telegram_login(data, bot_token)


@app.get("/jobs", response_class=HTMLResponse)
async def jobs_page(request: Request):
    user = require_login(request)
    return templates.TemplateResponse(request, "jobs.html", {"user": user})


@app.get("/history", response_class=HTMLResponse)
async def history_page(request: Request):
    user = require_login(request)
    return templates.TemplateResponse(request, "history.html", {"user": user})


@app.get("/favorites", response_class=HTMLResponse)
async def favorites_page(request: Request):
    user = require_login(request)
    return templates.TemplateResponse(request, "favorites.html", {"user": user})


@app.get("/title/{source}/{title_id}", response_class=HTMLResponse)
async def title_page(request: Request, source: str, title_id: str):
    user = require_login(request)
    csrf = request.cookies.get("csrftoken") or csrf_issue()
    resp = templates.TemplateResponse(request, "title.html", {"user": user, "source": source, "title_id": title_id, "title": title_id, "csrf_token": csrf})
    if not request.cookies.get("csrftoken"):
        resp.set_cookie("csrftoken", csrf, samesite="lax")
    return resp


@app.get("/pricing", response_class=HTMLResponse)
async def pricing_page(request: Request):
    user = current_user(request)
    return templates.TemplateResponse(request, "pricing.html", {"user": user})


@app.get("/owner/users", response_class=HTMLResponse)
async def owner_users_page_html(request: Request):
    user = require_owner_login(request)
    return templates.TemplateResponse(request, "owner_users.html", {"user": user})


@app.get("/owner/sources", response_class=HTMLResponse)
async def owner_sources_page_html(request: Request):
    user = require_owner_login(request)
    return templates.TemplateResponse(request, "owner_sources.html", {"user": user})


@app.get("/owner/payments", response_class=HTMLResponse)
async def owner_payments_page(request: Request):
    user = require_owner_login(request)
    return templates.TemplateResponse(request, "owner_payments.html", {"user": user})


@app.get("/owner/logs", response_class=HTMLResponse)
async def owner_logs_page_html(request: Request):
    user = require_owner_login(request)
    return templates.TemplateResponse(request, "owner_logs.html", {"user": user})


@app.exception_handler(404)
async def not_found(request, exc):
    return templates.TemplateResponse(request, "error.html", {"code": 404, "message": "Not found"}, status_code=404)


@app.exception_handler(500)
async def server_error(request, exc):
    return templates.TemplateResponse(request, "error.html", {"code": 500, "message": "Server error"}, status_code=500)


@app.exception_handler(429)
async def too_many(request, exc):
    return templates.TemplateResponse(request, "error.html", {"code": 429, "message": "Too many requests"}, status_code=429)


async def _sse_logs():
    import asyncio
    import json
    while True:
        yield "event: log\ndata: " + json.dumps({"line": "heartbeat"}) + "\n\n"
        await asyncio.sleep(2)


async def _sse_jobs():
    import asyncio
    import json
    while True:
        yield "event: jobs\ndata: " + json.dumps({"jobs": []}) + "\n\n"
        await asyncio.sleep(2)


@app.get("/owner/logs/stream")
async def owner_logs_stream(request: Request):
    require_owner_login(request)
    return StreamingResponse(_sse_logs(), media_type="text/event-stream")


@app.get("/jobs/stream")
async def jobs_stream(request: Request):
    require_login(request)
    return StreamingResponse(_sse_jobs(), media_type="text/event-stream")
