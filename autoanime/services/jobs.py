"""Job pipeline: download → encode 5 qualities → thumbnail → upload → publish.

One JobManager consumes a queue with WORKERS concurrent workers.
"""

from __future__ import annotations

import asyncio
import logging
import queue
import re
import secrets
import shutil
from dataclasses import dataclass, field
from pathlib import Path

import config
from autoanime import db as db_module
from autoanime.services import anilist, manga as manga_service
from autoanime.services.downloader import copy_stored_file, file_id_of, upload_media
from autoanime.services.encoder import (
    active_qualities, encode_video, get_profile, make_thumbnail,
    probe_media, quality_index,
)
from autoanime.ui.cards import done_card, progress_card
from autoanime.ui.keys import btn, kb, DANGER, PRIMARY, SUCCESS
from autoanime.ui.send import LivePanel, send_card
from autoanime.ui.templates import (
    DIVIDER, episode_caption, episode_card_buttons, make_ep_key,
)
from autoanime.utils.formatting import (
    escape, human_size, human_time, progress_bar, sanitize_filename, truncate,
)

log = logging.getLogger("autoanime.jobs")
db = db_module.db

VIDEO_EXTS = (".mkv", ".mp4", ".m4v", ".ts", ".webm", ".avi")


@dataclass
class Job:
    kind: str                      # episode | torrent | manga | tube
    user_id: int
    chat_id: int
    title: str = ""
    season: str = "1"
    episode: str = "1"
    url: str = ""
    source: str = ""               # anime provider id / manga source id / "rss"
    qualities: list[str] = field(default_factory=list)
    synopsis: str = ""
    genres: list[str] = field(default_factory=list)
    score: float | int | None = None
    year: str | int | None = None
    audio: str = "Japanese"
    announce: bool = True
    extra: dict = field(default_factory=dict)
    id: str = field(default_factory=lambda: secrets.token_hex(4))


def _drain_dl(q: "queue.Queue", state: dict) -> None:
    while True:
        try:
            ev = q.get_nowait()
        except queue.Empty:
            return
        if not isinstance(ev, dict):
            continue
        if ev.get("percent"):
            m = re.search(r"([\d.]+)", str(ev["percent"]))
            if m:
                try:
                    state["percent"] = float(m.group(1))
                except ValueError:
                    pass
        if ev.get("speed"):
            state["speed"] = str(ev["speed"])
        if ev.get("status"):
            state["status"] = str(ev["status"])
        if ev.get("finished") and ev.get("filename"):
            state["file"] = ev["filename"]
            state["percent"] = 100.0
        if ev.get("error"):
            state["error"] = str(ev["error"])


def _drain_enc(q: "queue.Queue", state: dict) -> None:
    while True:
        try:
            ev = q.get_nowait()
        except queue.Empty:
            return
        if ev.get("percent") is not None:
            state["percent"] = float(ev["percent"])
        if ev.get("speed"):
            state["speed"] = str(ev["speed"])


def _find_video(workdir: Path) -> str | None:
    files = [p for p in workdir.rglob("*") if p.is_file() and p.suffix.lower() in VIDEO_EXTS]
    if not files:
        return None
    files.sort(key=lambda p: p.stat().st_size, reverse=True)
    return str(files[0])


