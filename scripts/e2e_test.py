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
    -> pass 4: favorites, ranges ("1-3"), ±100 pagination, mapped channel
       upload + main-channel Download button, user-session fallback, force-sub
       admin UI, poster channel post, /getlog file, admin session guard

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

    # ---- 12. pass 4: favorites + range download handlers ----------------------
    from autoanime import db as _db
    from autoanime.handlers import admin as admin_handlers, anime as anime_handlers
    from autoanime.handlers import channels as channel_handlers, manga as manga_handlers
    from autoanime.handlers.state import ANIME_CACHE, MANGA_CACHE, PENDING, POST_FLOW, RANGE_STATE

    while not manager.queue.empty():
        manager.queue.get_nowait()
    uid = OWNER
    fav_tok = "e2efav01"
    rng_tok = "e2erng01"
    result = {"title": "E2E Range Show", "provider": "hianime", "id": "e2e-range"}
    eps = [{"number": str(i), "url": f"https://example.test/{i}"} for i in range(1, 21)]
    ANIME_CACHE[fav_tok] = {
        "query": "E2E Range Show", "results": [result], "ts": 0.0,
        "selected": {"idx": 0, "result": result, "episodes": eps, "meta": None, "current_ep": None},
    }
    ANIME_CACHE[rng_tok] = {
        "query": "E2E Range Show", "results": [result], "ts": 0.0,
        "selected": {"idx": 0, "result": result, "episodes": eps, "meta": None, "current_ep": None},
    }
    cb = MockCallbackQuery(data=f"afav:{fav_tok}:0:1", from_user=user,
                           message=MockMessage(1, MockChat(uid), text="eps"))
    await anime_handlers.cb_favorite(mock, cb, fav_tok, "0", True, "1")
    fav_saved = await _db.db.is_favorite(uid, "hianime", "e2e-range")
    step(fav_saved, "favorites: toggle adds the anime")
    msg = MockMessage(2, MockChat(uid), text="/favorites", from_user=user)
    await anime_handlers.favorites_cmd(mock, msg)
    fav_card = mock.find(uid)[-1]
    step("E2E Range Show" in fav_card.text and "favopen:" in str(fav_card.reply_markup), "favorites: /favorites lists it")

    cb = MockCallbackQuery(data=f"arng:{rng_tok}:0", from_user=user,
                           message=MockMessage(3, MockChat(uid), text="eps"))
    await anime_handlers.cb_range_prompt(mock, cb, rng_tok, "0")
    pending = PENDING.pop(uid, None)
    msg = MockMessage(4, MockChat(uid), text="1-3", from_user=user)
    await anime_handlers.finish_range(mock, msg, "1-3", pending or {})
    picker = mock.find(uid)[-1]
    picker_ok = "Range selected" in picker.text and any(
        (b.callback_data or "").startswith(f"arr:{rng_tok}:0:1:3") for b in buttons_of(picker.reply_markup))
    cb = MockCallbackQuery(data=f"arr:{rng_tok}:0:1:3", from_user=user,
                           message=MockMessage(5, MockChat(uid), text="range"))
    await anime_handlers.cb_range_start(mock, cb, rng_tok, "0", "1", "3")
    range_jobs = []
    while not manager.queue.empty():
        range_jobs.append(manager.queue.get_nowait())
    step(picker_ok and [j.episode for j in range_jobs] == ["1", "2", "3"],
         "range download: '1-3' enqueues 3 episode jobs", f"jobs={[j.episode for j in range_jobs]}")
    RANGE_STATE.pop(uid, None)
    await _db.db.remove_favorite(uid, "hianime", "e2e-range")

    # manga range
    mng_tok = "e2emng01"
    chapters = [{"num": i, "title": f"Chapter {i}", "url": f"https://m.test/{i}"} for i in range(1, 11)]
    MANGA_CACHE[mng_tok] = {
        "query": "E2E Manga", "results": [], "ts": 0.0,
        "selected": {"idx": 0, "result": {"source": "manhuaplus", "source_name": "ManhuaPlus"},
                     "series": {"title": "E2E Manga", "chapters": chapters}},
    }
    cb = MockCallbackQuery(data=f"mrng:{mng_tok}:0", from_user=user,
                           message=MockMessage(6, MockChat(uid), text="ch"))
    await manga_handlers.cb_chapter_range(mock, cb, mng_tok, "0")
    pending = PENDING.pop(uid, None)
    msg = MockMessage(7, MockChat(uid), text="2-4", from_user=user)
    await manga_handlers.finish_manga_range(mock, msg, "2-4", pending or {})
    manga_jobs = []
    while not manager.queue.empty():
        manga_jobs.append(manager.queue.get_nowait())
    step([j.episode for j in manga_jobs] == ["2", "3", "4"] and all(j.kind == "manga" for j in manga_jobs),
         "manga range: '2-4' enqueues 3 chapter jobs", f"jobs={[j.episode for j in manga_jobs]}")
    MANGA_CACHE.pop(mng_tok, None)

    # ---- 13. pagination ±100 + range parser + auto button styles ---------------
    from autoanime.ui import templates as _tpl
    from autoanime.ui.keys import DANGER, PRIMARY, SUCCESS, auto_style
    from autoanime.utils.ranges import parse_range
    big_s = _tpl.search_result_buttons("tok12345", [{"title": f"T{i}"} for i in range(250)], 15)
    big_t = _tpl.tube_result_buttons("tok12345", [{"title": f"T{i}", "source_name": "S"} for i in range(250)], 15)
    big_m = _tpl.pager_rows(lambda p: f"msearch:tok12345:{p}", 15, 25)
    labels_s = [b.text for row in big_s.inline_keyboard for b in row]
    labels_t = [b.text for row in big_t.inline_keyboard for b in row]
    labels_m = [b.text for row in big_m for b in row]
    step("⏪ -100" in labels_s and "+100 ⏩" in labels_s and "⏪ -100" in labels_t and "+100 ⏩" in labels_t
         and "⏪ -100" in labels_m and "+100 ⏩" in labels_m,
         "pagination: ±100 jump buttons on anime / manga / tube lists")
    pos12, err12 = parse_range("1-12", 24)
    all_pos, err_all = parse_range("all", 30, max_count=10)
    step(pos12 == list(range(1, 13)) and err12 is None and all_pos == [] and "10" in (err_all or ""),
         "range parser: '1-12' + 'all' limit")
    step(auto_style("Cancel") == DANGER and auto_style("Download") == SUCCESS and auto_style("Info") == PRIMARY,
         "buttons: auto colour style from label")

    # ---- 14. mapped channel publish + main Download button ---------------------
    from autoanime.services.jobs import Job as _Job2
    from autoanime.ui.templates import make_ep_key as _mk_key
    mapped_id = -1004444444444
    mock.add_channel(mapped_id, "E2E Mapped Channel", username="e2emapped")
    await _db.db.set_mapped_channel("Mapped E2E Show", mapped_id, title="E2E Mapped Channel",
                                    username="e2emapped")
    mapped_work = Path(TMP) / "mapped_job"
    mapped_work.mkdir(exist_ok=True)
    old_cfg = {k: getattr(config, k) for k in (
        "MAIN_CHANNEL", "LOG_CHANNEL", "CLOUD_CHANNEL", "OG_UPLOAD", "SS_UPLOAD",
        "ENCODE_ENABLED", "LOG_ON_MAIN", "SEPARATE_CHANNEL_UPLOAD")}
    try:
        config.LOG_CHANNEL = 0
        config.CLOUD_CHANNEL = 0
        config.OG_UPLOAD = False
        config.SS_UPLOAD = False
        config.ENCODE_ENABLED = False
        config.LOG_ON_MAIN = False
        config.SEPARATE_CHANNEL_UPLOAD = False
        mjob = _Job2(kind="episode", user_id=OWNER, chat_id=OWNER, title="Mapped E2E Show",
                     season="1", episode="5", source="hianime",
                     qualities=[config.DEFAULT_QUALITY], announce=True)
        mpanel = LivePanel(mock, OWNER, "<b>start</b>")
        await mpanel.start()
        merr = ""
        try:
            await asyncio.wait_for(manager._encode_and_publish(mjob, source, mapped_work, mpanel), timeout=120)
        except Exception as exc:  # noqa: BLE001
            merr = f"{type(exc).__name__}: {exc}"
        mrows = await _db.db.get_files(_mk_key("Mapped E2E Show", "1", "5"))
        m_body = [m for m in mock.find(mapped_id)
                  if m.reply_markup and "Mapped E2E Show" in ((m.caption or "") + (m.text or ""))
                  and "Quality" in ((m.caption or "") + (m.text or ""))]
        m_urls = [b.url for b in buttons_of(m_body[-1].reply_markup) if getattr(b, "url", None)] if m_body else []
        main_body = [m for m in mock.find(MAIN_CHANNEL)
                     if m.reply_markup and "Mapped E2E Show" in ((m.caption or "") + (m.text or ""))
                     and "Quality" in ((m.caption or "") + (m.text or ""))]
        dl_btn = [b for b in buttons_of(main_body[-1].reply_markup) if b.text == "📥 Download"] if main_body else []
        step(not merr and mrows and all(int(r["chat_id"]) == mapped_id for r in mrows)
             and m_body and any("t.me/mock_bot?start=dl_" in (u or "") for u in m_urls)
             and dl_btn and dl_btn[0].url == "https://t.me/e2emapped",
             "mapped channel: upload to mapped channel + main Download button",
             merr or f"files={len(mrows)} mapped_posts={len(m_body)} main_posts={len(main_body)}")
    finally:
        for k, v in old_cfg.items():
            setattr(config, k, v)
        await _db.db.remove_mapping(anime_key="mapped e2e show")

    # ---- 15. user session: graceful fallback, then working with fake ------------
    from autoanime.services import user_session
    from autoanime.testing import MockUserSession
    user_session.reset_client()
    old_cfg2 = {k: getattr(config, k) for k in ("SESSION", "API_ID", "API_HASH", "SEPARATE_CHANNEL_UPLOAD", "LOG_CHANNEL")}
    try:
        config.SESSION = ""
        config.SEPARATE_CHANNEL_UPLOAD = True
        config.LOG_CHANNEL = 0
        mgr_job = _Job2(kind="episode", user_id=OWNER, chat_id=OWNER, title="E2E Session Fallback", episode="1")
        target = await manager._resolve_target_channel(mgr_job)
        notice = mock.find(OWNER)[-1]
        step(target is None and "SESSION" in notice.text,
             "user session missing: clear message + main-channel fallback")

        msg = MockMessage(50, MockChat(OWNER), text="/makechannel E2E No Session", from_user=user)
        await channel_handlers.makechannel_cmd(mock, msg)
        step("SESSION" in mock.find(OWNER)[-1].text, "user session missing: /makechannel explains what to set")

        fake = MockUserSession(first_channel_id=-100557)
        user_session.set_client(fake)
        config.SESSION = "e2e-fake-session"
        config.API_ID = 1
        config.API_HASH = "e2e"
        msg = MockMessage(51, MockChat(OWNER), text="/makechannel E2E Session Show", from_user=user)
        await channel_handlers.makechannel_cmd(mock, msg)
        mapped = await _db.db.get_mapped_channel("E2E Session Show")
        step(mapped is not None and int(mapped["chat_id"]) == -100557 and fake.created and fake.promoted,
             "user session set: /makechannel creates + maps the channel")
        await _db.db.remove_mapping(anime_key="e2e session show")
        msg = MockMessage(52, MockChat(OWNER), text="/makechannel E2E Session Show", from_user=user)
        await channel_handlers.makechannel_cmd(mock, msg)
        step(any("E2E Session Show" in (m.text or "") for m in mock.find(OWNER)[-3:]),
             "user session set: /makechannel works again (reuses channel)")
        await _db.db.remove_mapping(anime_key="e2e session show")
    finally:
        user_session.reset_client()
        for k, v in old_cfg2.items():
            setattr(config, k, v)

    # ---- 16. force-sub admin UI --------------------------------------------------
    from autoanime.utils import fsub as _fsub
    fsub_cid = -100556
    mock.add_channel(fsub_cid, "E2E Fsub", username="e2efsub")
    msg = MockMessage(60, MockChat(OWNER), text="/fsubadd @e2efsub", from_user=user)
    await channel_handlers.fsubadd_cmd(mock, msg)
    fch = await _db.db.get_fsub_channel(fsub_cid)
    step(fch is not None and fch["mode"] == "off", "force-sub: /fsubadd adds the channel")
    cb = MockCallbackQuery(data=f"fsub:toggle:{fsub_cid}", from_user=user,
                           message=MockMessage(61, MockChat(OWNER), text="fsub"))
    await channel_handlers.fsub_callback(mock, cb, "toggle", str(fsub_cid))
    fch2 = await _db.db.get_fsub_channel(fsub_cid)
    locked = not await _fsub.is_subscribed(mock, 5002)
    await _db.db.add_fsub_request(fsub_cid, 5002)
    unlocked = await _fsub.is_subscribed(mock, 5002)
    step(fch2 is not None and fch2["mode"] == "on" and locked and unlocked,
         "force-sub: toggle join-request mode + request counts as subscribed")
    cb = MockCallbackQuery(data=f"fsub:del:{fsub_cid}", from_user=user,
                           message=MockMessage(62, MockChat(OWNER), text="fsub"))
    await channel_handlers.fsub_callback(mock, cb, "del", str(fsub_cid))
    step(await _db.db.get_fsub_channel(fsub_cid) is None, "force-sub: remove channel from the admin panel")

    # ---- 17. poster channel: add, brand, post flow -------------------------------
    poster_cid = -100555
    mock.add_channel(poster_cid, "E2E Poster Ch", username="e2eposter")
    mock.add_member(poster_cid, OWNER, "creator")
    msg = MockMessage(70, MockChat(OWNER), text="/addchnl @e2eposter", from_user=user)
    await channel_handlers.addchnl_cmd(mock, msg)
    saved_ch = await _db.db.get_user_channel(OWNER, poster_cid)
    msg = MockMessage(71, MockChat(OWNER), text="/brand E2E Brand", from_user=user)
    await channel_handlers.brand_cmd(mock, msg)
    brand_ok = await _db.db.get_user_setting(OWNER, "brand", "") == "E2E Brand"
    cb = MockCallbackQuery(data="pch:pick", from_user=user,
                           message=MockMessage(72, MockChat(OWNER), text="pick"))
    await channel_handlers.cb_post(mock, cb, "pick", f"{poster_cid}:-")
    pending = PENDING.pop(OWNER, None)
    msg = MockMessage(73, MockChat(OWNER), text="E2E channel post", from_user=user)
    await channel_handlers.finish_post_text(mock, msg, "E2E channel post", pending or {})
    pending = PENDING.pop(OWNER, None)
    msg = MockMessage(74, MockChat(OWNER), text="Watch - https://example.com | Join - t.me/e2eposter",
                      from_user=user)
    await channel_handlers.finish_post_buttons(mock, msg, "Watch - https://example.com | Join - t.me/e2eposter",
                                               pending or {})
    cb = MockCallbackQuery(data="pch:go", from_user=user,
                           message=MockMessage(75, MockChat(OWNER), text="preview"))
    await channel_handlers.cb_post(mock, cb, "go", "")
    posted = [m for m in mock.find(poster_cid) if "E2E channel post" in ((m.text or "") + (m.caption or ""))]
    posted_urls = [b.url for b in buttons_of(posted[-1].reply_markup) if getattr(b, "url", None)] if posted else []
    step(saved_ch is not None and brand_ok and posted
         and "https://example.com" in posted_urls and "https://t.me/e2eposter" in posted_urls,
         "poster channel: /addchnl + /brand + post with buttons")
    await _db.db.remove_user_channel(OWNER, poster_cid)
    POST_FLOW.pop(OWNER, None)

    # ---- 18. admin session guard + /getlog file ----------------------------------
    log_file = Path(TMP) / "AutoAnimeBot.log"
    log_file.write_text("2026-01-01 00:00:00 INFO e2e log line\n")
    old_cfg3 = {k: getattr(config, k) for k in ("SESSION", "API_ID", "API_HASH", "LOG_FILE",
                                                "SEPARATE_CHANNEL_UPLOAD")}
    try:
        config.SESSION = ""
        config.API_ID = 0
        config.API_HASH = ""
        config.LOG_FILE = str(log_file)
        await _db.db.set_setting("separate_upload", "0")
        config.SEPARATE_CHANNEL_UPLOAD = False
        user_session.reset_client()
        cb = MockCallbackQuery(data="adm:toggle:separate_upload", from_user=user,
                               message=MockMessage(80, MockChat(OWNER), text="manage"))
        await admin_handlers.cb_admin(mock, cb, "toggle", "separate_upload")
        guarded = (not config.SEPARATE_CHANNEL_UPLOAD) and cb.answers and cb.answers[-1][1] \
            and "SESSION" in (cb.answers[-1][0] or "")
        step(guarded, "admin: separate-channel toggle refuses without SESSION + explains")
        msg = MockMessage(81, MockChat(OWNER), text="/getlog", from_user=user)
        await admin_handlers.getlog_cmd(mock, msg)
        docs = [m for m in mock.find(OWNER) if m.kind == "document"]
        step(bool(docs) and "AutoAnimeBot.log" in (docs[-1].caption or ""), "/getlog sends the log file")
    finally:
        for k, v in old_cfg3.items():
            setattr(config, k, v)

    # ---- 19. pass 5: /engines admin view + engine layer + revived sources --------
    from autoanime.services import engines as _engines
    from autoanime.services.anime_search import available_anime_sources as _avail_anime
    _engines.reset_stats()
    _engines.record("http", True)
    _engines.record("aria2_cli", False, "e2e probe")
    msg = MockMessage(90, MockChat(OWNER), text="/engines", from_user=user)
    await admin_handlers.engines_cmd(mock, msg)
    eng_cards = [m for m in mock.find(OWNER) if "Download engines" in (m.text or "")]
    eng_text = eng_cards[-1].text if eng_cards else ""
    step(bool(eng_cards) and "ffmpeg_hls" in eng_text and "aria2_cli" in eng_text
         and "e2e probe" in eng_text,
         "/engines admin view shows per-engine win/fail counts + last error")
    cb = MockCallbackQuery(data="adm:engines", from_user=user,
                           message=MockMessage(91, MockChat(OWNER), text="manage"))
    await admin_handlers.cb_admin(mock, cb, "engines", "")
    step(bool(mock.edits) and "Download engines" in (mock.edits[-1].get("text") or ""),
         "manage -> engines callback refreshes the engine card")
    order_ok = (_engines.order_for("https://cdn.example/master.m3u8")[0] == "ffmpeg_hls"
                and _engines.order_for("https://cdn.example/ep.mp4")[:2] == ["aria2_rpc", "aria2_cli"]
                and _engines.order_for("https://tube.example/watch/1", kind="tube_page")[0] == "ytdlp"
                and "aria2_cli" not in _engines.order_for("https://cdn.example/ep.mp4", max_bytes=1))
    step(order_ok and _engines.stats()["engines"]["http"]["success"] == 1
         and _engines.stats()["engines"]["aria2_cli"]["failure"] == 1,
         "engine fallback order by source kind + stats counters")
    from autoanime.services import manga as _manga_svc
    an_ids = [sid for sid, _ in _avail_anime()]
    manga_ids = [m["id"] for m in _manga_svc.list_manga_sources(include_adult=True)]
    step("aniwave" in an_ids and "gogo" not in an_ids and len(manga_ids) >= 45
         and {"flamecomics", "vortexscans", "zazamanga", "lectovela"} <= set(manga_ids),
         "pass 5 revived + catalog sources registered (5 anime, 45+ manga)")
    from autoanime.handlers.start import about_cmd
    msg = MockMessage(92, MockChat(OWNER), text="/about", from_user=user)
    await about_cmd(mock, msg)
    about_cards = [m for m in mock.find(OWNER) if "About" in (m.text or "") or "About this bot" in (m.text or "")]
    about_text = about_cards[-1].text if about_cards else ""
    step("Download engines" in about_text and "Credits" not in about_text and "GPL" not in about_text,
         "/about shows engines and no credits/license block")
    _engines.reset_stats()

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
