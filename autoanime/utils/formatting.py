"""Small text / number helpers shared by services and UI."""

from __future__ import annotations

import html
import re


def human_size(num: float | int | None) -> str:
    if not num:
        return "—"
    num = float(num)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(num) < 1024.0 or unit == "TB":
            return f"{num:.2f} {unit}" if unit != "B" else f"{int(num)} B"
        num /= 1024.0
    return f"{num:.2f} TB"


def human_time(seconds: float | int | None) -> str:
    if seconds is None:
        return "—"
    try:
        seconds = int(float(seconds))
    except (ValueError, TypeError):
        return "—"
    if seconds < 0:
        seconds = 0
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}h {m:02d}m {s:02d}s"
    if m:
        return f"{m}m {s:02d}s"
    return f"{s}s"


def progress_bar(percent: float | int | None, width: int = 14) -> str:
    try:
        pct = max(0.0, min(100.0, float(percent or 0)))
    except (ValueError, TypeError):
        pct = 0.0
    filled_ch, empty_ch = "▰", "▱"
    # PROGRESS_BAR env (AutoAnimeBot): "filled,empty" e.g. "█,░" or a template
    # containing {bar} plus optional prefix/suffix.
    try:
        import config  # local import: config may not exist in tiny tools
        tpl = str(getattr(config, "PROGRESS_BAR", "") or "").strip()
        if tpl:
            core = tpl
            if "{bar}" in core:
                tail = core.split("{bar}", 1)[1].strip().strip("{}").strip()
                core = tail[:2] if len(tail) >= 2 else ""
            if not core:
                a, b = filled_ch, empty_ch
            elif "," in core:
                a, b = core.split(",", 1)
            else:
                a, b = core[0], core[1]
            if a and b:
                filled_ch, empty_ch = a, b
    except Exception:
        pass
    filled = int(round(width * pct / 100.0))
    return filled_ch * filled + empty_ch * (width - filled)


def sanitize_filename(name: str, limit: int = 120) -> str:
    name = re.sub(r'[\\/*?:"<>|\r\n\t]+', " ", str(name or "")).strip()
    name = re.sub(r"\s+", " ", name)
    return (name[:limit].strip() or "file")


def truncate(text: str | None, limit: int = 300, suffix: str = "…") -> str:
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    if end > limit * 0.55:
        return cut[: end + 1]
    return cut.rsplit(" ", 1)[0].rstrip(",;:-") + suffix


def strip_html(text: str | None) -> str:
    text = html.unescape(str(text or ""))
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\(Source:[^)]*\)", "", text, flags=re.I)
    return re.sub(r"\s+", " ", text).strip()


def escape(text: str | None) -> str:
    return html.escape(str(text or ""), quote=False)


_EP_PATTERNS = [
    re.compile(r"S(?P<season>\d{1,2})[ ._-]?E(?P<ep>\d{1,4}(?:\.\d+)?)", re.I),
    re.compile(r"(?P<season>\d{1,2})x(?P<ep>\d{1,3}(?:\.\d+)?)"),
    re.compile(r"(?:Episode|Ep|EP|E)[ ._#-]*(?P<ep>\d{1,4}(?:\.\d+)?)", re.I),
    re.compile(r"\s-\s(?P<ep>\d{1,4}(?:\.\d+)?)(?:\s|\[|\(|$)"),
]


def parse_episode_title(title: str) -> dict:
    """Extract show / season / episode from a release title.

    '[SubsPlease] Solo Leveling - 05 (1080p) [ABC].mkv'
      -> {'show': 'Solo Leveling', 'season': '1', 'episode': '5'}
    """
    raw = re.sub(r"\.(mkv|mp4|avi|torrent)$", "", str(title or ""), flags=re.I)
    raw = re.sub(r"\[[0-9A-Fa-f]{6,}\]", " ", raw)
    raw = re.sub(r"\[[^\]]*(?:1080|720|480|2160|x265|HEVC|AAC|WEB|BD)[^\]]*\]", " ", raw, flags=re.I)
    raw = re.sub(r"\((?:1080|720|480|2160)p?[^)]*\)", " ", raw, flags=re.I)
    raw = re.sub(r"\[[^\]]*\]", " ", raw)  # [SubsPlease] and friends
    raw = re.sub(r"\s+", " ", raw).strip(" -_")

    season, episode = None, None
    for pat in _EP_PATTERNS:
        m = pat.search(raw)
        if m:
            gd = m.groupdict()
            season = gd.get("season") or season
            episode = gd.get("episode") or gd.get("ep")
            raw = (raw[: m.start()] + " " + raw[m.end():]).strip(" -_")
            break
    show = re.sub(r"[._]+", " ", raw)
    show = re.sub(r"\s+", " ", show).strip(" -_")
    return {
        "show": show or str(title or "Unknown"),
        "season": str(int(season)) if season and str(season).isdigit() else (season or "1"),
        "episode": str(int(float(episode))) if episode and re.match(r"^\d+(?:\.\d+)?$", episode) and float(episode).is_integer() else (episode or "1"),
    }


def parse_quality_from_title(title: str) -> str:
    m = re.search(r"(2160|1080|720|480)\s*p?", str(title or ""), re.I)
    return f"{m.group(1)}p" if m else "auto"
