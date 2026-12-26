#!/usr/bin/env python3
"""Live health check for every registered manga source (and anime provider).

For each source it runs the real pipeline:
    search -> resolve series/chapters -> fetch page list -> download first page

Usage:
    python scripts/healthcheck.py                 # manga sources, table output
    python scripts/healthcheck.py --anime         # anime providers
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
        seed = hits[0]
        res["example"] = str(seed.get("title") or "")[:40]
        res["stage"] = "series"
        series = await asyncio.wait_for(
            manga_svc.resolve_series(sid, seed=seed), timeout=60
        )
        if not series or not series.get("chapters"):
            res["error"] = "series has no chapters"
            return res
        res["chapters"] = len(series["chapters"])
        res["stage"] = "pages"
        # last chapter is usually the first one (oldest, small); try a few
        chapters = series["chapters"]
        pages = []
        for ch in ([chapters[-1]] + chapters[:2]):
            pages = await asyncio.wait_for(
                manga_svc.fetch_pages(sid, ch, series), timeout=45
            )
            if pages:
                break
        res["pages"] = len(pages)
        if not pages:
            res["error"] = "no page images"
            return res
        res["stage"] = "download"
        size = await _fetch_first_image(pages[0], str(series.get("url") or ""))
        res["img_bytes"] = size
        if size <= 0:
            res["error"] = "first page image did not download"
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--query", default="solo leveling")
    ap.add_argument("--anime", action="store_true")
    ap.add_argument("--ids", default="")
    ap.add_argument("--jobs", type=int, default=10)
    ap.add_argument("--json", default="")
    args = ap.parse_args()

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
