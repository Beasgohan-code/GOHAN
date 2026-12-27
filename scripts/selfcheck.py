#!/usr/bin/env python3
"""Self-check: imports, UI cards, buttons, scrapers registry, encoder test.

Runs without Telegram credentials.  Use before deploying.

    python scripts/selfcheck.py            # fast checks
    python scripts/selfcheck.py --encode   # also runs a real ffmpeg test encode
    python scripts/selfcheck.py --poster   # also renders a poster (needs network)
"""

from __future__ import annotations

import asyncio
import os
import stat
import subprocess
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

TMP = tempfile.mkdtemp(prefix="aab_check_")
os.environ.setdefault("DATA_DIR", TMP)
os.environ.setdefault("DB_PATH", str(Path(TMP) / "check.db"))
os.environ.setdefault("DOWNLOAD_DIR", str(Path(TMP) / "downloads"))
os.environ.setdefault("FONT_DIR", str(Path(TMP) / "fonts"))

PASS, FAIL = [], []


def check(name: str, cond: bool, detail: str = "") -> None:
    (PASS if cond else FAIL).append(name)
    mark = "✅" if cond else "❌"
    print(f"{mark} {name}" + (f" — {detail}" if detail else ""))


class TagBalance(HTMLParser):
    VOID = {"br", "hr", "img", "input"}
    RICH = {"h1", "h2", "h3", "h4", "h5", "h6", "p", "table", "tr", "td", "th",
            "ul", "ol", "li", "details", "summary", "footer", "aside", "pre", "code",
            "blockquote", "b", "i", "u", "s", "a", "tg-math", "tg-math-block"}

    def __init__(self):
        super().__init__()
        self.stack = []
        self.errors = []

    def handle_starttag(self, tag, attrs):
        if tag not in self.VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in self.VOID:
            return
        if not self.stack or self.stack[-1] != tag:
            self.errors.append(f"unexpected </{tag}> (stack {self.stack[-3:]})")
            if tag in self.stack:
                while self.stack and self.stack.pop() != tag:
                    pass
        else:
            self.stack.pop()


def balanced(html: str) -> tuple[bool, str]:
    p = TagBalance()
    p.feed(html)
    if p.errors:
        return False, "; ".join(p.errors[:3])
    if p.stack:
        return False, f"unclosed: {p.stack}"
    return True, ""


