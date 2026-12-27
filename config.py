"""
Auto-Anime-Bot — configuration
==============================
Every value comes from the environment (or a .env file).  The same file also
holds the poster-engine settings that `dataset.py` and `chname.py` read, so
the 14 Anime-Poster-Bot poster styles work without edits.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent


def _get(name: str, default: str = "") -> str:
    return (os.getenv(name) or default).strip()


def _int(name: str, default: int = 0) -> int:
    try:
        return int(float(_get(name, str(default)) or default))
    except (ValueError, TypeError):
        return default


def _bool(name: str, default: bool = False) -> bool:
    raw = _get(name)
    if not raw:
        return default
    return raw.lower() in ("1", "true", "yes", "on", "y")


def _ids(name: str) -> set[int]:
    return {int(x) for x in re.split(r"[,\s]+", _get(name)) if x.lstrip("-").isdigit()}


# ============================================================================
# Branding
# ============================================================================
BOT_NAME = _get("BOT_NAME", "Auto Anime Bot")
VERSION = _get("VERSION", "1.0.0")
BOT_REPO = _get("BOT_REPO", "https://github.com/Beasgohan-code/Auto-Anime-Bot")
MAIN_CHANNEL_URL = _get("MAIN_CHANNEL_URL", "https://t.me/")
SUPPORT_URL = _get("SUPPORT_URL", "https://t.me/")
UPDATE_CHANNEL = _get("UPDATE_CHANNEL", MAIN_CHANNEL_URL)

# ============================================================================
# Telegram credentials
# ============================================================================
API_ID = _int("API_ID", 0)
API_HASH = _get("API_HASH")
BOT_TOKEN = _get("BOT_TOKEN")
OWNER_ID = _int("OWNER_ID", 0) or _int("OWNER", 0)          # OWNER = AutoAnimeBot alias
ADMINS = _ids("ADMINS") | ({OWNER_ID} if OWNER_ID else set())

# ============================================================================
# Channels
# ============================================================================
MAIN_CHANNEL = _int("MAIN_CHANNEL", 0) or _int("TARGET_CHAT_ID", 0) or _int("CHANNEL_ID", 0)  # new episode cards
LOG_CHANNEL = _int("LOG_CHANNEL", 0)            # process / encode logs
BACKUP_CHANNEL = _int("BACKUP_CHANNEL", 0)      # button-upload file store
CLOUD_CHANNEL = _int("CLOUD_CHANNEL", 0)        # samples + screenshots (optional)
FORCESUB_CHANNEL = _int("FORCESUB_CHANNEL", 0)
FORCESUB_CHANNEL_LINK = _get("FORCESUB_CHANNEL_LINK", "")

# ============================================================================
# Storage
# ============================================================================
DATA_DIR = Path(_get("DATA_DIR", str(BASE_DIR / "data")))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = Path(_get("DB_PATH", str(DATA_DIR / "autoanime.db")))
DOWNLOAD_DIR = Path(_get("DOWNLOAD_DIR", str(DATA_DIR / "downloads")))
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
MAX_CONCURRENT_JOBS = _int("WORKERS", 2)

# ============================================================================
# Encode / quality (5 qualities by default)
# ============================================================================
# Available keys live in autoanime/services/encoder.py::QUALITY_PROFILES
QUALITIES = [q.strip() for q in _get(
    "QUALITIES", "480p,720p,1080p,1080p HEVC,4K"
).split(",") if q.strip()]
DEFAULT_QUALITY = _get("DEFAULT_QUALITY", "720p")
FFMPEG = _get("FFMPEG", "ffmpeg")
FFPROBE = _get("FFPROBE", "ffprobe")
ARIA2C = _get("ARIA2C", "aria2c")
ARIA2_RPC = _get("ARIA2_RPC", "")                          # e.g. http://127.0.0.1:6800/jsonrpc
ARIA2_SECRET = _get("ARIA2_SECRET", "")                     # aria2 --rpc-secret
ARIA2_MAX_CONN = _int("ARIA2_MAX_CONN", 16)                # split connections for aria2
DOWNLOAD_ENGINES = _get("DOWNLOAD_ENGINES", "")             # optional preferred order, e.g. "aria2_cli,http"
FFMPEG_THREADS = _int("FFMPEG_THREADS", 0)      # 0 = ffmpeg decides
CRF_OFFSET = _int("CRF_OFFSET", 0)              # + raises CRF (smaller files)
FFMPEG_PRESET = _get("FFMPEG_PRESET", "")        # empty = per-profile default
ENCODE_TIMEOUT = _int("ENCODE_TIMEOUT", 3600 * 2)
KEEP_SOURCE_AFTER_ENCODE = _bool("KEEP_SOURCE_AFTER_ENCODE", False)

# Upload behaviour
BUTTON_UPLOAD = _bool("BUTTON_UPLOAD", True)
AUTO_DELETE_SECS = _int("AUTO_DELETE_SECS", 0)   # delete the PM card after N sec (0 = off)
MAX_UPLOAD_MB = _int("MAX_UPLOAD_MB", 1990)

# ============================================================================
# Filename / caption
# ============================================================================
FORMAT = _get("FORMAT", "[S{season}-E{episode}] {title} [{quality}] [{audio}]")
CAPTION = _get("CAPTION", "{FORMAT}")
EPISODE_CAPTION_STYLE = _get("EPISODE_CAPTION_STYLE", "variant")  # variant | classic

# ============================================================================
# Ongoing tracker (new-episode auto upload)
# ============================================================================
TRACKER_ENABLED = _bool("TRACKER_ENABLED", True)
TRACKER_INTERVAL = _int("TRACKER_INTERVAL", 0) or _int("SET_INTERVAL", 300)  # seconds between polls
RSS_FEEDS = [u.strip() for u in _get(
    "RSS_FEEDS", "https://subsplease.org/rss/?t="
).split(",") if u.strip()]
TRACK_ALL = _bool("TRACK_ALL", False)                    # grab every feed item
TRACK_TITLES = [t.strip().lower() for t in _get("TRACK_TITLES", "").split(",") if t.strip()]
TRACK_QUALITIES = [q.strip() for q in _get("TRACK_QUALITIES", ",".join(QUALITIES)).split(",") if q.strip()]
TRACK_SEASON = _int("TRACK_SEASON", 0)                   # 0 = detect from title
SCHEDULE_IST_OFFSET = float(_get("SCHEDULE_IST_OFFSET", "5.5"))

# ============================================================================
# Reference-bot compatibility switches (AutoAnimeBot / AniwatchTvdl / Poster)
# ============================================================================
# Env names are the ones the reference bots use; defaults keep pass-1 behaviour.
BOT_USERNAME = _get("BOT_USERNAME", "").lstrip("@")      # deep-link buttons
ADMIN_URL = _get("ADMIN_URL", "")
SESSION = _get("SESSION", "")                            # user session string (optional)
TEST_MODE = _bool("TEST_MODE", False)                    # mock client, no bot token
ENCODE_ENABLED = _bool("ENCODE", True)                   # ENCODE=False → upload source as-is
OG_UPLOAD = _bool("OG_UPLOAD", False)                     # also upload the original file
SS_UPLOAD = _bool("SS_UPLOAD", False)                     # sample clip + screenshots in CLOUD_CHANNEL
SEPARATE_CHANNEL_UPLOAD = _bool("SEPARATE_CHANNEL_UPLOAD", False)
LOG_ON_MAIN = _bool("LOG_ON_MAIN", False)                 # also post the encode log to MAIN_CHANNEL
SEND_SCHEDULE = _bool("SEND_SCHEDULE", False)             # daily 00:30 IST schedule post
RESTART_EVERDAY = _bool("RESTART_EVERDAY", False)         # daily 02:01 IST restart
DELETE_FILES_FROM_PMS = _bool("DELETE_FILES_FROM_PMS", False)
CRF = _int("CRF", 0)                                     # AutoAnimeBot CRF name (0 = profile default)
PROGRESS_BAR = _get("PROGRESS_BAR", "")                  # "filled,empty" chars or template
FSUB_LINK_EXPIRY = _int("FSUB_LINK_EXPIRY", 0)
WATERMARK_KEY = _get("WATERMARK_KEY", "")                # invisible poster watermark (Anime-Poster-Bot)
MAX_CHANNELS = _int("MAX_CHANNELS", 10)
MAPPING_BATCH_MODE = _bool("MAPPING_BATCH_MODE", True)  # mapped channel: one card per job
MAX_RANGE_EPISODES = _int("MAX_RANGE_EPISODES", 100)    # cap for "1-12" / "all" range jobs
LOG_FILE = _get("LOG_FILE", "")                        # empty = DATA_DIR/AutoAnimeBot.log
SAMPLE_FROM_INSTANT = _bool("SAMPLE_FROM_INSTANT", False)
# MongoDB names accepted for configuration parity (SQLite stays the store)
MONGO_SRV = _get("MONGO_SRV", "") or _get("MONGO_URL", "")
MONGO_NAME = _get("MONGO_NAME", "")
# AutoAnimeBot: extra RSS feeds for 1080 / 720 / sd quality variants
RSS_FEEDS_EXTRA = [u.strip() for u in _get("RSS_FEEDS_EXTRA", "").split(",") if u.strip()]
TARGET_CHAT_ID = _int("TARGET_CHAT_ID", 0)
SET_INTERVAL = _int("SET_INTERVAL", 300)

# ============================================================================
# Multi-source engine overrides
# ============================================================================
GOGO_BASE = _get("GOGO_BASE", "")
ANIMEDL_CONSUMET_URL = _get("ANIMEDL_CONSUMET_URL", "")
ANIMEDL_ANIWATCH_URL = _get("ANIMEDL_ANIWATCH_URL", "")

# ============================================================================
# Misc
# ============================================================================
PORT = _int("PORT", 0)
KEEP_ALIVE = _get("KEEP_ALIVE", "")
WEBAPP = _bool("WEBAPP", False)
WEB_SECRET = _get("WEB_SECRET", "change-me")
PREMIUM_PRICE_STARS = _int("PREMIUM_PRICE_STARS", 250)
FREE_DAILY_DOWNLOADS = _int("FREE_DAILY_DOWNLOADS", 5)
FREE_MAX_QUALITY = _get("FREE_MAX_QUALITY", "720p")
PREMIUM_DAILY_DOWNLOADS = _int("PREMIUM_DAILY_DOWNLOADS", 1000)
PREMIUM_MAX_QUALITY = _get("PREMIUM_MAX_QUALITY", "4K")
LOG_LEVEL = _get("LOG_LEVEL", "INFO").upper()
MAX_RESULTS = _int("MAX_RESULTS", 12)
MANGA_SEARCH_TIMEOUT = _int("MANGA_SEARCH_TIMEOUT", 14)
ANIME_SEARCH_TIMEOUT = _int("ANIME_SEARCH_TIMEOUT", 30)
MANGA_ADULT_SOURCES = _bool("MANGA_ADULT_SOURCES", False)
TUBE_ENABLED = _bool("TUBE_ENABLED", True)                 # adult video-tube path (/tube)
TUBE_SEARCH_LIMIT = _int("TUBE_SEARCH_LIMIT", 4)           # results per tube source

# /start images (random pick). Empty list = plain rich text card.
START_IMAGES = [u.strip() for u in _get(
    "START_IMAGES", ""
).split(",") if u.strip()]
if not START_IMAGES and _get("START_PIC"):
    START_IMAGES = [_get("START_PIC")]
FSUB_PIC = _get("FSUB_PIC", "")

# ============================================================================
# Poster engine (Anime-Poster-Bot templates) — names kept identical
# ============================================================================
ALLOWED_USERS = _ids("ALLOWED_USERS")
MENU_IMAGES = START_IMAGES or [
    "https://files.catbox.moe/5oonsm.jpg",
    "https://files.catbox.moe/9ufgme.jpg",
    "https://files.catbox.moe/4b8jvw.jpg",
    "https://files.catbox.moe/bli70r.jpg",
]
BRAND_TOP = _get("BRAND_TOP", "AUTO")
BRAND_BOTTOM = _get("BRAND_BOTTOM", "ANIME")
BRAND_NAME = _get("BRAND_NAME", f"{BRAND_TOP} {BRAND_BOTTOM}".strip())
USE_CHARACTER_PNG = _get("USE_CHARACTER_PNG", "1") != "0"
USE_ANILIST_CUTOUT = _get("USE_ANILIST_CUTOUT", "0") == "1"
FANART_CANDIDATES = _int("FANART_CANDIDATES", 15)
POSTER_CHOICES = _int("POSTER_CHOICES", 12)
BANNER_CHOICES = _int("BANNER_CHOICES", 12)
CHAR_MIN_HEIGHT = _int("CHAR_MIN_HEIGHT", 1400)
COVER_MIN_HEIGHT = _int("COVER_MIN_HEIGHT", 1350)
BANNER_MIN_WIDTH = _int("BANNER_MIN_WIDTH", 1920)
try:
    CHAR_MEDIUM_FILL = min(1.0, max(0.3, float(_get("CHAR_MEDIUM_FILL", "0.75"))))
    CHAR_WIDE_STRETCH = max(1.0, float(_get("CHAR_WIDE_STRETCH", "1.35")))
    MAX_UPSCALE = max(1.0, float(_get("MAX_UPSCALE", "4")))
except ValueError:
    CHAR_MEDIUM_FILL, CHAR_WIDE_STRETCH, MAX_UPSCALE = 0.75, 1.35, 4.0
RENDER_WORKERS = _int("RENDER_WORKERS", 2)
SAMPLE_ANIME_ID = _int("SAMPLE_ANIME_ID", 1535)
SAMPLES_DIR = BASE_DIR / "samples"
FANART_API_KEY = _get("FANART_API_KEY", "")
TMDB_API_KEY = _get("TMDB_API_KEY", "")
WEB_PANEL_TOKEN = _get("WEB_PANEL_TOKEN", "")
REMBG_MODEL = _get("REMBG_MODEL", "")
FONT_DIR = BASE_DIR / "fonts"
FONT_DIR.mkdir(exist_ok=True)

# values the unmodified poster templates read
os.environ.setdefault("POSTER_FONT_DIR", str(FONT_DIR))
for _k, _v in (("FANART_API_KEY", FANART_API_KEY), ("TMDB_API_KEY", TMDB_API_KEY),
               ("REMBG_MODEL", REMBG_MODEL)):
    if _v:
        os.environ[_k] = _v

# poster bot compatibility names
API_ID_POSTER = API_ID
POSTER_BRAND_TOP = BRAND_TOP
POSTER_BRAND_BOTTOM = BRAND_BOTTOM


def is_admin(user_id: int | None) -> bool:
    return bool(user_id) and (user_id == OWNER_ID or user_id in ADMINS)


def missing_required() -> list[str]:
    missing = []
    if not API_ID:
        missing.append("API_ID")
    if not API_HASH:
        missing.append("API_HASH")
    if not BOT_TOKEN:
        missing.append("BOT_TOKEN")
    if not OWNER_ID:
        missing.append("OWNER_ID")
    return missing
