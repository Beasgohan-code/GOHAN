"""Stream download wrapper — delegates to the engine layer.

The engine layer (``autoanime.services.engines``) picks the best engine for
the stream (FFmpeg for HLS, aria2 RPC/CLI, curl_cffi, HTTP range resume,
yt-dlp) and falls back on failure.  ``download_stream`` keeps the old
signature used by ``download_provider_episode``.
"""

from __future__ import annotations

import logging
import shutil
from pathlib import Path

log = logging.getLogger("anime_sources.streamdl")

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


def _find_binary() -> str:
    """Kept for compatibility: the ffmpeg binary used by the HLS engine."""
    found = shutil.which("ffmpeg")
    if not found:
        raise FileNotFoundError("ffmpeg not found")
    return found


def download_stream(stream_url: str, headers: dict, task_dir: Path, save_name: str,
                    title: str, progress_queue, dl_type: str = "sub") -> str:
    """Download one stream (m3u8/mp4) with engine fallback; return the file path."""
    from autoanime.services import engines

    task_dir = Path(task_dir)
    task_dir.mkdir(parents=True, exist_ok=True)
    ext = engines.guess_ext(stream_url, ".mkv" if engines.is_hls(stream_url) else ".mp4")
    filename = f"{save_name}{ext}"
    try:
        progress_queue.put({"status": f"📥 Downloading: {title}", "title": title, "type": dl_type})
    except Exception:  # noqa: BLE001
        pass
    try:
        res = engines.download(
            stream_url, task_dir, filename, headers=headers, progress_q=progress_queue,
            kind="anime", label=title,
        )
    except Exception as exc:  # noqa: BLE001
        try:
            progress_queue.put({"error": str(exc)[:300]})
        except Exception:  # noqa: BLE001
            pass
        raise RuntimeError(str(exc)) from exc
    label = engines.ENGINE_LABELS.get(res["engine"], res["engine"])
    try:
        progress_queue.put({"status": f"⬇️ Engine: {label}", "engine": res["engine"]})
    except Exception:  # noqa: BLE001
        pass
    return res["path"]
