#!/usr/bin/env python3
"""End-to-end bot test with a mock Telegram client — no bot token needed.

Flow that is exercised for real:
    live search (hianime) -> episodes -> stream resolve
    -> source video (short generated clip stands in for the network download)
    -> 5 FFmpeg encodes -> thumbnail -> upload to store channel
    -> caption + quality buttons (callback in PM, t.me deep link in channel)
    -> OG upload + sample/screenshot bundle (SS_UPLOAD)
    -> quality button press -> file copied to the user
    -> /start dl_<token> deep link -> file copied to the user

Run:  python scripts/e2e_test.py      (or TEST_MODE=1 python bot.py)
"""
from __future__ import annotations

import asyncio
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

TMP = tempfile.mkdtemp(prefix="aab_e2e_")
OWNER = 999
MAIN_CHANNEL = -1001111111111
LOG_CHANNEL = -1002222222222
CLOUD_CHANNEL = -1003333333333

os.environ["DATA_DIR"] = TMP
os.environ["DB_PATH"] = str(Path(TMP) / "e2e.db")
os.environ["DOWNLOAD_DIR"] = str(Path(TMP) / "downloads")
os.environ["OWNER_ID"] = str(OWNER)
os.environ["MAIN_CHANNEL"] = str(MAIN_CHANNEL)
os.environ["LOG_CHANNEL"] = str(LOG_CHANNEL)
os.environ["CLOUD_CHANNEL"] = str(CLOUD_CHANNEL)
os.environ["BACKUP_CHANNEL"] = ""
os.environ["BOT_USERNAME"] = "mock_bot"
os.environ["SS_UPLOAD"] = "1"
os.environ["OG_UPLOAD"] = "1"
os.environ["ENCODE"] = "1"
os.environ["LOG_ON_MAIN"] = "0"
os.environ["TEST_MODE"] = "1"
os.environ.setdefault("FONT_DIR", str(Path(TMP) / "fonts"))

import config  # noqa: E402
from autoanime import db as db_module  # noqa: E402
from autoanime.handlers import callbacks, start as start_handlers  # noqa: E402
from autoanime.services.jobs import Job, manager  # noqa: E402
from autoanime.testing import MockCallbackQuery, MockChat, MockClient, MockMessage, MockUser  # noqa: E402
from autoanime.ui.send import LivePanel  # noqa: E402
from autoanime.ui.templates import decode_deeplink, make_ep_key  # noqa: E402

RESULTS: list[tuple[bool, str, str]] = []


def step(ok: bool, name: str, detail: str = "") -> bool:
    RESULTS.append((bool(ok), name, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""), flush=True)
    return bool(ok)


def buttons_of(markup) -> list:
    rows = getattr(markup, "inline_keyboard", None) or []
    return [b for row in rows for b in row]


def url_buttons(markup) -> list:
    return [b for b in buttons_of(markup) if getattr(b, "url", None)]


def cb_buttons(markup) -> list:
    return [b for b in buttons_of(markup) if getattr(b, "callback_data", None)]