async def main() -> int:
    encode_test = "--encode" in sys.argv
    poster_test = "--poster" in sys.argv

    print("== imports ==")
    try:
        import config
        from autoanime import db as db_module
        from autoanime.ui import cards, keys, send, templates
        from autoanime.services import (
            anilist, anime_search, channels as channel_service, downloader, encoder, jobs, manga,
            tracker, tube as tube_service, user_session,
        )
        from autoanime.handlers import callbacks, channels as channel_handlers, register, _command_map
        from autoanime.utils import fsub, ranges, retry
        from richgram import RICH_AVAILABLE
        from richgram.rich_ui import _has_rich_only_tags
        check("core imports", True)
        check("richgram rich support", bool(RICH_AVAILABLE))
        try:
            import yt_dlp
            check("yt-dlp import", bool(getattr(yt_dlp, "version", None)), yt_dlp.version.__version__)
        except Exception as exc:  # noqa: BLE001
            check("yt-dlp import", False, str(exc))
        import tube_sources
        check("tube_sources import", bool(tube_sources.TUBE_SOURCES), f"{len(tube_sources.TUBE_SOURCES)} sources")
    except Exception as exc:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        check("core imports", False, str(exc))
        return 1

    print("== database ==")
    try:
        await db_module.db.init()
        await db_module.db.add_user(1, "tester", "Tester")
        await db_module.db.set_setting("auto_upload", "1")
        await db_module.db.save_file("x:1:1", "1", -100, 5, "fileid", 123)
        rec = await db_module.db.get_file("x:1:1", "1")
        check("sqlite init + queries", rec is not None and rec["size"] == 123)
        await db_module.db.add_favorite(7, "hianime", "fav-chk", "Fav Check")
        favs = await db_module.db.list_favorites(7)
        await db_module.db.remove_favorite(7, "hianime", "fav-chk")
        check("sqlite favorites", bool(favs) and favs[0]["title"] == "Fav Check")
        await db_module.db.set_mapped_channel("Check Anime", -100777, title="Check Channel", username="checkch")
        mapped = await db_module.db.get_mapped_channel("Check Anime Extra")
        await db_module.db.remove_mapping(chat_id=-100777)
        check("sqlite mapped channels", mapped is not None and int(mapped["chat_id"]) == -100777
              and await db_module.db.get_mapped_channel("Check Anime") is None)
        cid_chk = -100778
        await db_module.db.add_fsub_channel(cid_chk, title="Check Fsub", mode="on")
        await db_module.db.add_fsub_request(cid_chk, 7)
        f_ch = await db_module.db.get_fsub_channel(cid_chk)
        req_ok = await db_module.db.has_fsub_request(cid_chk, 7)
        await db_module.db.remove_fsub_channel(cid_chk)
        check("sqlite fsub channels + requests", f_ch is not None and f_ch["mode"] == "on" and req_ok)
        await db_module.db.add_user_channel(7, -100779, title="Poster Check", username="pcheck")
        uc_ok = await db_module.db.get_user_channel(7, -100779) is not None
        await db_module.db.remove_user_channel(7, -100779)
        check("sqlite poster channels", uc_ok)
    except Exception as exc:  # noqa: BLE001
        check("sqlite init + queries", False, str(exc))

    print("== UI cards / templates ==")
    try:
        htmls = {
            "home": cards.home_card("Auto Anime Bot", "Tester", {"users": 1, "anime_sources": 10, "manga_sources": 70}),
            "help": cards.help_card([("start", "Home"), ("anime", "Search")]),
            "search": cards.search_header("naruto", 12, 10),
            "series": cards.series_header("Naruto", "Hianime", 220, {"score": 80, "year": 2002, "genres": ["Action"], "synopsis": "A ninja story."}),
            "quality": cards.quality_header("Naruto", "1"),
            "progress": cards.progress_card(title="Naruto", episode="1", stage="Encoding 720p", percent=42, rows=[("A", "B")]),
            "done": cards.done_card(title="Naruto", season="1", episode="1", files=[{"label": "720p", "ok": True, "size": 10**8}], synopsis="Ninja."),
            "sources": cards.sources_card(2, ["Hianime"], ["comick", "asuras"]),
            "settings": cards.settings_card("Title", [("a", "b")]),
            "stats": cards.stats_card([("Users", "1")]),
            "schedule": cards.schedule_card("Today", [("10:00", "Show", "1")]),
            "tracker": cards.tracker_card([{"title": "Show"}], False),
            "fsub": cards.fsub_card("https://t.me/x"),
            "banned": cards.banned_card(),
            "poster": cards.poster_card("Naruto", "Style 1", "AniList poster", 1),
            "manga_search": cards.manga_search_header("solo", 4),
            "manga_chapters": cards.manga_chapters_header("Solo", "Asura", 10),
            "tube_search": cards.tube_search_header("sakura", 8),
            "tube_header": cards.tube_header("Sakura", "HentaiOcean", "m3u8"),
            "tube_quality": cards.tube_quality_header("Sakura", "HentaiOcean"),
            "favorites": cards.favorites_card([{"title": "Show", "provider": "hianime"}]),
            "fsub_admin": cards.fsub_admin_card([{"chat_id": -1, "title": "Ch", "mode": "on"}], [("Active", "1")]),
            "user_channels": cards.user_channels_card([{"chat_id": -1, "title": "Ch"}], "Brand"),
            "mapped": cards.mapped_card([{"anime_key": "solo", "chat_id": -1, "title": "Ch", "username": "u"}]),
            "range_prompt": cards.range_prompt_card("Show", 12, max_count=100),
            "brand": cards.brand_card("Brand"),
            "channel_pick": cards.channel_pick_card([{"chat_id": -1, "title": "Ch"}], True),
            "fsub_multi": cards.fsub_card([("One", "https://t.me/one"), ("Two", "https://t.me/two")]),
        }
        bad = []
        for name, h in htmls.items():
            ok, err = balanced(h)
            if not ok:
                bad.append(f"{name}: {err}")
        check("cards render + balanced HTML", not bad, "; ".join(bad))
        rich = sum(1 for h in htmls.values() if _has_rich_only_tags(h))
        check("cards use rich blocks", rich >= 10, f"{rich}/{len(htmls)} rich")

        cap_v = templates.episode_caption(title="Solo Leveling", season=1, episode=12, quality="1080p",
                                          audio="Japanese", size="1.2 GB", synopsis="Sung Jinwoo levels up.",
                                          genres=["Action"], score=86, year=2024)
        cap_c = templates.episode_caption(title="Solo Leveling", season=1, episode=12, quality="1080p",
                                          synopsis="Sung Jinwoo levels up.", style="classic")
        ok_v, err_v = balanced(cap_v)
        ok_c, err_c = balanced(cap_c)
        check("episode caption (variant)", ok_v and "Season" in cap_v and "HDRip" not in cap_v and len(cap_v) <= 1024, err_v)
        check("episode caption (classic)", ok_c and "➥ Season: <code>1</code>" in cap_c and len(cap_c) <= 1024, err_c)
        long_cap = templates.episode_caption(title="X" * 80, season=1, episode=1, quality="4K", synopsis="word " * 400)
        ok_l, err_l = balanced(long_cap)
        check("caption stays <=1024 + valid", len(long_cap) <= 1024 and ok_l, err_l)

        k = templates.quality_picker_buttons("abcd1234", 0, "1")
        kb_ = templates.episode_list_buttons("abcd1234", 0, [{"number": str(i), "url": "u"} for i in range(1, 26)], 2)
        sb = templates.search_result_buttons("abcd1234", [{"title": "Naruto"}], 1)
        eb = templates.episode_card_buttons("naruto:1:1", [0, 1, 2, 3, 4], "https://t.me/x", "https://t.me/y")
        trb = templates.tube_result_buttons("abcd1234", [{"title": "Sakura", "source_name": "HentaiOcean"}], 1)
        tqb = templates.tube_quality_buttons("abcd1234", 0)
        too_long = []
        for markup in (k, kb_, sb, eb, trb, tqb):
            for row in markup.inline_keyboard:
                for b in row:
                    cd = getattr(b, "callback_data", None)
                    if cd is not None and len(str(cd).encode()) > 64:
                        too_long.append(str(cd))
        check("inline keyboards + callback data <= 64 bytes", not too_long, ", ".join(too_long[:3]))
        check("quality buttons = 5 + all + nav", len(k.inline_keyboard) == 5, f"{len(k.inline_keyboard)} rows")
        check("tube quality buttons = 5 + all + nav", len(tqb.inline_keyboard) == 5, f"{len(tqb.inline_keyboard)} rows")
        check("small caps helper", keys.sc("Download Now") == "ᴅᴏᴡɴʟᴏᴀᴅ ɴᴏᴡ")
        # pass 4: ±100 pagination, ranges, favorites, auto button style
        big_a = templates.search_result_buttons("abcd1234", [{"title": f"T{i}"} for i in range(250)], 15)
        big_t = templates.tube_result_buttons("abcd1234", [{"title": f"T{i}", "source_name": "S"} for i in range(250)], 15)
        big_e = templates.episode_list_buttons("abcd1234", 0, [{"number": str(i), "url": "u"} for i in range(1, 251)], 15, fav=False)
        jump_ok = all("⏪ -100" in [b.text for row in mk.inline_keyboard for b in row]
                      and "+100 ⏩" in [b.text for row in mk.inline_keyboard for b in row]
                      for mk in (big_a, big_t, big_e))
        check("pagination ±100 jumps (anime/manga-style/tube/episodes)", jump_ok)
        ep_labels = [b.text for row in big_e.inline_keyboard for b in row]
        check("episode list has range + favorites + jumps",
              "🔢 Range" in ep_labels and "🤍 Add fav" in ep_labels and "⏪ -100" in ep_labels)
        rq = templates.range_quality_buttons("abcd1234", 0, "1", "100", [0, 2])
        rq_datas = [b.callback_data for row in rq.inline_keyboard for b in row if b.callback_data]
        check("range quality picker", any(d.startswith("arq:") for d in rq_datas)
              and any(d.startswith("arr:") for d in rq_datas)
              and all(len(d.encode()) <= 64 for d in rq_datas))
        check("button auto style", keys.auto_style("Cancel") == keys.DANGER
              and keys.auto_style("📥 Download") == keys.SUCCESS
              and keys.auto_style("Info") == keys.PRIMARY)
    except Exception as exc:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        check("UI cards / templates", False, str(exc))

    print("== sources ==")
    try:
        anime_sources = anime_search.available_anime_sources()
        # pass 2: only health-checked providers are enabled (hianime/anikoto/animesalt)
        check("anime sources loaded", len(anime_sources) >= 3, str([s for s, _ in anime_sources]))
        from anime_sources.base import get_provider
        p = get_provider("hianime")
        check("anime provider instantiate", p.id == "hianime")
        for pid in ("anikoto", "animesalt"):
            check(f"anime provider instantiate ({pid})", get_provider(pid).id == pid)
    except Exception as exc:  # noqa: BLE001
        check("anime sources loaded", False, str(exc))
    try:
        from autoanime.services import manga as manga_service
        mangas = manga_service.list_manga_sources(include_adult=True)
        # pass 2: dead scrapers were removed; only live sources are registered
        check("manga scrapers loaded", len(mangas) >= 12, f"{len(mangas)} sources: {', '.join(m['id'] for m in mangas)}")
        for sid in ("manhuaplus", "mangadass", "hentaifox", "allporncomic"):
            sc = manga_service.get_scraper(sid)
            check(f"manga scraper instantiate ({sid})", sc is not None)
        sc = manga_service.get_scraper("manhuaplus")
        # compat layer import
        import sources.compat as compat  # noqa: F401
        check("manga compat layer", True)
    except Exception as exc:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        check("manga scrapers loaded", False, str(exc))

    print("== tube sources ==")
    try:
        tube_svc = tube_service
        tube_rows = tube_svc.list_tube_sources()
        # pass 3: only tube sites that resolved + downloaded are registered
        check("tube sources loaded", len(tube_rows) >= 10, f"{len(tube_rows)}: {', '.join(r['id'] for r in tube_rows)}")
        for row in tube_rows:
            src = tube_svc.get_tube_source(row["id"])
            ok_src = callable(src.search) and callable(src.resolve) and src.matches(src.base_url)
            if not ok_src:
                check(f"tube source instantiate ({row['id']})", False)
                break
        else:
            check("every tube source instantiate", True)
        # offline parser check: HentaiCity HLS pick
        from tube_sources.sites import HentaiCityTube, _ocean_parse
        hc = HentaiCityTube().parse_stream(
            '<video><source src="https://hls.hentaicity.com/_hls/flv/1/x/master.m3u8?t=1"></video>',
            "https://www.hentaicity.com/video/x.html")
        check("tube site parser (HentaiCity HLS)", hc.ext == "m3u8" and "master.m3u8" in hc.stream_url)
        oj = _ocean_parse(
            '<script> var jsondata = {"info":[{"videoname":"X"}],"mirrors":[{"mirrorurl":'
            '"https:\\/\\/w2.hentaiocean.com\\/play?vid=X.mp4"}]} </script>',
            "https://hentaiocean.com/embed/x", "hentaiocean")
        check("tube site parser (HentaiOcean mirrors)", bool(oj and "w2.hentaiocean.com/download/X.mp4" in oj.stream_url))
        from autoanime.services import tube as tube_mod
        opts = tube_mod._ydl_options(Path(TMP), {"Referer": "https://x/"}, lambda d: None)
        check("yt-dlp options built", opts["outtmpl"].endswith("source.%(ext)s") and opts["noplaylist"])
        check("generic yt-dlp fallback available", callable(tube_mod.resolve_generic) and callable(tube_sources.resolve_tube))
        check("job manager has tube acquire", callable(getattr(jobs.JobManager, "_acquire_tube", None)))
    except Exception as exc:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        check("tube sources loaded", False, str(exc))

    print("== pass 5 engines + sources ==")
    try:
        from autoanime.services import engines as _eng
        _eng.reset_stats()
        check("engine layer imports", set(_eng.ENGINE_NAMES) == {"ytdlp", "aria2_rpc", "aria2_cli", "curl_cffi", "http", "ffmpeg_hls", "you_get", "wget2", "axel", "nm3u8dlre"})
        avail = _eng.availability()
        check("engine availability map", set(avail) == set(_eng.ENGINE_NAMES) and avail["http"][0] and avail["ytdlp"][0],
              ", ".join(f"{k}={'ok' if v[0] else 'off'}" for k, v in avail.items()))
        check("engine order: HLS -> ffmpeg first", _eng.order_for("https://x/master.m3u8")[0] == "ffmpeg_hls")
        check("engine order: direct -> aria2 first", _eng.order_for("https://x/ep.mp4")[:2] == ["aria2_rpc", "aria2_cli"])
        check("engine order: page -> ytdlp first", _eng.order_for("https://x/watch/1", kind="tube_page")[0] == "ytdlp")
        check("engine order: sample skips aria2", "aria2_cli" not in _eng.order_for("https://x/ep.mp4", max_bytes=100))
        _eng.record("http", True)
        _eng.record("ytdlp", False, "probe")
        st = _eng.stats()
        check("engine stats win/fail counters", st["engines"]["http"]["success"] == 1 and st["engines"]["ytdlp"]["failure"] == 1
              and st["last_win"] == "http")
        _eng.reset_stats()
        html = cards.engines_card(_eng.stats(), avail, "Order: automatic")
        ok_html, err_html = balanced(html)
        check("engines card renders balanced", "Download engines" in html and "ffmpeg_hls" in html and ok_html, err_html)
        from autoanime.services.anime_search import ANIME_SOURCES as _AN
        check("pass 5 revived anime sources registered", "aniwave" in _AN and "gogo" not in _AN and "aniworld" not in _AN, ", ".join(_AN))
        check("pass 5 revived manga sources registered",
              {"flamecomics", "vortexscans", "zazamanga", "manhwabuddy", "arenascan", "lagoonscans"} <= {m["id"] for m in mangas})
        check("manga catalog count >= 45", len(mangas) >= 45, f"{len(mangas)} sources")
        notice = Path(__file__).resolve().parents[1] / "LICENSES" / "NOTICE"
        readme = (Path(__file__).resolve().parents[1] / "README.md").read_text()
        check("LICENSES/NOTICE merged + linked once from README",
              notice.exists() and notice.stat().st_size > 60000 and readme.count("[LICENSES/NOTICE](LICENSES/NOTICE)") == 1
              and not (Path(__file__).resolve().parents[1] / "LICENSES" / "AniwatchTvdl-LICENSE.txt").exists())
    except Exception as exc:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        check("pass 5 engines", False, str(exc))

    print("== pass 4 features ==")
    try:
        pos, err = ranges.parse_range("1-12", 24)
        check("range parser 1-12", pos == list(range(1, 13)) and err is None)
        check("range parser all / 5-", ranges.parse_range("all", 4)[0] == [1, 2, 3, 4]
              and ranges.parse_range("5-", 8)[0] == [5, 6, 7, 8])
        bad_pos, bad_err = ranges.parse_range("all", 250, max_count=100)
        check("range parser limit", bad_pos == [] and "100" in (bad_err or ""))
        check("channel ref parser", channel_service.parse_channel_ref("@name") == "name"
              and channel_service.parse_channel_ref("https://t.me/name") == "name"
              and channel_service.parse_channel_ref("-1001234567890") == -1001234567890
              and channel_service.parse_channel_ref("two words") is None)
        rows, errs = channel_service.parse_post_buttons("Watch - https://a.com | Join - t.me/x")
        check("post button parser", not errs and rows == [[("Watch", "https://a.com"), ("Join", "https://t.me/x")]])
        check("post button parser rejects junk", bool(channel_service.parse_post_buttons("nonsense")[1]))

        from autoanime.testing import MockClient, MockUserSession
        mock = MockClient(username="mock_bot")
        mock.add_channel(-100701, "Self Fsub", username="selffsub")
        mock.add_channel(-100702, "Self Fsub 2", username="selffsub2")
        await db_module.db.add_fsub_channel(-100701, title="Self Fsub", username="selffsub", mode="off")
        await db_module.db.add_fsub_channel(-100702, title="Self Fsub 2", username="selffsub2", mode="on")
        sub_ok = not await fsub.is_subscribed(mock, 5001)
        mock.add_member(-100701, 5001, "member")
        request_mode_ok = not await fsub.is_subscribed(mock, 5001)
        await db_module.db.add_fsub_request(-100702, 5001)
        request_mode_ok = request_mode_ok and await fsub.is_subscribed(mock, 5001)
        links = await fsub.links()
        await db_module.db.remove_fsub_channel(-100701)
        await db_module.db.remove_fsub_channel(-100702)
        check("force-sub multi-channel check", sub_ok and request_mode_ok, f"links={len(links)}")

        config.SESSION = ""
        user_session.reset_client()
        raised = ""
        try:
            await user_session.get_client()
        except user_session.UserSessionError as exc:
            raised = str(exc)
        check("user session missing -> clear message", "SESSION" in raised, raised[:60])

        config.SESSION = "selfcheck-fake"
        config.API_ID = 1
        config.API_HASH = "selfcheck"
        fake = MockUserSession(first_channel_id=-100703)
        user_session.set_client(fake)
        try:
            info = await user_session.ensure_anime_channel(mock, "Selfcheck Session Anime")
            mapped = await db_module.db.get_mapped_channel("Selfcheck Session Anime")
            up = await user_session.upload_as_user(-100703, "/tmp/selfcheck.mp4", "cap")
            check("user session fake: channel + promote + upload",
                  info["chat_id"] == -100703 and mapped is not None and fake.promoted and up.id > 0)
            await db_module.db.remove_mapping(anime_key="selfcheck session anime")
        finally:
            user_session.reset_client()
            config.SESSION = ""
            config.API_ID = 0
            config.API_HASH = ""

        async def flaky():
            flaky.n += 1
            if flaky.n < 2:
                raise RuntimeError("first try fails")
            return "ok"
        flaky.n = 0
        check("retry helper", await retry.async_retry(flaky, attempts=2, delay=0) == "ok" and flaky.n == 2)
    except Exception as exc:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        check("pass 4 features", False, str(exc))

    print("== encoder ==")
    try:
        profs = encoder.active_qualities()
        check("5 quality profiles", len(profs) == 5 and [p.key for p in profs] == ["480p", "720p", "1080p", "1080p HEVC", "4K"],
              ", ".join(p.key for p in profs))
        import shutil
        ff = shutil.which(config.FFMPEG)
        check("ffmpeg available", bool(ff), ff or "not found")
        ffp = shutil.which(config.FFPROBE)
        check("ffprobe available", bool(ffp), ffp or "not found")
        cmds = [encoder.build_ffmpeg_cmd("in.mkv", f"out.{p.ext}", p) for p in profs]
        check("ffmpeg commands built", all("libx" in " ".join(c) for c in cmds) and "libx265" in " ".join(cmds[3]))
        if encode_test and ff:
            src = Path(TMP) / "test_src.mkv"
            r = subprocess.run(
                [ff, "-y", "-hide_banner", "-loglevel", "error",
                 "-f", "lavfi", "-i", "testsrc=size=640x360:rate=24:duration=2",
                 "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
                 "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-shortest", str(src)],
                capture_output=True, text=True, timeout=120,
            )
            if r.returncode != 0:
                r = subprocess.run(
                    [ff, "-y", "-hide_banner", "-loglevel", "error",
                     "-f", "lavfi", "-i", "testsrc=size=640x360:rate=24:duration=2",
                     "-c:v", "libx264", "-preset", "ultrafast", str(src)],
                    capture_output=True, text=True, timeout=120,
                )
            check("test source video made", src.exists() and r.returncode == 0, r.stderr[-120:] if r.returncode else str(src))
            if src.exists():
                ok_all, details = True, []
                for p in profs:
                    out = Path(TMP) / f"out_{p.key.replace(' ', '_')}.{p.ext}"
                    res = encoder.encode_video(src, out, p, title="Test")
                    ok_all = ok_all and bool(res.get("ok"))
                    details.append(f"{p.key}: {'ok ' + str(round(res.get('size', 0) / 1024)) + 'KB' if res.get('ok') else res.get('error')}")
                check("real encode: all 5 qualities", ok_all, " | ".join(details))
                thumb = encoder.make_thumbnail(Path(TMP) / "out_720p.mp4", Path(TMP) / "thumb.jpg",
                                               title="Test Anime", season=1, episode=2, quality="720p")
                check("thumbnail generated", bool(thumb and Path(thumb).exists() and Path(thumb).stat().st_size > 5000), str(thumb))
                info = encoder.probe_media(Path(TMP) / "out_1080p.mp4") if (Path(TMP) / "out_1080p.mp4").exists() else {}
                check("probe encoded output", bool(info.get("height")), str(info))
    except Exception as exc:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        check("encoder", False, str(exc))

    print("== handlers ==")
    try:
        cmds = _command_map()
        check("command table", len(cmds) >= 40, f"{len(cmds)} commands")
        check("tube command registered", "tube" in cmds)
        need = ["setmap", "maplist", "unmap", "makechannel", "favorites", "fsub", "fsubadd",
                "fsubdel", "fsubapprove", "addchnl", "mychnls", "removechnl", "brand", "cancel", "engines"]
        missing_cmds = [c for c in need if c not in cmds]
        check("pass 4 commands registered", not missing_cmds, ", ".join(missing_cmds) or "all present")
        check("force-sub handler + poster channel router", callable(channel_handlers.fsub_callback)
              and callable(channel_handlers.cb_post) and callable(channel_handlers.on_join_request))
        from autoanime.services.jobs import Job as _Job
        tj = _Job(kind="tube", user_id=1, chat_id=1, title="X", episode="1", url="https://hentaiocean.com/watch/x")
        check("tube job dataclass", tj.kind == "tube" and tj.id and len(tj.id) == 8)
        from autoanime.services.jobs import Job, _drain_dl, _drain_enc
        j = Job(kind="episode", user_id=1, chat_id=1, title="X", episode="1")
        check("job dataclass", j.id and len(j.id) == 8)
        import queue as _q
        st = {}
        q = _q.Queue()
        q.put({"percent": "62%", "speed": "1.2MB/s", "status": "dl"})
        q.put({"finished": True, "filename": "/tmp/a.mp4"})
        _drain_dl(q, st)
        check("progress queue parsing", st.get("percent") == 100.0 and st.get("file") == "/tmp/a.mp4")
    except Exception as exc:  # noqa: BLE001
        check("handlers", False, str(exc))

    if poster_test:
        print("== poster (live) ==")
        try:
            import dataset
            missing = await asyncio.to_thread(dataset.ensure_fonts)
            check("poster fonts downloaded", not missing, ", ".join(missing or [])[:160] or "ok")
            anime = await dataset.load_anime(config.SAMPLE_ANIME_ID)
            check("AniList load", anime is not None and bool(anime.title), getattr(anime, "title", ""))
            ok_count = 0
            for sid in dataset.POSTERS:
                try:
                    r = await dataset.make_poster(sid, anime, {**dataset.default_options(sid), "chname": config.BRAND_NAME})
                    ok_count += bool(r.jpg and len(r.jpg) > 5000)
                    (Path(TMP) / f"poster_{sid}.jpg").write_bytes(r.jpg)
                except Exception as exc:  # noqa: BLE001
                    print(f"   poster {sid} failed: {exc}")
            check("14 poster styles render", ok_count == len(dataset.POSTERS), f"{ok_count}/{len(dataset.POSTERS)}")
        except Exception as exc:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            check("poster live", False, str(exc))

    print("=" * 52)
    print(f"passed: {len(PASS)}   failed: {len(FAIL)}")
    if FAIL:
        for f in FAIL:
            print("  ❌", f)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