class JobManager:
    def __init__(self):
        self.queue: asyncio.Queue = asyncio.Queue()
        self.workers: list[asyncio.Task] = []
        self.client = None
        self.active: dict[str, Job] = {}
        self.stats = {"done": 0, "failed": 0, "queued": 0}
        self._started = False

    def attach(self, client) -> None:
        self.client = client

    def start(self, workers: int | None = None) -> None:
        if self._started:
            return
        self._started = True
        for _ in range(max(1, workers or config.MAX_CONCURRENT_JOBS)):
            self.workers.append(asyncio.create_task(self._worker()))
        log.info("job workers started: %d", len(self.workers))

    async def stop(self) -> None:
        for w in self.workers:
            w.cancel()
        self.workers.clear()
        self._started = False

    async def enqueue(self, job: Job) -> str:
        job.qualities = job.qualities or [p.key for p in active_qualities()]
        self.stats["queued"] += 1
        await self.queue.put(job)
        log.info("queued %s job %s: %s E%s", job.kind, job.id, job.title, job.episode)
        return job.id

    def queue_size(self) -> int:
        return self.queue.qsize() + len(self.active)

    async def _worker(self) -> None:
        while True:
            job = await self.queue.get()
            self.active[job.id] = job
            try:
                if job.kind == "manga":
                    await self._run_manga(job)
                else:
                    await self._run_episode(job)
                self.stats["done"] += 1
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                self.stats["failed"] += 1
                log.exception("job %s failed: %s", job.id, exc)
                await self._fail(job, str(exc) or type(exc).__name__)
            finally:
                self.active.pop(job.id, None)
                self.queue.task_done()

    async def _fail(self, job: Job, error: str) -> None:
        text = (
            f"<h3>❌ Job failed</h3><p><b>{escape(job.title)}</b> — Episode {escape(job.episode)}</p>"
            f"<blockquote>{escape(error[:400])}</blockquote>"
        )
        if self.client:
            await send_card(self.client, job.chat_id, text,
                            kb([btn("🏠 Home", "home", style=PRIMARY)]))
            if config.LOG_CHANNEL and config.LOG_CHANNEL != job.chat_id:
                await send_card(self.client, config.LOG_CHANNEL,
                                f"<b>❌ Failed</b> — {escape(job.title)} E{escape(job.episode)}: <code>{escape(error[:300])}</code>")

    async def _delayed_delete(self, chat_id: int, message_id: int, secs: int) -> None:
        await asyncio.sleep(secs)
        try:
            await self.client.delete_messages(chat_id, message_id)
        except Exception:
            pass

    # ------------------------------------------------------------------ render
    @staticmethod
    def _progress_html(job: Job, stage: str, percent: float, rows: list[tuple[str, str]],
                       note: str | None = None) -> str:
        base_rows = [
            ("🎬 Title", escape(job.title)),
            ("🎞️ Episode", f"S{escape(job.season)} • E{escape(job.episode)}"),
        ]
        return progress_card(
            title=job.title, episode=job.episode, stage=stage,
            percent=max(0.0, min(100.0, percent)),
            rows=base_rows + rows, extra_note=note,
        )

    # --------------------------------------------------------------- acquire
    async def _acquire_stream(self, job: Job, workdir: Path, panel: LivePanel) -> tuple[str, dict]:
        from anime_sources import download_provider_episode

        dl_q: "queue.Queue" = queue.Queue()
        state = {"percent": 0.0, "status": "Starting download…", "speed": "", "file": None, "error": None}
        loop = asyncio.get_running_loop()

        def worker():
            try:
                ok = download_provider_episode(
                    job.url, workdir, dl_q, quality="auto",
                    name_override=job.title, season_override=job.season,
                    ep_num_override=job.episode, title_fallback=job.title,
                    ep_num_fallback=job.episode,
                )
                return {"ok": bool(ok)}
            except Exception as exc:  # noqa: BLE001
                return {"ok": False, "error": str(exc)}

        future = loop.run_in_executor(None, worker)
        while not future.done():
            _drain_dl(dl_q, state)
            html = self._progress_html(
                job, state["status"], state["percent"],
                [("📥 Download", f"{progress_bar(state['percent'])} {state['percent']:.0f}%"),
                 ("⚡ Speed", state["speed"] or "—")],
            )
            await panel.update(html)
            await asyncio.sleep(0.6)
        _drain_dl(dl_q, state)
        res = await future
        if not res.get("ok"):
            raise RuntimeError(state.get("error") or res.get("error") or "Download failed on every source")
        path = state.get("file") if state.get("file") and Path(state["file"]).exists() else _find_video(workdir)
        if not path:
            raise RuntimeError("Download finished but no video file was found")
        return str(path), {"percent": 100.0}

    async def _acquire_tube(self, job: Job, workdir: Path, panel: LivePanel) -> str:
        """Tube path: resolve video page → yt-dlp download (site scraper or generic)."""
        from autoanime.services import tube as tube_service

        dl_q: "queue.Queue" = queue.Queue()
        state = {"percent": 0.0, "status": "Resolving tube stream…", "speed": "", "file": None, "error": None}
        loop = asyncio.get_running_loop()

        def worker():
            try:
                res = tube_service.download_tube(
                    job.url, workdir, dl_q, source_id=job.source or None,
                )
                if res.get("ok"):
                    return res
                return {"ok": False, "error": res.get("error") or "yt-dlp download failed"}
            except Exception as exc:  # noqa: BLE001
                return {"ok": False, "error": str(exc)}

        future = loop.run_in_executor(None, worker)
        while not future.done():
            _drain_dl(dl_q, state)
            html = self._progress_html(
                job, state["status"], state["percent"],
                [("📥 yt-dlp", f"{progress_bar(state['percent'])} {state['percent']:.0f}%"),
                 ("⚡ Speed", state["speed"] or "—"),
                 ("🌐 Tube", tube_service.source_name(job.source) if job.source else "generic yt-dlp")],
            )
            await panel.update(html)
            await asyncio.sleep(0.6)
        _drain_dl(dl_q, state)
        res = await future
        if not res.get("ok"):
            raise RuntimeError(state.get("error") or res.get("error") or "yt-dlp download failed")
        path = res.get("file") or state.get("file") or _find_video(workdir)
        if not path or not Path(path).exists():
            path = _find_video(workdir)
        if not path:
            raise RuntimeError("yt-dlp finished but no video file was found")
        return str(path)

    async def _acquire_torrent(self, job: Job, workdir: Path, panel: LivePanel) -> str:
        state = {"percent": 0.0, "status": "Starting torrent…", "speed": "", "file": None, "error": None}
        dl_q: "queue.Queue" = queue.Queue()
        loop = asyncio.get_running_loop()
        future = loop.run_in_executor(None, self._torrent_worker, job.url, workdir, dl_q)
        while not future.done():
            _drain_dl(dl_q, state)
            await panel.update(self._progress_html(
                job, state["status"], state["percent"],
                [("🧲 Torrent", f"{progress_bar(state['percent'])} {state['percent']:.0f}%"),
                 ("⚡ Speed", state["speed"] or "—")],
            ))
            await asyncio.sleep(0.8)
        _drain_dl(dl_q, state)
        res = await future
        if not res.get("ok"):
            raise RuntimeError(res.get("error") or state.get("error") or "Torrent download failed")
        path = _find_video(workdir)
        if not path:
            raise RuntimeError("Torrent finished but no video file was found")
        return path

    @staticmethod
    def _torrent_worker(magnet: str, workdir: Path, q: "queue.Queue") -> dict:
        import shutil as _sh
        import subprocess as _sp
        aria2 = _sh.which(config.ARIA2C) or config.ARIA2C
        if not _sh.which(config.ARIA2C):
            return {"ok": False, "error": "aria2c is not installed (apt install aria2) — torrent downloads need it"}
        cmd = [
            aria2, f"--dir={workdir}", "--seed-time=0", "--bt-stop-timeout=180",
            "--summary-interval=2", "--console-log-level=notice",
            "--follow-torrent=mem", "--file-allocation=none",
            "--max-connection-per-server=16", "--split=16",
            magnet if (magnet.startswith("magnet:") or magnet.startswith("http")) else str(magnet),
        ]
        q.put({"status": "Downloading torrent…"})
        try:
            proc = _sp.Popen(cmd, stdout=_sp.PIPE, stderr=_sp.STDOUT, text=True, errors="ignore")
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": str(exc)}
        tail = []
        for line in proc.stdout or []:
            line = line.strip()
            if not line:
                continue
            tail.append(line)
            if len(tail) > 10:
                tail.pop(0)
            m = re.search(r"\((\d+)%\)", line)
            if m:
                q.put({"percent": float(m.group(1))})
                ms = re.search(r"DL:([\d.]+[KMG]?i?B)", line)
                if ms:
                    q.put({"speed": ms.group(1) + "/s"})
            elif "SIZE/TOTAL" in line or "Download complete" in line or "download completed" in line.lower():
                q.put({"status": line[:90]})
        proc.wait()
        if proc.returncode != 0:
            return {"ok": False, "error": "aria2c failed: " + " | ".join(tail[-3:])[:300]}
        q.put({"percent": 100.0})
        return {"ok": True}

    # ------------------------------------------------------------- publish
    async def _encode_and_publish(self, job: Job, source_file: str, workdir: Path,
                                  panel: LivePanel) -> None:
        client = self.client
        requested = job.qualities or [p.key for p in active_qualities()]
        order = {p.key: i for i, p in enumerate(active_qualities())}
        seen = set()
        profiles = []
        for k in sorted(requested, key=lambda x: order.get(get_profile(x).key, 99)):
            prof = get_profile(k)
            if prof.key not in seen:
                seen.add(prof.key)
                profiles.append(prof)

        meta = probe_media(source_file)
        duration = meta.get("duration") or 0.0
        loop = asyncio.get_running_loop()

        # ---- 1. encode every requested quality -----------------------------
        encoded: list[dict] = []
        if not config.ENCODE_ENABLED:
            # ENCODE=False (AutoAnimeBot): upload the source file as-is
            prof0 = get_profile(config.DEFAULT_QUALITY)
            encoded.append({"profile": prof0, "path": source_file,
                            "size": Path(source_file).stat().st_size, "ok": True})
            profiles = [prof0]
        for i, prof in enumerate(profiles if config.ENCODE_ENABLED else [], 1):
            out = workdir / f"{sanitize_filename(f'{job.title} S{job.season}E{job.episode} {prof.label}')}.{prof.ext}"
            enc_q: "queue.Queue" = queue.Queue()
            enc_state = {"percent": 0.0, "speed": "—"}

            def enc_cb(pct, speed, _q=enc_q):
                _q.put({"percent": pct, "speed": speed})

            enc_future = loop.run_in_executor(
                None,
                lambda: encode_video(
                    source_file, out, prof, title=f"{job.title} - Episode {job.episode}",
                    duration=duration, progress_cb=enc_cb,
                ),
            )
            base_pct = (i - 1) / len(profiles) * 100
            while not enc_future.done():
                _drain_enc(enc_q, enc_state)
                pct = base_pct + enc_state["percent"] / len(profiles)
                await panel.update(self._progress_html(
                    job, f"Encoding {prof.label} ({i}/{len(profiles)})", pct,
                    [("🎞️ Encode", f"{progress_bar(enc_state['percent'])} {enc_state['percent']:.0f}%"),
                     ("⚡ Speed", enc_state["speed"] or "—"),
                     ("🎚️ Done", f"{i - 1}/{len(profiles)} qualities")],
                ))
                await asyncio.sleep(0.6)
            _drain_enc(enc_q, enc_state)
            res = await enc_future
            if res.get("ok"):
                encoded.append({"profile": prof, "path": res["path"], "size": res["size"], "ok": True})
            else:
                encoded.append({"profile": prof, "ok": False, "error": res.get("error", "encode failed")})

        good = [e for e in encoded if e.get("ok")]
        if not good:
            errs = "; ".join(f"{e['profile'].label}: {e.get('error')}" for e in encoded)
            raise RuntimeError(f"All encodes failed — {errs[:300]}")

        # ---- 2. thumbnail ---------------------------------------------------
        thumb = await asyncio.to_thread(
            make_thumbnail, good[0]["path"], workdir / "thumb.jpg",
            title=job.title, season=job.season, episode=job.episode,
            quality=good[0]["profile"].label, duration=duration,
        )

        # ---- 3. upload files to the store channel ---------------------------
        store_chat = config.BACKUP_CHANNEL or config.MAIN_CHANNEL or job.chat_id
        ep_key = make_ep_key(job.title, job.season, job.episode)
        file_rows, available_indices = [], []
        uploaded_count = 0
        up_state = {"percent": 0.0}
        for e in encoded:
            prof = e["profile"]
            if not e.get("ok"):
                file_rows.append({"label": prof.label, "ok": False, "error": e.get("error", "failed")})
                continue
            up_state["percent"] = 0.0
            caption_short = (
                f"<b>{escape(job.title)}</b> — S{escape(job.season)} E{escape(job.episode)} "
                f"[{escape(prof.label)}]"
            )

            def up_cb(pct, _s=up_state):
                _s["percent"] = pct

            upload_coro = upload_media(
                client, store_chat, e["path"], caption_short,
                thumbnail=thumb, progress_cb=up_cb,
                disable_notification=(store_chat != job.chat_id),
            )
            task = asyncio.create_task(upload_coro)
            while not task.done():
                pct = 80 + up_state["percent"] / max(1, len(encoded)) * 0.15 + uploaded_count / max(1, len(encoded)) * 15
                await panel.update(self._progress_html(
                    job, f"Uploading {prof.label}", min(99.0, pct),
                    [("📤 Upload", f"{progress_bar(up_state['percent'])} {up_state['percent']:.0f}%"),
                     ("📦 Uploaded", f"{uploaded_count}/{len(good)} files"),
                     ("💾 Size", human_size(e["size"]))],
                ))
                await asyncio.sleep(1.5)
            try:
                msg = (await task)["messages"][-1]
            except Exception as exc:  # noqa: BLE001
                log.warning("upload failed for %s: %s", prof.key, exc)
                file_rows.append({"label": prof.label, "ok": False, "error": str(exc)[:80]})
                continue
            uploaded_count += 1
            idx = quality_index(prof.key)
            try:
                await db.save_file(ep_key, str(idx), store_chat, msg.id, file_id_of(msg), e["size"])
            except Exception as exc:  # noqa: BLE001
                log.warning("db.save_file failed: %s", exc)
            available_indices.append(idx)
            file_rows.append({"label": prof.label, "ok": True, "size": e["size"]})

        # ---- 3b. original (OG_UPLOAD, AutoAnimeBot) ----------------------------
        extra_buttons: list[tuple[str, str]] = []
        if config.OG_UPLOAD:
            try:
                og_path = Path(source_file)
                og_caption = (
                    f"<b>{escape(job.title)}</b> — S{escape(job.season)} E{escape(job.episode)} [Original]"
                )[:1024]
                og_res = await upload_media(
                    client, store_chat, og_path, og_caption, as_document=True,
                    disable_notification=(store_chat != job.chat_id),
                )
                og_msg = og_res["messages"][-1]
                og_size = og_path.stat().st_size
                await db.save_file(ep_key, "og", store_chat, og_msg.id, file_id_of(og_msg), og_size)
                file_rows.append({"label": "Original", "ok": True, "size": og_size})
                extra_buttons.append(("📁 Original", "og"))
            except Exception as exc:  # noqa: BLE001
                log.warning("OG upload failed: %s", exc)

        if not available_indices:
            raise RuntimeError("Files were encoded but every upload failed")

        # ---- 4. final cards ---------------------------------------------------
        channel_url = config.MAIN_CHANNEL_URL
        support_url = config.SUPPORT_URL
        sample_url = None
        if config.SS_UPLOAD and config.CLOUD_CHANNEL:
            try:
                from autoanime.services.extras import upload_sample_bundle
                bundle = await upload_sample_bundle(
                    client, config.CLOUD_CHANNEL, source_file, workdir, title=job.title,
                )
                sample_url = bundle.get("url")
            except Exception as exc:  # noqa: BLE001
                log.warning("sample bundle failed: %s", exc)
        buttons = episode_card_buttons(ep_key, available_indices, channel_url, support_url,
                                       extra=extra_buttons)
        channel_buttons = episode_card_buttons(
            ep_key, available_indices, channel_url, support_url,
            bot_username=config.BOT_USERNAME, for_channel=True,
            extra=extra_buttons, sample_url=sample_url,
        )
        total_size = sum(e.get("size", 0) for e in good) + sum(
            f.get("size", 0) for f in file_rows if f.get("label") == "Original"
        )

        pm_html = done_card(
            title=job.title, season=job.season, episode=job.episode,
            files=file_rows, synopsis=job.synopsis, ep_key=ep_key,
        )
        await panel.finish(pm_html, reply_markup=buttons)

        quality_line = " · ".join(get_profile(config.QUALITIES[i]).label for i in available_indices if i < len(config.QUALITIES))
        caption = episode_caption(
            title=job.title, season=job.season, episode=job.episode,
            quality=quality_line or "HD", audio=job.audio or "Japanese",
            size=human_size(total_size), synopsis=job.synopsis,
            genres=job.genres, score=job.score, year=job.year,
            style=config.EPISODE_CAPTION_STYLE,
        )
        if job.announce and config.MAIN_CHANNEL and int(config.MAIN_CHANNEL) != int(job.chat_id):
            try:
                if thumb and Path(thumb).exists():
                    await client.send_photo(config.MAIN_CHANNEL, thumb, caption=caption,
                                            reply_markup=channel_buttons)
                else:
                    await client.send_message(config.MAIN_CHANNEL, caption,
                                              reply_markup=channel_buttons)
            except Exception as exc:  # noqa: BLE001
                log.warning("main channel post failed: %s", exc)

        await db.mark_uploaded(ep_key, job.title, job.season, job.episode, ",".join(p.key for p in profiles))
        summary = " · ".join(
            f"{f['label']}: {human_size(f.get('size'))}" for f in file_rows if f.get("ok")
        )
        log_html = (
            f"<h3>✅ Uploaded</h3><p><b>{escape(job.title)}</b> — S{escape(job.season)} E{escape(job.episode)}</p>"
            f"<blockquote>{escape(summary)}</blockquote>"
        )
        log_targets = []
        if config.LOG_CHANNEL and int(config.LOG_CHANNEL) not in (int(job.chat_id), int(store_chat or 0)):
            log_targets.append(config.LOG_CHANNEL)
        if config.LOG_ON_MAIN and config.MAIN_CHANNEL and int(config.MAIN_CHANNEL) not in (
            int(job.chat_id), int(store_chat or 0), *[int(t) for t in log_targets]
        ):
            log_targets.append(config.MAIN_CHANNEL)
        for target in log_targets:
            await send_card(client, target, log_html)

        # ---- 5. auto delete in PM ---------------------------------------------
        try:
            delete_secs = int(await db.get_setting("auto_delete", str(config.AUTO_DELETE_SECS)) or 0)
        except (TypeError, ValueError):
            delete_secs = 0
        if delete_secs > 0 and job.chat_id == job.user_id and panel.message_id:
            asyncio.create_task(self._delayed_delete(job.chat_id, panel.message_id, delete_secs))

    async def _run_episode(self, job: Job) -> None:
        workdir = config.DOWNLOAD_DIR / f"job_{job.id}"
        workdir.mkdir(parents=True, exist_ok=True)
        try:
            # fill in synopsis / score from AniList if the caller did not
            if not job.synopsis and job.kind != "tube":
                try:
                    meta = await anilist.search_best_match(job.title)
                    if meta:
                        job.synopsis = job.synopsis or meta.get("synopsis", "")
                        job.genres = job.genres or meta.get("genres") or []
                        job.score = job.score or meta.get("score")
                        job.year = job.year or meta.get("year")
                except Exception:  # noqa: BLE001
                    pass

            panel = LivePanel(
                self.client, job.chat_id,
                self._progress_html(job, "Queued", 0.0, [("📥 Status", "Waiting for a worker…")]),
            )
            await panel.start()

            if job.kind == "torrent":
                source_file = await self._acquire_torrent(job, workdir, panel)
            elif job.kind == "tube":
                source_file = await self._acquire_tube(job, workdir, panel)
            else:
                source_file, _ = await self._acquire_stream(job, workdir, panel)

            await self._encode_and_publish(job, source_file, workdir, panel)
        finally:
            if not config.KEEP_SOURCE_AFTER_ENCODE:
                shutil.rmtree(workdir, ignore_errors=True)

    # --------------------------------------------------------------- manga job
    async def _run_manga(self, job: Job) -> None:
        client = self.client
        src_id = job.extra.get("source", "")
        chapter = job.extra.get("chapter") or {}
        series = job.extra.get("series") or {}
        fmt = (job.extra.get("fmt") or "pdf").lower()
        workdir = config.DOWNLOAD_DIR / f"manga_{job.id}"
        workdir.mkdir(parents=True, exist_ok=True)
        title = series.get("title") or job.title or "Manga"
        chapter_title = chapter.get("title") or "Chapter"
        state = {"pct": 0.0}
        panel = LivePanel(
            client, job.chat_id,
            progress_card(
                title=title, episode=chapter_title, stage="Downloading pages",
                percent=0.0, rows=[("📚 Source", manga_service.source_name(src_id))],
            ),
        )
        await panel.start()
        try:
            task = asyncio.create_task(manga_service.build_chapter(
                src_id, chapter, series, workdir, fmt=fmt,
                progress_cb=lambda p: state.__setitem__("pct", p),
            ))
            while not task.done():
                await panel.update(progress_card(
                    title=title, episode=chapter_title, stage="Downloading pages",
                    percent=state["pct"],
                    rows=[("📄 Pages", f"{progress_bar(state['pct'])} {state['pct']:.0f}%"),
                          ("📚 Source", manga_service.source_name(src_id))],
                ))
                await asyncio.sleep(1.2)
            res = await task
            if not res.get("ok"):
                raise RuntimeError(res.get("error") or "chapter build failed")

            synopsis = ""
            try:
                meta = await anilist.search_best_match(title)
                if meta and not meta.get("synopsis"):
                    synopsis = ""
            except Exception:  # noqa: BLE001
                pass

            caption = (
                f"<b>✦ {escape(title)} ✦</b>\n{DIVIDER}\n"
                f"➥ <b>Chapter</b> : <code>{escape(chapter_title)}</code>\n"
                f"➥ <b>Format</b>  : <code>{fmt.upper()}</code>\n"
                f"➥ <b>Pages</b>   : <code>{res.get('pages')}</code>\n"
                f"➥ <b>Size</b>    : <code>{escape(human_size(res.get('size')))}</code>\n"
                f"{DIVIDER}\n<blockquote>“{escape(truncate(synopsis, 360))}”</blockquote>\n"
                f"<b>✦ {escape(config.BRAND_NAME)} ✦</b>"
            )[:1024]
            buttons = kb(
                [btn("📢 Channel", url=config.MAIN_CHANNEL_URL, style=PRIMARY),
                 btn("📚 Search More", "hint:manga", style=SUCCESS)],
                [btn("🏠 Home", "home", style=DANGER)],
            )
            await upload_media(client, job.chat_id, res["path"], caption,
                               reply_markup=buttons, as_document=True)

            await panel.finish(
                f"<h3>✅ Chapter sent</h3><p><b>{escape(title)}</b> — {escape(chapter_title)}</p>"
                + f"<blockquote>{escape(fmt.upper())} • {res.get('pages')} pages • {human_size(res.get('size'))}</blockquote>",
                reply_markup=buttons,
            )
            if config.LOG_CHANNEL and int(config.LOG_CHANNEL) != int(job.chat_id):
                await send_card(client, config.LOG_CHANNEL,
                                f"<b>📚 Manhua</b> — {escape(title)} • {escape(chapter_title)} ({escape(fmt.upper())})")
        finally:
            shutil.rmtree(workdir, ignore_errors=True)


# ---------------------------------------------------------------------------
# file-store callback
# ---------------------------------------------------------------------------
async def send_stored_quality(client, callback, ep_key: str, qidx: int | str):
    """Copy a stored quality file to the user's private chat."""
    rec = await db.get_file(ep_key, str(qidx))
    if not rec:
        return False, "This quality is not available anymore."
    try:
        await copy_stored_file(client, callback.from_user.id, rec)
        return True, "Sent — check your private chat."
    except Exception as exc:  # noqa: BLE001
        log.warning("copy stored file failed: %s", exc)
        return False, "Could not send the file. Start the bot in private chat first."


manager = JobManager()
