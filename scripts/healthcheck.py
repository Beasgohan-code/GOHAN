#!/usr/bin/env python3
"""Live health check for every registered manga source (and anime provider).

For each source it runs the real pipeline:
    search -> resolve series/chapters -> fetch page list -> download first page

Usage:
    python scripts/healthcheck.py                 # manga sources, table output
    python scripts/healthcheck.py --anime         # anime providers
    python scripts/healthcheck.py --tube          # tube sites (search → resolve → yt-dlp sample)
    python scripts/healthcheck.py --json out.json # save raw results
    python scripts/healthcheck.py --query "one piece"

Exit code is 0 when every tested source passes, 1 otherwise.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

os.environ.setdefault("DATA_DIR", "/tmp/autoanime-health-data")
os.environ.setdefault("DB_PATH", "/tmp/autoanime-health-data/health.db")
os.environ.setdefault("DOWNLOAD_DIR", "/tmp/autoanime-health-data/dl")

from autoanime.services import manga as manga_svc  # noqa: E402


async def _fetch_first_image(url: str, referer: str = "") -> int:
    try:
        from curl_cffi import requests as cr
        headers = {"Referer": referer} if referer else {}
        r = await asyncio.to_thread(
            cr.get, url, headers=headers, impersonate="chrome", timeout=25
        )
        if r.status_code == 200 and len(r.content) > 500:
            return len(r.content)
    except Exception:
        pass
    try:
        import httpx
        async with httpx.AsyncClient(follow_redirects=True) as c:
            r = await c.get(url, headers={"User-Agent": "Mozilla/5.0",
                                          **({"Referer": referer} if referer else {})},
                            timeout=25)
            if r.status_code == 200 and len(r.content) > 500:
                return len(r.content)
    except Exception:
        pass
    return 0


async def check_source(sid: str, query: str, adult: bool) -> dict:
    t0 = time.time()
    res = {"id": sid, "adult": adult, "ok": False, "stage": "search",
           "results": 0, "chapters": 0, "pages": 0, "img_bytes": 0,
           "error": "", "example": ""}
    try:
        hits = await asyncio.wait_for(
            asyncio.to_thread(lambda: asyncio.run(manga_svc.get_scraper(sid).search(query))),
            timeout=45,
        )
        hits = [h for h in (hits or []) if isinstance(h, dict) and (h.get("url") or h.get("id"))]
        res["results"] = len(hits)
        if not hits:
            res["error"] = "search returned 0 results"
            return res
        res["stage"] = "series"
        chapters_count, pages_count, size = 0, 0, 0
        got_series = False
        for seed in hits[:4]:
            res["example"] = str(seed.get("title") or "")[:40]
            try:
                series = await asyncio.wait_for(
                    manga_svc.resolve_series(sid, seed=seed), timeout=60
                )
            except Exception:  # noqa: BLE001
                series = None
            chapters = (series or {}).get("chapters") or []
            if not chapters:
                continue
            got_series = True
            chapters_count = max(chapters_count, len(chapters))
            order = [chapters[-1]] + chapters[:3] + chapters[-3:]
            seen_ch = set()
            for ch in order:
                key = ch.get("url") or ch.get("title")
                if key in seen_ch:
                    continue
                seen_ch.add(key)
                try:
                    pages = await asyncio.wait_for(
                        manga_svc.fetch_pages(sid, ch, series), timeout=45
                    )
                except Exception:  # noqa: BLE001
                    pages = []
                if not pages:
                    continue
                pages_count = max(pages_count, len(pages))
                res["stage"] = "download"
                for img_url in pages[:3]:
                    size = await _fetch_first_image(img_url, str(series.get("url") or ""))
                    if size > 0:
                        break
                if size > 0:
                    break
            if size > 0:
                break
        res["chapters"] = chapters_count
        res["pages"] = pages_count
        if not got_series:
            res["error"] = "series has no chapters"
            return res
        if pages_count == 0:
            res["error"] = "no page images"
            return res
        res["img_bytes"] = size
        if size <= 0:
            res["error"] = "page images found but none downloaded"
            return res
        res["ok"] = True
        res["stage"] = "done"
        return res
    except asyncio.TimeoutError:
        res["error"] = f"timeout at {res['stage']}"
        return res
    except Exception as exc:  # noqa: BLE001
        res["error"] = f"{type(exc).__name__}: {exc}"[:120]
        return res
    finally:
        res["sec"] = round(time.time() - t0, 1)


async def run_manga(query: str, ids: list[str] | None, jobs: int) -> list[dict]:
    srcs = manga_svc.list_manga_sources(include_adult=True)
    if ids:
        srcs = [s for s in srcs if s["id"] in ids]
    sem = asyncio.Semaphore(max(1, jobs))

    async def guarded(entry):
        async with sem:
            return await check_source(entry["id"], query, entry["adult"])

    return list(await asyncio.gather(*(guarded(s) for s in srcs)))


def print_manga_table(rows: list[dict]) -> None:
    print(f"{'source':<14}{'adult':<7}{'status':<8}{'hits':>5}{'chaps':>7}{'pages':>7}"
          f"{'img_kb':>8}{'sec':>6}  example / error")
    print("-" * 100)
    for r in rows:
        state = "KEEP" if r["ok"] else "FAIL"
        note = r["example"] if r["ok"] else r["error"]
        print(f"{r['id']:<14}{'yes' if r['adult'] else 'no':<7}{state:<8}{r['results']:>5}"
              f"{r['chapters']:>7}{r['pages']:>7}{r['img_bytes'] // 1024:>8}{r.get('sec', 0):>6.1f}  {note}")
    ok = sum(1 for r in rows if r["ok"])
    print("-" * 100)
    print(f"healthy: {ok}/{len(rows)}")


async def run_anime(query: str) -> list[dict]:
    from autoanime.services.anime_search import available_anime_sources, get_episodes
    from anime_sources import search_provider
    from anime_sources.base import get_provider
    async def one(pid, name):
        t0 = time.time()
        row = {"id": pid, "name": name, "ok": False, "results": 0, "chapters": 0,
               "pages": 0, "img_bytes": 0, "error": "", "example": ""}
        try:
            hits = await asyncio.wait_for(asyncio.to_thread(search_provider, pid, query), timeout=40)
            row["results"] = len(hits)
            if not hits:
                row["error"] = "search returned 0 results"
                return row
            hit = hits[0]
            row["example"] = str(hit.get("title") or "")[:40]
            raw_id = str(hit.get("id", "")).split(":", 1)[-1]
            eps = await asyncio.wait_for(asyncio.to_thread(get_provider(pid).episodes, raw_id), timeout=40)
            row["chapters"] = len(eps or [])
            if not eps:
                row["error"] = "no episodes"
                return row
            try:
                resolved = await asyncio.wait_for(
                    asyncio.to_thread(get_provider(pid).resolve, eps[0].url), timeout=40)
                streams = getattr(resolved, "streams", None) or []
                row["pages"] = len(streams)
                if streams:
                    row["ok"] = True
                else:
                    row["error"] = "resolve returned 0 streams"
            except Exception as exc:  # noqa: BLE001
                row["error"] = f"resolve: {type(exc).__name__}: {exc}"[:100]
        except asyncio.TimeoutError:
            row["error"] = "timeout"
        except Exception as exc:  # noqa: BLE001
            row["error"] = f"{type(exc).__name__}: {exc}"[:100]
        finally:
            row["sec"] = round(time.time() - t0, 1)
        return row

    pairs = list(available_anime_sources())
    rows = list(await asyncio.gather(*(one(pid, name) for pid, name in pairs)))
    return rows


# ---------------------------------------------------------------------------
# Tube sites (pass 3): search → resolve video page → yt-dlp sample download
# ---------------------------------------------------------------------------
TUBE_QUERIES = {
    "hentaicity": "sakura", "hentaiocean": "sakura", "hentaicheeks": "sakura",
    "hentaihavenli": "gals", "hentaish": "sakura", "henvids": "otonari",
    "hentaicab": "rakuen", "hentaigasm": "sakura", "hmvmania": "sakura",
    "myhentaimovie": "sakura", "onlyhentaistuff": "sakura", "hentaiplay": "sakura",
}


async def check_tube_source(sid: str, query: str = "") -> dict:
    import shutil
    import tempfile
    from tube_sources import TUBE_SOURCES
    from autoanime.services import tube as tube_svc

    t0 = time.time()
    q = query or TUBE_QUERIES.get(sid, "sakura")
    res = {"id": sid, "name": sid, "ok": False, "stage": "search", "results": 0,
           "chapters": 0, "pages": 0, "img_bytes": 0, "sample_bytes": 0,
           "error": "", "example": "", "stream": ""}
    try:
        if sid not in TUBE_SOURCES:
            res["error"] = "not registered"
            return res
        src = TUBE_SOURCES[sid]
        hits = await asyncio.wait_for(asyncio.to_thread(src.search, q, 4), timeout=45)
        res["results"] = len(hits or [])
        if not hits:
            res["error"] = f"search returned 0 results ({q})"
            return res
        res["example"] = str(hits[0].title or "")[:40]
        res["stage"] = "resolve"
        resolved = None
        last_err = ""
        for hit in hits[:3]:
            try:
                resolved = await asyncio.wait_for(asyncio.to_thread(src.resolve, hit.url), timeout=45)
                if resolved and resolved.stream_url:
                    res["pages"] = 1
                    res["chapters"] = 1
                    res["stream"] = f"{resolved.kind}:{resolved.ext}"
                    res["example"] = str(getattr(resolved, "title", "") or hit.title)[:40]
                    break
            except Exception as exc:  # noqa: BLE001
                last_err = f"{type(exc).__name__}: {exc}"[:100]
        if not resolved:
            res["error"] = f"resolve failed: {last_err}"
            return res
        res["stage"] = "download"
        tmp = tempfile.mkdtemp(prefix=f"hc_tube_{sid}_")
        try:
            dl = await asyncio.wait_for(
                asyncio.to_thread(tube_svc.download_tube, hit.url, tmp, resolved=resolved, max_bytes=400_000),
                timeout=100,
            )
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        if not dl.get("ok"):
            res["error"] = str(dl.get("error") or "yt-dlp failed")[:110]
            return res
        res["sample_bytes"] = int(dl.get("bytes") or 0)
        if res["sample_bytes"] < 10_000:
            res["error"] = f"yt-dlp sample too small ({res['sample_bytes']} bytes)"
            return res
        res["ok"] = True
        res["stage"] = "done"
        return res
    except asyncio.TimeoutError:
        res["error"] = f"timeout at {res['stage']}"
        return res
    except Exception as exc:  # noqa: BLE001
        res["error"] = f"{type(exc).__name__}: {exc}"[:120]
        return res
    finally:
        res["sec"] = round(time.time() - t0, 1)


async def run_tube(ids: list[str] | None, query: str, jobs: int) -> list[dict]:
    from tube_sources import TUBE_SOURCE_IDS

    sids = [s for s in TUBE_SOURCE_IDS if (not ids or s in ids)]
    sem = asyncio.Semaphore(max(1, jobs))

    async def guarded(sid):
        async with sem:
            return await check_tube_source(sid, query if query != "solo leveling" else "")

    return list(await asyncio.gather(*(guarded(s) for s in sids)))


def print_tube_table(rows: list[dict]) -> None:
    print(f"{'tube source':<18}{'status':<8}{'hits':>5}{'res':>4}{'sample_kb':>10}{'sec':>6}  stream / error")
    print("-" * 104)
    for r in rows:
        state = "KEEP" if r["ok"] else "FAIL"
        note = f"{r['stream']} {r['example']}" if r["ok"] else r["error"]
        print(f"{r['id']:<18}{state:<8}{r['results']:>5}{r['pages']:>4}"
              f"{r.get('sample_bytes', 0) // 1024:>10}{r.get('sec', 0):>6.1f}  {note}"[:128])
    ok = sum(1 for r in rows if r["ok"])
    print("-" * 104)
    print(f"healthy tube sources: {ok}/{len(rows)}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--query", default="solo leveling")
    ap.add_argument("--anime", action="store_true")
    ap.add_argument("--tube", action="store_true")
    ap.add_argument("--ids", default="")
    ap.add_argument("--jobs", type=int, default=10)
    ap.add_argument("--json", default="")
    args = ap.parse_args()

    if args.tube:
        ids = [s.strip() for s in args.ids.split(",") if s.strip()] or None
        rows = asyncio.run(run_tube(ids, args.query, args.jobs))
        print_tube_table(rows)
        ok = all(r["ok"] for r in rows)
        if args.json:
            Path(args.json).write_text(json.dumps(rows, indent=2))
        return 0 if ok else 1
    if args.anime:
        rows = asyncio.run(run_anime(args.query))
        for r in rows:
            state = "KEEP" if r["ok"] else "FAIL"
            note = r["example"] if r["ok"] else r["error"]
            print(f"{r['id']:<14}{state:<7}res={r['results']:<4}eps={r['chapters']:<4}"
                  f"streams={r['pages']:<4}{r.get('sec', 0):>5.1f}s  {note}")
        ok = sum(1 for r in rows if r["ok"])
        print(f"healthy anime providers: {ok}/{len(rows)}")
    else:
        ids = [s.strip() for s in args.ids.split(",") if s.strip()] or None
        rows = asyncio.run(run_manga(args.query, ids, args.jobs))
        print_manga_table(rows)
        ok = all(r["ok"] for r in rows)
        if args.json:
            Path(args.json).write_text(json.dumps(rows, indent=2))
        return 0 if ok else 1
    if args.json:
        Path(args.json).write_text(json.dumps(rows, indent=2))
    return 0 if all(r["ok"] for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
