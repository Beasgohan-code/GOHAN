"""Video-tube service: search → video page → stream URL → yt-dlp download.

The tube path plugs in next to the manga (image pages) and anime (provider
streams) paths.  ``download_tube`` hands the resolved stream to yt-dlp; the
rest of the pipeline (5-quality FFmpeg encode → upload → caption + quality
buttons) is the same one the anime side uses.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

import config
import tube_sources
from tube_sources import (
    ResolvedStream, TubeError, TubeResult, get_tube_source, list_tube_sources,
    resolve_generic, resolve_tube, search_tube as _search_tube, source_for_url,
    source_name,
)

log = logging.getLogger("autoanime.tube")

VIDEO_EXTS = (".mp4", ".mkv", ".webm", ".mov", ".m4v", ".ts")
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def search_tube(query: str, sources: list[str] | None = None, limit_per_source: int = 4) -> list[dict]:
    """Search every registered tube source; returns plain dict results."""
    results = _search_tube(query, sources=sources, limit_per_source=limit_per_source)
    return [r.as_dict() for r in results]


def _human_speed(n) -> str:
    try:
        n = float(n or 0)
    except (TypeError, ValueError):
        return ""
    if n <= 0:
        return ""
    for unit in ("B/s", "KB/s", "MB/s", "GB/s"):
        if n < 1024 or unit == "GB/s":
            return f"{n:.1f} {unit}" if unit != "B/s" else f"{int(n)} {unit}"
        n /= 1024
    return ""


def _find_video(workdir: Path) -> str | None:
    files = [p for p in workdir.rglob("*") if p.is_file() and p.suffix.lower() in VIDEO_EXTS]
    if not files:
        return None
    files.sort(key=lambda p: p.stat().st_size, reverse=True)
    return str(files[0])


def _ydl_options(workdir: Path, headers: dict, progress_hook, sample_secs: int = 0) -> dict:
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "noplaylist": True,
        "outtmpl": str(Path(workdir) / "source.%(ext)s"),
        "format": "bestvideo*+bestaudio/best",
        "merge_output_format": "mp4",
        "retries": 3,
        "fragment_retries": 5,
        "socket_timeout": 30,
        "concurrent_fragment_downloads": 4,
        "nocheckcertificate": True,
        "http_headers": headers,
        "extractor_args": {"generic": {"impersonate": "chrome"}},
        "progress_hooks": [progress_hook],
    }
    if sample_secs and sample_secs > 0:
        opts["download_ranges"] = lambda info, ydl: [{"start_time": 0, "end_time": sample_secs}]
        opts["force_keyframes_at_cuts"] = False
    return opts


def download_tube(url: str, workdir, progress_q=None, *, resolved: ResolvedStream | None = None,
                  source_id: str | None = None, sample_secs: int = 0, max_bytes: int = 0) -> dict:
    """Resolve (if needed) and download a tube video with yt-dlp.

    Returns {"ok": bool, "file": path, "resolved": dict, "error": str}.
    Progress events are put on ``progress_q`` in the queue format used by
    ``autoanime.services.jobs._drain_dl``.
    """
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)

    def put(ev: dict) -> None:
        if progress_q is not None:
            try:
                progress_q.put(ev)
            except Exception:  # noqa: BLE001
                pass

    try:
        res = resolved or resolve_tube(url, source_id=source_id)
    except Exception as exc:  # noqa: BLE001
        err = f"{type(exc).__name__}: {exc}"
        put({"error": err})
        return {"ok": False, "error": err}

    headers = {"User-Agent": UA, "Referer": res.headers.get("Referer") or res.page_url or url}
    headers.update({k: v for k, v in (res.headers or {}).items() if v})
    headers["User-Agent"] = headers.get("User-Agent") or UA

    cancelled = {"flag": False}

    def hook(d: dict) -> None:
        status = d.get("status")
        if status == "downloading":
            if max_bytes and (d.get("downloaded_bytes") or 0) >= max_bytes:
                cancelled["flag"] = True
                import yt_dlp as _y
                raise _y.utils.DownloadCancelled("sample size reached")
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            got = d.get("downloaded_bytes") or 0
            pct = (got / total * 100.0) if total else (d.get("_percent_str") or "0").strip()
            put({
                "percent": f"{pct:.1f}%" if isinstance(pct, float) else str(pct),
                "speed": _human_speed(d.get("speed")),
                "status": "Downloading video with yt-dlp…",
            })
        elif status == "finished":
            put({"status": "Download finished — preparing file…", "percent": "100%"})
        elif status == "error":
            put({"error": "yt-dlp download error"})

    from autoanime.services import engines

    target = res.stream_url
    ytdlp_err = ""
    try:
        import yt_dlp
    except Exception as exc:  # noqa: BLE001
        yt_dlp = None
        ytdlp_err = f"yt-dlp is not installed: {exc}"
        engines.record("ytdlp", False, ytdlp_err)
    if yt_dlp is not None:
        put({"status": f"Resolving with yt-dlp ({res.source or 'generic'})…", "percent": "0%"})
        try:
            with yt_dlp.YoutubeDL(_ydl_options(workdir, headers, hook, sample_secs=sample_secs)) as ydl:
                ydl.extract_info(target, download=True)
        except Exception as exc:  # noqa: BLE001
            if cancelled["flag"]:
                # health-check sample: stopped on purpose after max_bytes
                parts = [p for p in workdir.rglob("*") if p.is_file() and p.stat().st_size > 0]
                parts.sort(key=lambda p: p.stat().st_size, reverse=True)
                if parts:
                    engines.record("ytdlp", True)
                    put({"engine": "ytdlp", "finished": True, "filename": str(parts[0]), "percent": "100%",
                         "status": "Sample block downloaded"})
                    return {"ok": True, "file": str(parts[0]), "partial": True, "engine": "ytdlp",
                            "bytes": parts[0].stat().st_size, "resolved": res.as_dict()}
                ytdlp_err = f"yt-dlp failed: {str(exc)[:280]}"
                engines.record("ytdlp", False, ytdlp_err)
            else:
                ytdlp_err = f"yt-dlp failed: {str(exc)[:280]}"
                engines.record("ytdlp", False, ytdlp_err)
                log.warning("tube yt-dlp failed for %s: %s — trying fallback engines", url[:80], exc)
        else:
            path = _find_video(workdir)
            if path:
                engines.record("ytdlp", True)
                put({"engine": "ytdlp", "status": "Download complete",
                     "finished": True, "filename": path, "percent": "100%"})
                return {"ok": True, "file": path, "bytes": Path(path).stat().st_size,
                        "engine": "ytdlp", "resolved": res.as_dict()}
            ytdlp_err = "yt-dlp finished but no video file was found"
            engines.record("ytdlp", False, ytdlp_err)

    # fallback: engine layer on the resolved stream URL (curl_cffi / HTTP / FFmpeg / aria2 / yt-dlp retry)
    filename = "source" + engines.guess_ext(target, ".mkv" if engines.is_hls(target) else ".mp4")
    try:
        fb = engines.download(
            target, workdir, filename, headers=headers, progress_q=progress_q,
            sample_secs=sample_secs, max_bytes=max_bytes, kind="tube", label=res.title or url,
        )
    except Exception as exc:  # noqa: BLE001
        err = f"{ytdlp_err + '; ' if ytdlp_err else ''}fallback engines failed: {exc}"[:400]
        put({"error": err})
        return {"ok": False, "error": err, "resolved": res.as_dict()}
    path = fb["path"]
    put({"finished": True, "filename": path, "percent": "100%", "status": "Download complete",
         "engine": fb["engine"]})
    return {"ok": True, "file": path, "bytes": Path(path).stat().st_size if Path(path).exists() else 0,
            "engine": fb["engine"], "partial": bool(fb.get("partial")), "resolved": res.as_dict()}


__all__ = [
    "search_tube", "resolve_tube", "resolve_generic", "download_tube",
    "list_tube_sources", "source_name", "source_for_url", "get_tube_source",
    "ResolvedStream", "TubeResult", "TubeError", "tube_sources",
]
