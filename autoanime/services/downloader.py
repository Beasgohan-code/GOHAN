"""Telegram upload helpers (video/document, progress, split, 2 GB limit)."""

from __future__ import annotations

import asyncio
import logging
import queue
import re
import shutil
import subprocess
from pathlib import Path

import config
from autoanime.services.encoder import probe_media

log = logging.getLogger("autoanime.uploader")

VIDEO_EXTS = (".mp4", ".mkv", ".m4v", ".webm", ".mov", ".ts", ".avi")


def split_video(path: str | Path, max_bytes: int) -> list[str]:
    """Split a too-large video into stream-copied parts."""
    path = Path(path)
    meta = probe_media(path)
    dur = meta.get("duration") or 0
    size = path.stat().st_size
    if dur <= 0 or size <= max_bytes:
        return []
    part_dur = max(60.0, dur * (max_bytes / size) * 0.92)
    out_pattern = path.with_name(path.stem + ".part%03d" + path.suffix)
    ffmpeg = shutil.which(config.FFMPEG) or config.FFMPEG
    cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(path),
           "-c", "copy", "-map", "0", "-f", "segment",
           "-segment_time", f"{part_dur:.1f}", "-reset_timestamps", "1", str(out_pattern)]
    subprocess.run(cmd, capture_output=True, timeout=config.ENCODE_TIMEOUT)
    prefix = path.stem + ".part"
    return sorted(str(p) for p in path.parent.glob(prefix + "*" + path.suffix))


async def upload_media(client, chat_id: int, path: str | Path, caption: str = "",
                       reply_markup=None, thumbnail: str | None = None,
                       as_document: bool | None = None, progress_cb=None,
                       disable_notification: bool = False) -> dict:
    """Upload one video/document. Returns {'messages': [Message], 'parts': n}.

    Files larger than MAX_UPLOAD_MB are split into parts and sent as documents.
    progress_cb(percent) is called from the event loop.
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(str(path))
    size = path.stat().st_size
    max_bytes = config.MAX_UPLOAD_MB * 1024 * 1024
    ext = path.suffix.lower()

    parts: list[Path] = [path]
    if size > max_bytes and ext in VIDEO_EXTS:
        split = await asyncio.to_thread(split_video, path, max_bytes)
        if split:
            parts = [Path(p) for p in split]
        else:
            raise RuntimeError(f"File is {size / 1048576:.0f} MB — too large for Telegram")

    loop = asyncio.get_running_loop()
    messages = []
    total_parts = len(parts)
    for i, part in enumerate(parts, 1):
        part_size = part.stat().st_size
        meta = await asyncio.to_thread(probe_media, part)
        part_caption = caption if total_parts == 1 else f"{caption}\n<i>(part {i}/{total_parts})</i>"
        part_caption = (part_caption or "")[:1024]

        def progress(current, total, _i=i):
            if progress_cb:
                try:
                    base = (_i - 1) / total_parts
                    pct = (base + (current / total if total else 0) / total_parts) * 100
                    loop.call_soon_threadsafe(progress_cb, pct)
                except Exception:
                    pass

        use_doc = as_document if as_document is not None else (
            part.suffix.lower() not in VIDEO_EXTS or part_size > max_bytes or total_parts > 1
        )
        thumb = str(thumbnail) if thumbnail and Path(thumbnail).exists() and part.suffix.lower() in (".mp4", ".mkv", ".m4v") else None

        if use_doc:
            msg = await client.send_document(
                chat_id=chat_id, document=str(part), caption=part_caption,
                thumb=thumb, reply_markup=reply_markup if i == total_parts else None,
                progress=progress if progress_cb else None,
                disable_notification=disable_notification,
            )
        else:
            msg = await client.send_video(
                chat_id=chat_id, video=str(part), caption=part_caption,
                thumb=thumb, duration=int(meta.get("duration") or 0),
                width=int(meta.get("width") or 0), height=int(meta.get("height") or 0),
                supports_streaming=True,
                reply_markup=reply_markup if i == total_parts else None,
                progress=progress if progress_cb else None,
                disable_notification=disable_notification,
            )
        messages.append(msg)
    return {"messages": messages, "parts": total_parts}


def file_id_of(message) -> str | None:
    for attr in ("video", "document", "animation", "audio"):
        media = getattr(message, attr, None)
        if media is not None:
            return getattr(media, "file_id", None)
    return None


async def copy_stored_file(client, chat_id: int, record: dict):
    """Send a stored quality file to a user via copy_message."""
    return await client.copy_message(
        chat_id=chat_id,
        from_chat_id=int(record["chat_id"]),
        message_id=int(record["message_id"]),
    )