def make_source_clip(path: Path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = config.FFMPEG
    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=24:duration=2",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
        "-shortest", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "28",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "64k", str(path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0 or not path.exists():
        raise RuntimeError(f"ffmpeg sample source failed: {proc.stderr[-300:]}")
    return str(path)


async def live_search_stage() -> dict:
    """Real network stage: hianime search -> episodes -> stream resolve."""
    from anime_sources import search_provider
    from anime_sources.base import get_provider
    info = {"provider": "hianime", "results": 0, "episodes": 0, "stream_host": "", "error": ""}
    try:
        hits = await asyncio.wait_for(
            asyncio.to_thread(search_provider, "hianime", "solo leveling"), timeout=40)
        info["results"] = len(hits)
        if not hits:
            info["error"] = "search returned 0 results"
            return info
        raw_id = str(hits[0]["id"]).split(":", 1)[-1]
        prov = get_provider("hianime")
        eps = await asyncio.wait_for(asyncio.to_thread(prov.episodes, raw_id), timeout=40)
        info["episodes"] = len(eps or [])
        info["title"] = hits[0]["title"]
        if eps:
            resolved = await asyncio.wait_for(asyncio.to_thread(prov.resolve, eps[0].url), timeout=40)
            streams = getattr(resolved, "streams", None) or []
            if streams:
                url = getattr(streams[0], "url", None) or (streams[0].get("url") if isinstance(streams[0], dict) else "")
                info["stream_host"] = url.split("/")[2] if "://" in str(url) else str(url)[:40]
    except Exception as exc:  # noqa: BLE001
        info["error"] = f"{type(exc).__name__}: {exc}"
    return info


async def live_tube_stage() -> dict:
    """Real network stage: tube search (hentaiocean) -> video page -> stream URL."""
    from autoanime.services import tube as tube_service
    info = {"hits": 0, "title": "", "stream": "", "ext": "", "error": ""}
    try:
        hits = await asyncio.wait_for(
            asyncio.to_thread(tube_service.search_tube, "sakura", ["hentaiocean"], 2), timeout=45)
        info["hits"] = len(hits)
        if not hits:
            info["error"] = "tube search returned 0 results"
            return info
        info["title"] = hits[0]["title"]
        res = await asyncio.wait_for(
            asyncio.to_thread(tube_service.resolve_tube, hits[0]["url"], "hentaiocean"), timeout=45)
        info["stream"] = res.stream_url
        info["ext"] = res.ext
    except Exception as exc:  # noqa: BLE001
        info["error"] = f"{type(exc).__name__}: {exc}"
    return info


async def run() -> int:
    await db_module.db.init()
    mock = MockClient(username="mock_bot")
    user = MockUser(OWNER, "Tester", "tester")

    # ---- 1. live search / episodes / resolve -------------------------------
    info = await live_search_stage()
    step(info["results"] > 0 and info["episodes"] > 0 and bool(info["stream_host"]),
         "live search -> episodes -> stream resolve",
         f"{info.get('title', '')!r} results={info['results']} eps={info['episodes']} "
         f"host={info['stream_host']} {info['error']}".strip())

    # ---- 2. source video (download stand-in) --------------------------------
    workdir = Path(TMP) / "job_e2e"
    source = make_source_clip(workdir / "source.mp4")
    step(Path(source).stat().st_size > 1000, "source video ready",
         f"{Path(source).stat().st_size // 1024} KB generated clip (download stand-in)")

    # ---- 3. encode 5 qualities + upload + publish ----------------------------
    job = Job(
        kind="episode", user_id=OWNER, chat_id=OWNER, title="Solo Leveling",
        season="1", episode="1", url="hianime://mock", source="hianime",
        qualities=[p.key for p in __import__("autoanime.services.encoder", fromlist=["x"]).active_qualities()],
        synopsis="Test run through the mock client.", genres=["Action", "Fantasy"],
        score=8.5, year="2024", announce=True,
    )
    manager.attach(mock)
    panel = LivePanel(mock, OWNER, "<b>Starting…</b>")
    await panel.start()
    err = ""
    try:
        await asyncio.wait_for(manager._encode_and_publish(job, source, workdir, panel), timeout=240)
    except Exception as exc:  # noqa: BLE001
        err = f"{type(exc).__name__}: {exc}"
    step(not err, "5 encodes + upload + publish finished", err or "no error")

    ep_key = make_ep_key("Solo Leveling", "1", "1")
    files = await db_module.db.get_files(ep_key)
    keys = sorted(f["quality"] for f in files)
    step(keys[:5] == ["0", "1", "2", "3", "4"], "5 qualities stored in DB",
         f"quality keys={keys}")
    step("og" in keys, "OG upload stored", f"keys={keys}")

    # ---- 4. channel post: caption + buttons ----------------------------------
    posts = [m for m in mock.find(MAIN_CHANNEL) if m.reply_markup and "Solo Leveling" in (m.caption or "")]
    step(bool(posts), "channel post with caption sent", f"{len(posts)} post(s)")
    post = posts[-1] if posts else None
    caption = (post.caption if post else "") or ""
    step(all(x in caption for x in ("Solo Leveling", "Quality", "Season", "Episode")),
         "caption has title / season / episode / quality", caption[:90].replace("\n", " "))
    urls = url_buttons(post.reply_markup) if post else []
    dl_urls = [b for b in urls if "t.me/mock_bot?start=dl_" in (b.url or "")]
    quality_dl = [b for b in dl_urls if "Original" not in (b.text or "")]
    step(len(quality_dl) == 5 and len(dl_urls) == 6,
         "channel buttons are t.me deep links (5 qualities + OG)",
         f"{len(dl_urls)} deep-link buttons ({len(quality_dl)} qualities)")
    step(any("Sample & Screenshots" in (b.text or "") for b in urls),
         "sample & screenshots button present (SS_UPLOAD)", f"url buttons={len(urls)}")
    step(any("Original" in (b.text or "") for b in buttons_of(post.reply_markup)) if post else False,
         "Original (OG) button present", "")

    # ---- 5. PM card: callback quality buttons ---------------------------------
    pm_msgs = mock.find(OWNER)
    pm_buttons = []
    for m in pm_msgs:
        if m.reply_markup:
            pm_buttons += cb_buttons(m.reply_markup)
    get_buttons = [b for b in pm_buttons if (b.callback_data or "").startswith(f"get:{ep_key}:")]
    quality_get = [b for b in get_buttons if not (b.callback_data or "").endswith(":og")]
    step(len(quality_get) == 5 and len(get_buttons) == 6,
         "PM card has 5 callback quality buttons (+ OG)",
         f"{[b.callback_data for b in quality_get][:2]}…")

    # ---- 6. press a quality button (callback) ---------------------------------
    copied_before = len(mock.copied)
    cb = MockCallbackQuery(data=f"get:{ep_key}:0", from_user=user,
                           message=MockMessage(1, MockChat(OWNER), text="card"))
    await callbacks._get_file(mock, cb, cb.data)
    last = mock.copied[-1] if len(mock.copied) > copied_before else None
    step(bool(last) and last["to"] == OWNER, "quality callback copies file to user",
         f"copied={last} answer={cb.answers[-1] if cb.answers else None}")

    # ---- 7. deep link /start dl_<token> ---------------------------------------
    ok_dl = False
    detail = ""
    if dl_urls:
        token = dl_urls[0].url.split("start=dl_", 1)[1]
        decoded = decode_deeplink(token)
        detail = f"decoded={decoded}"
        copied_before = len(mock.copied)
        started = await start_handlers.deliver_deeplink(mock, user.id, "dl_" + token)
        ok_dl = bool(started and started[0]) and len(mock.copied) > copied_before
        detail += f" result={started}"
    step(ok_dl, "deep link delivers the quality file", detail)

    # ---- 8. /start dl_<token> through the command handler --------------------
    ok_cmd = False
    if dl_urls:
        token = dl_urls[0].url.split("start=dl_", 1)[1]
        copied_before = len(mock.copied)
        msg = MockMessage(500, MockChat(OWNER), text=f"/start dl_{token}", from_user=user)
        await start_handlers.start_cmd(mock, msg)
        ok_cmd = len(mock.copied) > copied_before
    step(ok_cmd, "/start dl_<token> handler sends the file", "")

    # ---- 9. tube path: live search -> resolve (site scraper / yt-dlp) ---------
    tinfo = await live_tube_stage()
    step(tinfo["hits"] > 0 and bool(tinfo["stream"]),
         "tube: live search -> video page -> stream URL",
         f"{tinfo['title'][:30]!r} hits={tinfo['hits']} ext={tinfo['ext']} "
         f"{tinfo['stream'][:48]} {tinfo['error']}".strip())
    tube_url = (tinfo["stream"] and tinfo["title"]) and "https://hentaiocean.com/watch/mock" or "https://hentaiocean.com/watch/mock"

    # ---- 10. tube job: yt-dlp download (stand-in) -> 5 encodes -> upload ------
    from autoanime.services import tube as tube_mod
    from autoanime.services.encoder import active_qualities

    tube_work = Path(TMP) / "tube_job_e2e"
    tube_clip = make_source_clip(tube_work / "source.mp4")
    orig_download = tube_mod.download_tube

    def fake_download(url, workdir, progress_q=None, **kw):
        if progress_q is not None:
            progress_q.put({"percent": "50%", "speed": "2.0 MB/s", "status": "Downloading video with yt-dlp…"})
            progress_q.put({"finished": True, "filename": tube_clip, "percent": "100%"})
        return {"ok": True, "file": tube_clip, "bytes": Path(tube_clip).stat().st_size,
                "resolved": {"stream_url": kw.get("resolved").stream_url if kw.get("resolved") else tube_url}}

    tube_mod.download_tube = fake_download
    tube_title = "Tube E2E Test"
    tube_job = Job(
        kind="tube", user_id=OWNER, chat_id=OWNER, title=tube_title,
        season="1", episode="1", url=tube_url, source="hentaiocean",
        qualities=[p.key for p in active_qualities()], announce=True,
    )
    terr = ""
    try:
        await asyncio.wait_for(manager._run_episode(tube_job), timeout=240)
    except Exception as exc:  # noqa: BLE001
        terr = f"{type(exc).__name__}: {exc}"
    finally:
        tube_mod.download_tube = orig_download
    step(not terr, "tube job: yt-dlp acquire -> 5 encodes -> upload", terr or "no error")

    tube_key = make_ep_key(tube_title, "1", "1")
    tube_files = await db_module.db.get_files(tube_key)
    tube_quals = sorted(f["quality"] for f in tube_files if f["quality"] != "og")
    step(tube_quals == ["0", "1", "2", "3", "4"], "tube job: 5 qualities stored in DB",
         f"keys={sorted(f['quality'] for f in tube_files)}")
    tube_posts = [m for m in mock.find(MAIN_CHANNEL)
                  if m.reply_markup and tube_title in (m.caption or "")]
    tube_post = tube_posts[-1] if tube_posts else None
    tube_dl = [b for b in (url_buttons(tube_post.reply_markup) if tube_post else [])
               if "t.me/mock_bot?start=dl_" in (b.url or "") and "Original" not in (b.text or "")]
    step(bool(tube_post) and len(tube_dl) == 5 and "Quality" in (tube_post.caption or ""),
         "tube job: channel caption + 5 quality buttons",
         f"posts={len(tube_posts)} quality_buttons={len(tube_dl)}")
    pm_tube = []
    for m in mock.find(OWNER):
        if m.reply_markup:
            pm_tube += [b.callback_data for b in cb_buttons(m.reply_markup)
                        if (b.callback_data or "").startswith(f"get:{tube_key}:")]
    pm_tube_quals = [d for d in pm_tube if not d.endswith(":og")]
    step(len(pm_tube_quals) == 5 and len(pm_tube) == 6,
         "tube job: PM card has 5 callback quality buttons (+ OG)", f"{len(pm_tube)} buttons")

    # ---- 11. tube handlers: result -> quality picker -> enqueue ---------------
    from autoanime.handlers import tube as tube_handlers
    from autoanime.handlers.state import TUBE_CACHE

    tok = "e2etube1"
    TUBE_CACHE[tok] = {"query": "sakura", "results": [{
        "title": "Sakura Tube", "url": tube_url, "source": "hentaiocean",
        "source_name": "HentaiOcean", "poster": ""}], "ts": 0.0, "selected": None}
    while not manager.queue.empty():
        manager.queue.get_nowait()
    cb = MockCallbackQuery(data=f"tpick:{tok}:0", from_user=user,
                           message=MockMessage(1, MockChat(OWNER), text="results"))
    await tube_handlers.cb_pick(mock, cb, tok, "0")
    pick_markup = mock.edits[-1]["reply_markup"]
    pick_datas = [b.callback_data for row in pick_markup.inline_keyboard for b in row
                  if (b.callback_data or "").startswith(f"tq:{tok}:0:")]
    cb2 = MockCallbackQuery(data=f"tqa:{tok}:0", from_user=user,
                            message=MockMessage(1, MockChat(OWNER), text="quality"))
    await tube_handlers.cb_download_all(mock, cb2, tok, "0")
    queued = manager.queue.get_nowait() if not manager.queue.empty() else None
    step(len(pick_datas) == 5 and queued is not None and queued.kind == "tube" and len(queued.qualities) == 5,
         "tube handlers: result -> quality picker -> queue job",
         f"quality_buttons={len(pick_datas)} job={getattr(queued, 'kind', None)} quals={len(getattr(queued, 'qualities', []))}")
    TUBE_CACHE.pop(tok, None)

    # ---- summary --------------------------------------------------------------
    passed = sum(1 for ok, _, _ in RESULTS if ok)
    total = len(RESULTS)
    print("-" * 72)
    print(f"E2E RESULT: {passed}/{total} checks passed")
    print(f"mock calls: {len(mock.calls)} | messages: {len(mock.sent)} | copies: {len(mock.copied)}")
    shutil.rmtree(workdir, ignore_errors=True)
    return 0 if passed == total else 1


if __name__ == "__main__":
    code = asyncio.run(run())
    sys.exit(code)
