"""FFmpeg encoding engine — 5 quality profiles + thumbnails.

Profiles (keys used in config.QUALITIES):
    480p         H.264, 480p,  CRF 28, AAC 96k,  MP4
    720p         H.264, 720p,  CRF 25, AAC 128k, MP4
    1080p        H.264, 1080p, CRF 22, AAC 160k, MP4
    1080p HEVC   H.265, 1080p, CRF 27, AAC 128k, MKV   (HDRip x265)
    4K           H.264, 2160p, CRF 24, AAC 192k, MP4
"""

from __future__ import annotations

import contextvars
import json
import logging
import os
import re
import shutil
import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path

_CURRENT_JOB_ID: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "current_job_id", default=None)
_ACTIVE_PROCS: dict = {}
_PROC_LOCK = threading.Lock()


def current_job_id() -> str | None:
    return _CURRENT_JOB_ID.get()


def set_current_job(job_id: str | None):
    return _CURRENT_JOB_ID.set(job_id)


def reset_current_job(token) -> None:
    try:
        _CURRENT_JOB_ID.reset(token)
    except Exception:  # noqa: BLE001
        pass


def _job_key(job_id: str | None = None) -> str | None:
    return _CURRENT_JOB_ID.get() if job_id is None else job_id


def register_process(proc, job_id: str | None = None) -> None:
    key = _job_key(job_id)
    with _PROC_LOCK:
        _ACTIVE_PROCS.setdefault(key, set()).add(proc)


def unregister_process(proc, job_id: str | None = None) -> None:
    key = _job_key(job_id)
    with _PROC_LOCK:
        bucket = _ACTIVE_PROCS.get(key)
        if bucket is not None:
            bucket.discard(proc)
            if not bucket:
                del _ACTIVE_PROCS[key]
            return
        for existing_key, existing_bucket in list(_ACTIVE_PROCS.items()):
            if proc in existing_bucket:
                existing_bucket.discard(proc)
                if not existing_bucket:
                    del _ACTIVE_PROCS[existing_key]
                return


def terminate_job(job_id: str | None) -> None:
    with _PROC_LOCK:
        procs = list(_ACTIVE_PROCS.pop(job_id, ()))
    for proc in procs:
        try:
            proc.terminate()
        except Exception:  # noqa: BLE001
            try:
                proc.kill()
            except Exception:  # noqa: BLE001
                pass


def terminate_all() -> None:
    with _PROC_LOCK:
        procs = [proc for bucket in _ACTIVE_PROCS.values() for proc in bucket]
        _ACTIVE_PROCS.clear()
    for proc in procs:
        try:
            proc.terminate()
        except Exception:  # noqa: BLE001
            try:
                proc.kill()
            except Exception:  # noqa: BLE001
                pass

import config

log = logging.getLogger("autoanime.encoder")


@dataclass(frozen=True)
class QualityProfile:
    key: str
    label: str
    height: int
    vcodec: str          # libx264 / libx265
    crf: int
    preset: str
    audio_bitrate: str
    ext: str             # mp4 / mkv
    note: str = ""


QUALITY_PROFILES: dict[str, QualityProfile] = {
    "480p": QualityProfile("480p", "480p", 480, "libx264", 28, "fast", "96k", "mp4", "Light • fast download"),
    "720p": QualityProfile("720p", "720p", 720, "libx264", 25, "fast", "128k", "mp4", "Balanced HD"),
    "1080p": QualityProfile("1080p", "1080p", 1080, "libx264", 22, "medium", "160k", "mp4", "Full HD"),
    "1080p HEVC": QualityProfile("1080p HEVC", "1080p HEVC • HDRip", 1080, "libx265", 27, "fast", "128k", "mkv", "x265 • small size"),
    "4K": QualityProfile("4K", "4K 2160p", 2160, "libx264", 24, "fast", "192k", "mp4", "Ultra HD"),
}

ALIASES = {
    "480": "480p", "480p": "480p",
    "720": "720p", "720p": "720p", "hd": "720p",
    "1080": "1080p", "1080p": "1080p", "fhd": "1080p",
    "hevc": "1080p HEVC", "hdrip": "1080p HEVC", "1080p hevc": "1080p HEVC",
    "1080p hevc • hdrip": "1080p HEVC", "x265": "1080p HEVC",
    "2160": "4K", "2160p": "4K", "4k": "4K", "uhd": "4K",
}


