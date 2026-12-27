"""Small media helpers: thumbnails, metadata, covers.

Keeps ffmpeg calls in one place so the anime, tube and sample paths share them.
"""

from __future__ import annotations

import logging
import shutil
import subprocess
from pathlib import Path

import config

log = logging.getLogger("autoanime.media")


def _ffmpeg() -> str:
    return shutil.which(config.FFMPEG) or config.FFMPEG


def extract_frame(video: str | Path, out: str | Path, *, at: float = 3.0,
                  fallback_first: bool = True) -> str | None:
    """Extract a single frame at *at* seconds; fall back to first frame on failure."""
    video, out = Path(video), Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    ff = _ffmpeg()
    for ts in ((at, 0.0) if fallback_first else (at,)):
        try:
            proc = subprocess.run(
                [ff, "-y", "-hide_banner", "-loglevel", "error",
                 "-ss", f"{max(0.0, ts):.2f}", "-i", str(video),
                 "-frames:v", "1", "-q:v", "2", str(out)],
                capture_output=True, timeout=120,
            )
            if proc.returncode == 0 and out.exists() and out.stat().st_size > 0:
                return str(out)
        except Exception as exc:  # noqa: BLE001
            log.debug("extract_frame failed at %s: %s", ts, exc)
    return None


def set_metadata(path: str | Path, *, title: str = "", performer: str = "",
                 duration: float | None = None) -> bool:
    """Attach title/performer/duration metadata to a media file (in place)."""
    path = Path(path)
    if not path.exists():
        return False
    tmp = path.with_suffix(path.suffix + ".meta" + path.suffix)
    ff = _ffmpeg()
    cmd = [ff, "-y", "-hide_banner", "-loglevel", "error", "-i", str(path),
           "-c", "copy", "-map_metadata", "0"]
    if title:
        cmd += ["-metadata", f"title={title}"]
    if performer:
        cmd += ["-metadata", f"artist={performer}", "-metadata", f"performer={performer}"]
    if duration:
        cmd += ["-metadata", f"duration={duration:.3f}"]
    cmd.append(str(tmp))
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=300)
        if proc.returncode == 0 and tmp.exists() and tmp.stat().st_size > 0:
            tmp.replace(path)
            return True
    except Exception as exc:  # noqa: BLE001
        log.debug("set_metadata failed: %s", exc)
    try:
        if tmp.exists():
            tmp.unlink()
    except OSError:
        pass
    return False


def make_cover(image_path: str | Path, out_path: str | Path, size: tuple[int, int] = (640, 640)) -> str | None:
    """Resize an image to a square cover and save it (uses ffmpeg scale)."""
    image_path, out_path = Path(image_path), Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ff = _ffmpeg()
    try:
        proc = subprocess.run(
            [ff, "-y", "-hide_banner", "-loglevel", "error", "-i", str(image_path),
             "-vf", f"scale={size[0]}:{size[1]}:force_original_aspect_ratio=increase,"
                    f"crop={size[0]}:{size[1]}", str(out_path)],
            capture_output=True, timeout=120,
        )
        if proc.returncode == 0 and out_path.exists():
            return str(out_path)
    except Exception as exc:  # noqa: BLE001
        log.debug("make_cover failed: %s", exc)
    return None


# Re-export the existing rich thumbnail builder for compatibility.
from autoanime.services.encoder import make_thumbnail  # noqa: E402

__all__ = ["extract_frame", "set_metadata", "make_cover", "make_thumbnail"]
