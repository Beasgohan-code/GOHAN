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
        from autoanime.services import anilist, anime_search, downloader, encoder, jobs, manga, tracker, tube as tube_service
        from autoanime.handlers import callbacks, register, _command_map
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
        check("command table", len(cmds) >= 25, f"{len(cmds)} commands")
        check("tube command registered", "tube" in cmds)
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