def get_profile(key: str) -> QualityProfile:
    k = str(key or "").strip()
    if k in QUALITY_PROFILES:
        return QUALITY_PROFILES[k]
    low = k.lower()
    resolved = ALIASES.get(low)
    if resolved:
        return QUALITY_PROFILES[resolved]
    for name, prof in QUALITY_PROFILES.items():
        if low in (name.lower(), prof.label.lower()):
            return prof
    return QUALITY_PROFILES["720p"]


def active_qualities() -> list[QualityProfile]:
    out, seen = [], set()
    for key in config.QUALITIES:
        prof = get_profile(key)
        if prof.key not in seen:
            seen.add(prof.key)
            out.append(prof)
    return out or [QUALITY_PROFILES["720p"]]


def quality_index(profile_or_key: str | QualityProfile) -> int:
    key = profile_or_key.key if isinstance(profile_or_key, QualityProfile) else get_profile(profile_or_key).key
    for i, k in enumerate(config.QUALITIES):
        if get_profile(k).key == key:
            return i
    return 0


# ---------------------------------------------------------------------------
# ffprobe
# ---------------------------------------------------------------------------
def probe_media(path: str | Path) -> dict:
    """Return {duration, width, height, has_audio, vcodec} using ffprobe."""
    info = {"duration": 0.0, "width": 0, "height": 0, "has_audio": True, "vcodec": ""}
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
        log.warning("ffprobe failed: %s", exc)
        return info
    try:
        info["duration"] = float((data.get("format") or {}).get("duration") or 0.0)
        for st in data.get("streams") or []:
            if st.get("codec_type") == "video" and not info["width"]:
                info["width"] = int(st.get("width") or 0)
                info["height"] = int(st.get("height") or 0)
                info["vcodec"] = st.get("codec_name") or ""
            if st.get("codec_type") == "audio":
                info["has_audio"] = True
        if not any(st.get("codec_type") == "audio" for st in data.get("streams") or []):
            info["has_audio"] = False
    except Exception:  # noqa: BLE001
        pass
    return info


# ---------------------------------------------------------------------------
# command builder
# ---------------------------------------------------------------------------
def build_ffmpeg_cmd(input_path: str | Path, output_path: str | Path,
                     profile: QualityProfile, *,
                     crf_offset: int = 0, preset_override: str = "",
                     threads: int = 0, has_audio: bool = True,
                     ffmpeg: str | None = None, title: str | None = None) -> list[str]:
    ffmpeg = ffmpeg or config.FFMPEG
    preset = preset_override or config.FFMPEG_PRESET or profile.preset
    crf = max(0, min(51, profile.crf + int(crf_offset)))

    cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-nostats",
           "-progress", "pipe:1", "-i", str(input_path),
           "-map", "0:v:0"]
    if has_audio:
        cmd += ["-map", "0:a:0?"]
    cmd += [
        "-vf", f"scale=-2:'min(ih,{profile.height})'",
        "-c:v", profile.vcodec,
        "-preset", preset,
        "-crf", str(crf),
        "-pix_fmt", "yuv420p",
    ]
    if profile.vcodec == "libx264":
        cmd += ["-profile:v", "high"]
    if profile.vcodec == "libx265":
        cmd += ["-tag:v", "hvc1", "-x265-params", "log-level=error"]
    if has_audio:
        cmd += ["-c:a", "aac", "-b:a", profile.audio_bitrate, "-ac", "2"]
    else:
        cmd += ["-an"]
    if threads and threads > 0:
        cmd += ["-threads", str(threads)]
    if profile.ext == "mp4":
        cmd += ["-movflags", "+faststart"]
    if title:
        cmd += ["-metadata", f"title={title}"]
    cmd += ["-max_muxing_queue_size", "2048", str(output_path)]
    return cmd


