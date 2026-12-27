"""Force-subscription checks — multi-channel, DB backed (AniwatchTvdl parity).

Channels live in the ``fsub_channels`` table and are managed from the admin
panel (/fsub, or the 📡 Force-Sub button in /manage).  A channel has a mode:

  off  — user must be a normal member (join the channel)
  on   — join-request mode: a pending join request counts as subscribed

``FORCESUB_CHANNEL`` / ``FORCESUB_CHANNEL_LINK`` from the environment still
work as a legacy single-channel entry.
"""

from __future__ import annotations

import logging

import config
from autoanime import db as db_module

log = logging.getLogger("autoanime.fsub")
db = db_module.db


async def channels() -> list[dict]:
    """Every force-sub channel: DB rows plus the legacy env channel."""
    try:
        rows = await db.list_fsub_channels()
    except Exception:  # noqa: BLE001
        rows = []
    legacy = int(config.FORCESUB_CHANNEL or 0)
    if legacy and not any(int(r["chat_id"]) == legacy for r in rows):
        rows.insert(0, {
            "chat_id": legacy, "title": "Channel", "username": "",
            "invite_link": config.FORCESUB_CHANNEL_LINK or "", "mode": "off",
        })
    return rows


def link_of(channel: dict) -> str:
    username = (channel.get("username") or "").lstrip("@")
    if username:
        return f"https://t.me/{username}"
    link = channel.get("invite_link") or ""
    if link:
        return link
    if int(channel.get("chat_id") or 0) == int(config.FORCESUB_CHANNEL or 0) and config.FORCESUB_CHANNEL_LINK:
        return config.FORCESUB_CHANNEL_LINK
    return config.MAIN_CHANNEL_URL


async def links() -> list[tuple[str, str]]:
    out = []
    for ch in await channels():
        out.append((ch.get("title") or "Channel", link_of(ch)))
    return out


def channel_link() -> str:
    """Primary link for simple messages (first channel or the configured link)."""
    if config.FORCESUB_CHANNEL_LINK:
        return config.FORCESUB_CHANNEL_LINK
    return config.MAIN_CHANNEL_URL


def _status_value(status) -> str:
    value = getattr(status, "value", status)
    text = str(value or "").lower()
    if "." in text:
        text = text.rsplit(".", 1)[-1]
    return text


async def member_status(client, chat_id: int, user_id: int) -> tuple[str, str | None]:
    """-> ('member'|'administrator'|'creator'|'left'|'kicked'|'not_member'|'error', detail)."""
    try:
        member = await client.get_chat_member(int(chat_id), int(user_id))
    except Exception as exc:  # noqa: BLE001
        low = str(exc).lower()
        if any(k in low for k in ("not_participant", "not a participant", "user_not_participant",
                                  "participant", "not a member", "user not found")):
            return "not_member", None
        log.warning("force-sub check failed for %s on %s: %s", user_id, chat_id, exc)
        return "error", str(exc)
    return _status_value(getattr(member, "status", None)), None


async def is_subscribed(client, user_id: int) -> bool:
    """True when the user may use the bot (not locked out on check errors)."""
    try:
        rows = await channels()
    except Exception:  # noqa: BLE001
        rows = []
    if not rows:
        return True
    if config.OWNER_ID and int(user_id) == int(config.OWNER_ID):
        return True
    for ch in rows:
        cid = int(ch["chat_id"])
        status, _ = await member_status(client, cid, user_id)
        if status in ("member", "administrator", "creator", "owner"):
            continue
        if status == "not_member":
            if str(ch.get("mode") or "off") == "on" and await db.has_fsub_request(cid, user_id):
                continue
            return False
        # status == "error": stay lenient, never lock everybody out on a transient error
        continue
    return True
