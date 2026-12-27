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
from autoanime.services import anilist, manga as manga_service, user_session
from autoanime.services.channels import channel_link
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


def _engine_label(name: str | None) -> str:
    if not name:
        return "auto"
    from autoanime.services.engines import ENGINE_LABELS
    return ENGINE_LABELS.get(str(name), str(name))


def cards_simple_warning(detail: str) -> str:
    return (
        "<h3>⚠️ User session needed</h3>"
        f"<p>{detail}</p>"
        "<p>Falling back to the main channel for this job. "
        "Add <code>SESSION</code> to enable mapped/separate channel uploads.</p>"
    )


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
    cancelled: bool = False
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
        if ev.get("engine"):
            state["engine"] = str(ev["engine"])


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
        if self.workers:
            await asyncio.gather(*self.workers, return_exceptions=True)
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
                job.cancelled = True
                try:
                    from autoanime.services import engines as _engines
                    _engines.terminate_job(job.id)
                except Exception:  # noqa: BLE001
                    pass
                try:
                    from autoanime.services import encoder as _encoder
                    _encoder.terminate_job(job.id)
                except Exception:  # noqa: BLE001
                    pass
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

    async def _safe_cleanup(self, job: Job, workdir: Path) -> None:
        """Wait for background work to finish, then remove the work dir.

        The directory is never removed while a tracked worker is still
        running. A timeout or cancellation leaves it in place.
        """
        futures = list((job.extra or {}).get("futures", []))
        for fut in futures:
            if not getattr(fut, "done", lambda: True)():
                try:
                    await asyncio.wait_for(asyncio.shield(fut), timeout=10.0)
                except Exception:  # noqa: BLE001
                    pass
        if any(not getattr(fut, "done", lambda: True)() for fut in futures):
            log.warning("cleanup skipped for %s: a worker is still running", workdir)
            return
        if not config.KEEP_SOURCE_AFTER_ENCODE:
            shutil.rmtree(workdir, ignore_errors=True)

    # ------------------------------------------------------------------ render
    @staticmethod
    def _progress_html(job: Job, stage: str, percent: float, rows: list[tuple[str, str]],
                       note: str | None = None) -> str:
        is_video = job.kind == "tube"
        base_rows = [
            ("🔞 Title" if is_video else "🎬 Title", escape(job.title)),
            ("🎞️ Video" if is_video else "🎞️ Episode",
             escape(job.title) if is_video else f"S{escape(job.season)} • E{escape(job.episode)}"),
        ]
        return progress_card(
            title=job.title, episode="Video" if is_video else job.episode, stage=stage,
            percent=max(0.0, min(100.0, percent)),
            rows=base_rows + rows, extra_note=note,
            episode_label="Video" if is_video else "Episode",
        )

    # --------------------------------------------------------------- acquire
    async def _acquire_stream(self, job: Job, workdir: Path, panel: LivePanel) -> tuple[str, dict]:
        from anime_sources import download_provider_episode

        dl_q: "queue.Queue" = queue.Queue()
        state = {"percent": 0.0, "status": "Starting download…", "speed": "", "file": None,
                 "error": None, "engine": ""}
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
        job.extra.setdefault("futures", []).append(future)
        while not future.done():
            _drain_dl(dl_q, state)
            html = self._progress_html(
                job, state["status"], state["percent"],
                [("📥 Download", f"{progress_bar(state['percent'])} {state['percent']:.0f}%"),
                 ("⚡ Speed", state["speed"] or "—"),
                 ("🚚 Engine", _engine_label(state.get("engine")))],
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
        engine = state.get("engine") or "unknown"
        log.info("download engine winner for %s: %s", job.title, engine)
        return str(path), {"percent": 100.0, "engine": engine}

    async def _acquire_tube(self, job: Job, workdir: Path, panel: LivePanel) -> str:
        """Tube path: resolve video page → yt-dlp download (site scraper or generic)."""
        from autoanime.services import tube as tube_service

        dl_q: "queue.Queue" = queue.Queue()
        state = {"percent": 0.0, "status": "Resolving tube stream…", "speed": "", "file": None,
                 "error": None, "engine": ""}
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
        job.extra.setdefault("futures", []).append(future)
        while not future.done():
            _drain_dl(dl_q, state)
            html = self._progress_html(
                job, state["status"], state["percent"],
                [("📥 Download", f"{progress_bar(state['percent'])} {state['percent']:.0f}%"),
                 ("⚡ Speed", state["speed"] or "—"),
                 ("🚚 Engine", _engine_label(state.get("engine"))),
                 ("🌐 Tube", tube_service.source_name(job.source) if job.source else "generic")],
            )
            await panel.update(html)
            await asyncio.sleep(0.6)
        _drain_dl(dl_q, state)
        res = await future
        if not res.get("ok"):
            raise RuntimeError(state.get("error") or res.get("error") or "video download failed")
        path = res.get("file") or state.get("file") or _find_video(workdir)
        if not path or not Path(path).exists():
            path = _find_video(workdir)
        if not path:
            raise RuntimeError("Download finished but no video file was found")
        engine = res.get("engine") or state.get("engine") or "ytdlp"
        log.info("download engine winner for %s: %s", job.title, engine)
        return str(path), engine

    async def _acquire_torrent(self, job: Job, workdir: Path, panel: LivePanel) -> str:
        state = {"percent": 0.0, "status": "Starting torrent…", "speed": "", "file": None, "error": None}
        dl_q: "queue.Queue" = queue.Queue()
        loop = asyncio.get_running_loop()
        future = loop.run_in_executor(None, self._torrent_worker, job.url, workdir, dl_q)
        job.extra.setdefault("futures", []).append(future)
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
        try:
            from autoanime.services import engines as _engines
            _engines.register_process(proc)
        except Exception:  # noqa: BLE001
            pass
        tail = []
        try:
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
        finally:
            try:
                from autoanime.services import engines as _engines
                _engines.unregister_process(proc)
            except Exception:  # noqa: BLE001
                pass
        if proc.returncode != 0:
            return {"ok": False, "error": "aria2c failed: " + " | ".join(tail[-3:])[:300]}
        q.put({"percent": 100.0})
        return {"ok": True}

    # ------------------------------------------------------- channel target
    async def _notify_session_needed(self, job: Job, detail: str | None = None) -> None:
        """Tell the admin that a user session is required (once per job)."""
        target = config.LOG_CHANNEL or job.user_id
        text = cards_simple_warning(detail or user_session.missing_message())
        try:
            await send_card(self.client, target, text)
        except Exception as exc:  # noqa: BLE001
            log.debug("session notice failed: %s", exc)

    async def _resolve_target_channel(self, job: Job) -> dict | None:
        """Mapped channel for this title, or a per-anime channel via user session.

        Returns {"chat_id", "title", "link", "mapped", "session_upload"} or None
        when the job goes to the normal main/backup channel.
        """
        mapped = None
        try:
            mapped = await db.get_mapped_channel(job.title)
        except Exception as exc:  # noqa: BLE001
            log.warning("mapping lookup failed: %s", exc)
        if mapped:
            link = channel_link(mapped)
            return {
                "chat_id": int(mapped["chat_id"]),
                "title": mapped.get("title") or job.title,
                "link": link,
                "mapped": True,
                "session_upload": bool(config.SEPARATE_CHANNEL_UPLOAD and user_session.configured()),
            }
        if not config.SEPARATE_CHANNEL_UPLOAD:
            return None
        if not user_session.configured():
            log.warning("SEPARATE_CHANNEL_UPLOAD is ON but SESSION is missing — using the main channel")
            await self._notify_session_needed(job)
            return None
        try:
            info = await user_session.ensure_anime_channel(self.client, job.title)
        except user_session.UserSessionError as exc:
            log.warning("user session error: %s", exc)
            await self._notify_session_needed(job, str(exc))
            return None
        except Exception as exc:  # noqa: BLE001
            log.warning("separate anime channel failed: %s", exc)
            return None
        if not info or not info.get("chat_id"):
            return None
        return {
            "chat_id": int(info["chat_id"]),
            "title": info.get("title") or job.title,
            "link": channel_link(info),
            "mapped": True,
            "session_upload": True,
        }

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
            job.extra.setdefault("futures", []).append(enc_future)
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
        target = await self._resolve_target_channel(job)
        use_session = bool(target and target.get("session_upload") and user_session.configured())
        if target:
            store_chat = int(target["chat_id"])
        else:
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

            async def _session_upload(_path=e["path"], _cap=caption_short):
                return await user_session.upload_as_user(store_chat, _path, _cap, thumb=thumb)

            if use_session:
                upload_coro = _session_upload()
            else:
                upload_coro = upload_media(
                    client, store_chat, e["path"], caption_short,
                    thumbnail=thumb, progress_cb=up_cb,
                    disable_notification=(store_chat != job.chat_id),
                )
            task = asyncio.create_task(upload_coro)
            while not task.done():
                pct = 80 + up_state["percent"] / max(1, len(encoded)) * 0.15 + uploaded_count / max(1, len(encoded)) * 15
                mode_line = "👤 User session" if use_session else "🤖 Bot upload"
                await panel.update(self._progress_html(
                    job, f"Uploading {prof.label}", min(99.0, pct),
                    [("📤 Upload", f"{progress_bar(up_state['percent'])} {up_state['percent']:.0f}%"),
                     ("📦 Uploaded", f"{uploaded_count}/{len(good)} files"),
                     ("💾 Size", human_size(e["size"])),
                     ("🚚 Mode", mode_line),
                     ("⚙️ Download engine", _engine_label(job.extra.get("engine")))],
                ))
                await asyncio.sleep(1.5)
            try:
                if use_session:
                    msg = await task
                else:
                    msg = (await task)["messages"][-1]
            except Exception as exc:  # noqa: BLE001
                if use_session:
                    log.warning("user-session upload failed for %s, falling back to bot: %s", prof.key, exc)
                    try:
                        res = await upload_media(
                            client, store_chat, e["path"], caption_short,
                            thumbnail=thumb, disable_notification=(store_chat != job.chat_id),
                        )
                        msg = res["messages"][-1]
                        use_session = False
                    except Exception as exc2:  # noqa: BLE001
                        log.warning("upload failed for %s: %s", prof.key, exc2)
                        file_rows.append({"label": prof.label, "ok": False, "error": str(exc2)[:80]})
                        continue
                else:
                    log.warning("upload failed for %s: %s", prof.key, exc)
                    file_rows.append({"label": prof.label, "ok": False, "error": str(exc)[:80]})
                    continue
            msg_id = int(getattr(msg, "id", 0) or 0)
            uploaded_count += 1
            idx = quality_index(prof.key)
            try:
                await db.save_file(ep_key, str(idx), store_chat, msg_id, file_id_of(msg), e["size"])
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

        is_video = job.kind == "tube"
        pm_html = done_card(
            title=job.title, season=job.season, episode=job.episode,
            files=file_rows, synopsis=job.synopsis, ep_key=ep_key,
            episode_label="Video" if is_video else "Episode",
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
        if target and target.get("mapped"):
            # Mapped / separate channel: episode card with quality deep-link buttons.
            try:
                if thumb and Path(thumb).exists():
                    await client.send_photo(store_chat, thumb, caption=caption,
                                            reply_markup=channel_buttons)
                else:
                    await client.send_message(store_chat, caption, reply_markup=channel_buttons)
            except Exception as exc:  # noqa: BLE001
                log.warning("mapped channel post failed: %s", exc)

        main_markup = channel_buttons
        if target and target.get("mapped") and config.MAPPING_BATCH_MODE:
            # Batch mode: main channel card points at the mapped channel (AniwatchTvdl style).
            dl_btn = btn("📥 Download", url=target["link"], style=SUCCESS, raw=True) if target.get("link") else None
            rows = []
            if dl_btn is not None:
                rows.append([dl_btn])
            rows.append([
                btn("📢 Channel", url=channel_url, style=PRIMARY),
                btn("💬 Support", url=support_url, style=PRIMARY),
            ])
            main_markup = kb(*rows)
        mapped_to_main = bool(target and target.get("mapped") and int(config.MAIN_CHANNEL) == int(store_chat or 0))
        if job.announce and config.MAIN_CHANNEL and int(config.MAIN_CHANNEL) != int(job.chat_id) \
                and not mapped_to_main:
            try:
                if thumb and Path(thumb).exists():
                    await client.send_photo(config.MAIN_CHANNEL, thumb, caption=caption,
                                            reply_markup=main_markup)
                else:
                    await client.send_message(config.MAIN_CHANNEL, caption,
                                              reply_markup=main_markup)
            except Exception as exc:  # noqa: BLE001
                log.warning("main channel post failed: %s", exc)

        await db.mark_uploaded(ep_key, job.title, job.season, job.episode, ",".join(p.key for p in profiles))
        summary = " · ".join(
            f"{f['label']}: {human_size(f.get('size'))}" for f in file_rows if f.get("ok")
        )
        engine_line = f"engine: {_engine_label(job.extra.get('engine'))}"
        log_html = (
            f"<h3>✅ Uploaded</h3><p><b>{escape(job.title)}</b> — S{escape(job.season)} E{escape(job.episode)}</p>"
            f"<blockquote>{escape(summary)}<br/>{escape(engine_line)}</blockquote>"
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
        from autoanime.services import engines as _engines
        from autoanime.services import encoder as _encoder

        workdir = config.DOWNLOAD_DIR / f"job_{job.id}"
        workdir.mkdir(parents=True, exist_ok=True)
        _engine_token = _engines.set_current_job(job.id)
        _encoder_token = _encoder.set_current_job(job.id)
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

            source_file = None
            last_exc: Exception | None = None
            for attempt in (1, 2):
                try:
                    if job.kind == "torrent":
                        source_file = await self._acquire_torrent(job, workdir, panel)
                        job.extra["engine"] = "aria2_cli (torrent)"
                    elif job.kind == "tube":
                        source_file, eng = await self._acquire_tube(job, workdir, panel)
                        job.extra["engine"] = eng
                    else:
                        source_file, acq = await self._acquire_stream(job, workdir, panel)
                        job.extra["engine"] = acq.get("engine") or "unknown"
                    last_exc = None
                    break
                except Exception as exc:  # noqa: BLE001
                    last_exc = exc
                    if attempt == 2:
                        break
                    log.warning("download attempt %s failed for %s: %s — retrying once", attempt, job.title, exc)
                    await panel.update(self._progress_html(
                        job, "Retrying download…", 0.0,
                        [("📥 Status", "First attempt failed — trying again")],
                    ), force=True)
            if last_exc is not None or source_file is None:
                raise last_exc or RuntimeError("Download failed")

            await self._encode_and_publish(job, source_file, workdir, panel)
        finally:
            _engines.reset_current_job(_engine_token)
            _encoder.reset_current_job(_encoder_token)
            asyncio.create_task(self._safe_cleanup(job, workdir))

    # --------------------------------------------------------------- manga job
    async def _run_manga(self, job: Job) -> None:
        client = self.client
        src_id = job.extra.get("source", "")
        chapter = job.extra.get("chapter") or {}
        series = job.extra.get("series") or {}
        fmt = (job.extra.get("fmt") or "pdf").lower()
        from autoanime.services import engines as _engines
        from autoanime.services import encoder as _encoder

        workdir = config.DOWNLOAD_DIR / f"manga_{job.id}"
        workdir.mkdir(parents=True, exist_ok=True)
        _engine_token = _engines.set_current_job(job.id)
        _encoder_token = _encoder.set_current_job(job.id)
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
            job.extra.setdefault("futures", []).append(task)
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
                if meta and meta.get("synopsis"):
                    synopsis = str(meta["synopsis"])
                elif series.get("description"):
                    synopsis = str(series.get("description"))
            except Exception:  # noqa: BLE001
                synopsis = str(series.get("description") or "")

            caption = (
                f"<b>✦ {escape(title)} ✦</b>\n{DIVIDER}\n"
                f"➥ <b>Chapter</b> : <code>{escape(chapter_title)}</code>\n"
                f"➥ <b>Format</b>  : <code>{fmt.upper()}</code>\n"
                f"➥ <b>Pages</b>   : <code>{res.get('pages')}</code>\n"
                f"➥ <b>Size</b>    : <code>{escape(human_size(res.get('size')))}</code>\n"
                + (f"{DIVIDER}\n<blockquote>“{escape(truncate(synopsis, 360))}”</blockquote>\n" if synopsis else "")
                + f"<b>✦ {escape(config.BRAND_NAME)} ✦</b>"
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
            try:
                from autoanime.services import engines as _engines
                from autoanime.services import encoder as _encoder
                _engines.reset_current_job(_engine_token)
                _encoder.reset_current_job(_encoder_token)
            except Exception:  # noqa: BLE001
                pass
            asyncio.create_task(self._safe_cleanup(job, workdir))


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
