"""Episode extras: sample clip, screenshots, MediaInfo (AutoAnimeBot SS_UPLOAD).

Ported feature set from kaif-00z/AutoAnimeBot (GPL-3.0) — screenshots +
sample clip + MediaInfo caption, posted to CLOUD_CHANNEL and linked from the
channel post as "Sample & Screenshots".
"""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
from pathlib import Path

import config
from autoanime.utils.formatting import human_size, sanitize_filename

log = logging.getLogger("autoanime.extras")


def _ffmpeg() -> str:
    return shutil.which(config.FFMPEG) or config.FFMPEG


def media_info(path: str | Path) -> dict:
    """ffprobe details used by the MediaInfo block."""
    path = Path(path)
    info: dict = {
        "file": path.name,
        "size": path.stat().st_size if path.exists() else 0,
        "duration": 0.0, "width": 0, "height": 0,
        "vcodec": "", "acodec": "", "bit_rate": 0,
    }
    try:
        proc = subprocess.run(
            [config.FFPROBE, "-v", "error", "-print_format", "json",
             "-show_format", "-show_streams", str(path)],
            capture_output=True, text=True, timeout=60,
        )
        if proc.returncode != 0:
            return info
        data = json.loads(proc.stdout or "{}")
    except Exception as exc:  # noqa: BLE001
        log.debug("media_info failed: %s", exc)
        return info
    fmt = data.get("format") or {}
    try:
        info["duration"] = float(fmt.get("duration") or 0.0)
        info["bit_rate"] = int(fmt.get("bit_rate") or 0)
    except (TypeError, ValueError):
        pass
    for st in data.get("streams") or []:
        if st.get("codec_type") == "video" and not info["vcodec"]:
            info["width"] = int(st.get("width") or 0)
            info["height"] = int(st.get("height") or 0)
            info["vcodec"] = st.get("codec_name") or ""
        elif st.get("codec_type") == "audio" and not info["acodec"]:
            info["acodec"] = st.get("codec_name") or ""
    return info


def format_media_info(info: dict) -> str:
    """Short MediaInfo block for captions."""
    dur = float(info.get("duration") or 0)
    mins, secs = divmod(int(dur), 60)
    br = float(info.get("bit_rate") or 0) / 1000.0
    return (
        "📜 <b>MediaInfo</b>\n"
        f"🎞️ Video : <code>{info.get('vcodec') or '—'} {info.get('width')}x{info.get('height')}</code>\n"
        f"🔊 Audio : <code>{info.get('acodec') or '—'}</code>\n"
        f"⏱️ Length: <code>{mins}:{secs:02d}</code>\n"
        f"💾 Size  : <code>{human_size(info.get('size'))}</code>\n"
        f"📶 Bitrate: <code>{br:.0f} kbps</code>"
    )


def make_screenshots(video: str | Path, out_dir: str | Path, count: int = 10) -> list[str]:
    """Grab `count` evenly spaced JPEG screenshots (AutoAnimeBot screenshot grid)."""
    video, out_dir = Path(video), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    info = media_info(video)
    duration = info.get("duration") or 0.0
    if duration <= 0:
        return []
    fps = _ffmpeg()
    out: list[str] = []
    for i in range(1, count + 1):
        ts = duration * i / (count + 1)
        dest = out_dir / f"shot_{i:02d}.jpg"
        try:
            proc = subprocess.run(
                [fps, "-y", "-hide_banner", "-loglevel", "error",
                 "-ss", f"{ts:.2f}", "-i", str(video), "-frames:v", "1",
                 "-vf", "scale=-2:'min(720,ih)'", "-q:v", "3", str(dest)],
                capture_output=True, timeout=60,
            )
            if proc.returncode == 0 and dest.exists() and dest.stat().st_size > 500:
                out.append(str(dest))
        except Exception:  # noqa: BLE001
            continue
    return out


def make_sample_clip(video: str | Path, out_path: str | Path, seconds: int = 15) -> str | None:
    """Cut a short sample clip (stream copy, small re-encode fallback)."""
    video, out_path = Path(video), Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fps = _ffmpeg()
    try:
        proc = subprocess.run(
            [fps, "-y", "-hide_banner", "-loglevel", "error", "-i", str(video),
             "-t", str(max(1, int(seconds))), "-c:v", "libx264", "-preset", "veryfast",
             "-crf", "30", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart",
             str(out_path)],
            capture_output=True, timeout=180,
        )
        if proc.returncode == 0 and out_path.exists() and out_path.stat().st_size > 500:
            return str(out_path)
    except Exception as exc:  # noqa: BLE001
        log.info("sample clip failed: %s", exc)
    return None


def channel_post_url(channel_id: int | str, message_id: int) -> str:
    """Public t.me link for a channel post (-100... ids use the /c/ form)."""
    s = str(channel_id)
    if s.startswith("@"):
        return f"https://t.me/{s[1:]}/{message_id}"
    if s.startswith("-100"):
        return f"https://t.me/c/{s[4:]}/{message_id}"
    return f"https://t.me/{s}/{message_id}"


async def upload_sample_bundle(client, channel_id: int, video: str | Path,
                               workdir: str | Path, title: str = "Anime") -> dict:
    """Post sample clip + screenshots to CLOUD_CHANNEL; returns link + info text."""
    workdir = Path(workdir) / "extras"
    workdir.mkdir(parents=True, exist_ok=True)
    info = media_info(video)
    shots = make_screenshots(video, workdir / "shots", count=6)
    clip = make_sample_clip(video, workdir / f"{sanitize_filename(title)}_sample.mp4", seconds=12)
    caption = format_media_info(info)
    result = {"url": None, "info": caption, "shots": len(shots), "clip": bool(clip)}
    if not channel_id or not client:
        return result
    try:
        if clip:
            msg = await client.send_video(
                channel_id, clip, caption=caption, supports_streaming=True,
                width=info.get("width") or 0, height=info.get("height") or 0,
                duration=int(info.get("duration") or 0),
            )
            result["url"] = channel_post_url(channel_id, getattr(msg, "id", 0))
        for shot in shots[:4]:
            await client.send_photo(channel_id, shot)
    except Exception as exc:  # noqa: BLE001
        log.warning("sample bundle upload failed: %s", exc)
    return result