# ---------------------------------------------------------------------------
# encoding
# ---------------------------------------------------------------------------
_TIME_RE = re.compile(r"out_time=(?:(\d+):)?(\d{1,2}):(\d{1,2}(?:\.\d+)?)")
_SPEED_RE = re.compile(r"speed=\s*([\d.]+x)")


def encode_video(input_path: str | Path, output_path: str | Path,
                 profile: QualityProfile, *, title: str | None = None,
                 duration: float | None = None,
                 crf_offset: int | None = None,
                 progress_cb=None, timeout: int | None = None) -> dict:
    """Encode one file. Returns {'ok', 'path', 'size', 'error'}.

    progress_cb(percent: float, speed: str) is called while encoding.
    """
    input_path, output_path = Path(input_path), Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = shutil.which(config.FFMPEG) or config.FFMPEG
    if not shutil.which(config.FFMPEG) and not os.path.exists(config.FFMPEG):
        return {"ok": False, "error": f"ffmpeg not found ({config.FFMPEG})"}

    meta = probe_media(input_path)
    if duration is None or duration <= 0:
        duration = meta["duration"] or 0.0
    crf_offset = config.CRF_OFFSET if crf_offset is None else crf_offset
    cmd = build_ffmpeg_cmd(
        input_path, output_path, profile,
        crf_offset=crf_offset, threads=config.FFMPEG_THREADS,
        has_audio=meta.get("has_audio", True), ffmpeg=ffmpeg, title=title,
    )
    log.info("encode %s -> %s (%s)", input_path.name, output_path.name, profile.key)
    try:
        proc = subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            errors="ignore", bufsize=1,
        )
        register_process(proc)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"ffmpeg start failed: {exc}"}

    speed = "—"
    last_pct = -1.0
    try:
        for line in proc.stdout or []:
            line = line.strip()
            m = _TIME_RE.search(line)
            if m and duration > 0:
                h, mi, s = m.group(1), m.group(2), m.group(3)
                t = (int(h or 0) * 3600) + (int(mi) * 60) + float(s)
                pct = max(0.0, min(100.0, t / duration * 100.0))
                if progress_cb and (pct - last_pct >= 0.5 or pct >= 100):
                    last_pct = pct
                    progress_cb(pct, speed)
            elif line.startswith("speed="):
                ms = _SPEED_RE.search(line)
                if ms:
                    speed = ms.group(1)
        proc.wait(timeout=timeout or config.ENCODE_TIMEOUT)
        unregister_process(proc)
    except subprocess.TimeoutExpired:
        proc.kill()
        return {"ok": False, "error": "encode timeout"}
    except Exception as exc:  # noqa: BLE001
        proc.kill()
        return {"ok": False, "error": str(exc)}

    if proc.returncode != 0 or not output_path.exists() or output_path.stat().st_size < 1024:
        err = ""
        try:
            err = (proc.stderr.read() or "").strip().splitlines()[-1] if proc.stderr else ""
        except Exception:
            pass
        if output_path.exists():
            try:
                output_path.unlink()
            except OSError:
                pass
        return {"ok": False, "error": err or f"ffmpeg exit {proc.returncode}"}

    if progress_cb:
        progress_cb(100.0, speed)
    return {"ok": True, "path": str(output_path), "size": output_path.stat().st_size}


# ---------------------------------------------------------------------------
# thumbnail
# ---------------------------------------------------------------------------
def _font(name: str, size: int):
    from PIL import ImageFont
    for d in (config.FONT_DIR, config.Templates_DIR if hasattr(config, "Templates_DIR") else config.BASE_DIR / "Templates" / "fonts"):
        p = Path(d) / name
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size)
            except OSError:
                pass
    for p in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                continue
    try:
        return ImageFont.load_default(size)
    except Exception:
        return ImageFont.load_default()


def _fit_cover(img, w: int, h: int):
    from PIL import Image
    sw, sh = img.size
    scale = max(w / sw, h / sh)
    nw, nh = int(sw * scale + 0.5), int(sh * scale + 0.5)
    img = img.resize((nw, nh), Image.LANCZOS)
    left, top = (nw - w) // 2, (nh - h) // 2
    return img.crop((left, top, left + w, top + h))


