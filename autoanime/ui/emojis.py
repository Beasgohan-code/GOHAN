"""Premium emoji map and helper.

Custom Telegram emoji IDs can be set in CUSTOM_EMOJI_IDS. When an ID is empty,
the plain emoji is used. The helper also returns a Telegram HTML custom-emoji
tag for rich messages when an ID exists.
"""

from __future__ import annotations

# Single map: key -> plain emoji fallback.
EMOJI: dict[str, str] = {
    "sparkle": "✨",
    "star": "⭐",
    "search": "🔍",
    "anime": "🎬",
    "manga": "📚",
    "tube": "🎞️",
    "poster": "🎨",
    "schedule": "📅",
    "calendar": "🗓️",
    "fav": "❤",
    "fav_off": "🤍",
    "settings": "⚙️",
    "help": "📖",
    "channel": "📢",
    "home": "🏠",
    "ok": "✅",
    "fail": "❌",
    "warn": "⚠️",
    "info": "ℹ️",
    "download": "📥",
    "upload": "📤",
    "speed": "⚡",
    "file": "📦",
    "size": "💾",
    "engine": "🚚",
    "link": "🔗",
    "user": "👤",
    "bot": "🤖",
    "stats": "📊",
    "sources": "🌐",
    "quality": "🎚️",
    "episode": "🎞️",
    "video": "🎞️",
    "season": "📺",
    "play": "▶️",
    "back": "◀️",
    "close": "✖️",
    "dot": "•",
    "done": "🎉",
    "progress": "⏳",
    "log": "🧾",
    "lock": "🔒",
    "map": "🗺️",
    "range": "🔢",
    "brand": "🎨",
    "sample": "📺",
    "support": "💬",
    "new": "🆕",
}

# Optional custom Telegram emoji IDs (document_id strings). Keep empty for plain fallback.
CUSTOM_EMOJI_IDS: dict[str, str] = {}


def e(key: str, default: str = "") -> str:
    """Return the emoji for *key* (plain fallback)."""
    return EMOJI.get(key, default or "•")


def et(key: str, default: str = "") -> str:
    """Return a Telegram HTML emoji tag when a custom ID exists, else plain emoji."""
    plain = e(key, default)
    eid = (CUSTOM_EMOJI_IDS.get(key) or "").strip()
    if eid and eid.isdigit():
        return f'<tg-emoji emoji-id="{eid}">{plain}</tg-emoji>'
    return plain


def em(text: str, mapping: dict[str, str] | None = None) -> str:
    """Replace ``{key}`` placeholders in *text* with emoji values."""
    mapping = mapping or EMOJI
    try:
        return text.format_map(_SafeMap(mapping))
    except Exception:
        return text


class _SafeMap(dict):
    def __missing__(self, key):  # pragma: no cover - defensive
        return "{" + key + "}"