def make_thumbnail(video_path: str | Path, out_path: str | Path, *,
                   title: str = "Anime", season: str | int = "1",
                   episode: str | int = "1", quality: str = "",
                   brand: str | None = None, at_percent: float = 0.25,
                   duration: float | None = None) -> str | None:
    """Grab a frame and build a 1280x720 thumbnail with title + episode badge."""
    from PIL import Image, ImageDraw, ImageEnhance
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_frame = out_path.with_suffix(".frame.jpg")
    try:
        if duration is None or duration <= 0:
            duration = probe_media(video_path)["duration"]
        # Prefer ~3 seconds (clear frame), then 25%, then first frame.
        ts_candidates = [3.0, max(1.0, (duration or 60.0) * at_percent), 0.0]
        for ts in ts_candidates:
            cmd = [config.FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                   "-ss", f"{ts:.2f}", "-i", str(video_path),
                   "-frames:v", "1", "-q:v", "2", str(tmp_frame)]
            proc = subprocess.run(cmd, capture_output=True, timeout=120)
            if proc.returncode == 0 and tmp_frame.exists() and tmp_frame.stat().st_size > 500:
                break
            try:
                if tmp_frame.exists():
                    tmp_frame.unlink()
            except OSError:
                pass
        if not tmp_frame.exists():
            return None

        frame = Image.open(tmp_frame).convert("RGB")
        frame = _fit_cover(frame, 1280, 720)
        frame = ImageEnhance.Color(frame).enhance(1.08)
        canvas = frame.copy()

        # bottom gradient shade for readable text
        shade = Image.new("L", (1, 720))
        for y in range(720):
            ratio = max(0.0, (y - 360) / 360.0)
            shade.putpixel((0, y), int(215 * (ratio ** 1.4)))
        mask = shade.resize((1280, 720))
        black = Image.new("RGB", (1280, 720), (8, 8, 14))
        canvas = Image.composite(black, canvas, mask)

        draw = ImageDraw.Draw(canvas)
        brand = (brand or config.BRAND_NAME or "Auto Anime").upper()
        f_brand = _font("Poppins-Bold.ttf", 24)
        f_ep = _font("Poppins-Bold.ttf", 26)
        f_title = _font("Poppins-Bold.ttf", 52)

        # top brand pill
        bw = draw.textlength(brand, font=f_brand)
        draw.rounded_rectangle([32, 28, 32 + bw + 36, 34 + 44], radius=14, fill=(255, 255, 255))
        draw.text((50, 55), brand, font=f_brand, fill=(18, 18, 28), anchor="lm")

        # episode badge bottom-left (avoid glyphs missing from Poppins)
        ep_text = f"S{season}  |  E{episode}"
        if quality:
            ep_text += f"  |  {quality}"
        ew = draw.textlength(ep_text, font=f_ep)
        draw.rounded_rectangle([32, 640, 32 + ew + 34, 640 + 48], radius=12, fill=(229, 9, 20))
        draw.text((49, 664), ep_text, font=f_ep, fill=(255, 255, 255), anchor="lm")

        # title (2 lines max) sits above the badge
        words = str(title).split()
        lines, cur = [], ""
        for w in words:
            trial = (cur + " " + w).strip()
            if cur and draw.textlength(trial, font=f_title) > 1216:
                lines.append(cur)
                cur = w
            else:
                cur = trial
        lines.append(cur)
        if len(lines) > 2:
            lines = lines[:1] + [" ".join(lines[1:])]
            while draw.textlength(lines[1] + "...", font=f_title) > 1216 and " " in lines[1]:
                lines[1] = lines[1].rsplit(" ", 1)[0]
            lines[1] += "..."
        y = 622 - 58 * len(lines)
        for line in lines:
            draw.text((34, y), line, font=f_title, fill=(255, 255, 255),
                      stroke_width=2, stroke_fill=(0, 0, 0))
            y += 58

        canvas.save(out_path, "JPEG", quality=92, optimize=True)
        return str(out_path)
    except Exception as exc:  # noqa: BLE001
        log.info("thumbnail skipped: %s", exc)
        return None
    finally:
        for p in (tmp_frame, out_path.with_suffix(".frame2.jpg")):
            try:
                if p.exists():
                    p.unlink()
            except OSError:
                pass
