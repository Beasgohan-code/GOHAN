"""Shared checks for handlers: banned, admin, force-sub, user upsert."""

from __future__ import annotations

import logging

import config
from autoanime import db as db_module
from autoanime.ui import cards
from autoanime.ui.keys import btn, kb, PRIMARY
from autoanime.ui.send import send_card
from autoanime.utils import fsub

log = logging.getLogger("autoanime.handlers")
db = db_module.db


async def upsert_user(message_or_cb) -> int:
    user = getattr(message_or_cb, "from_user", None)
    if not user:
        return 0
    try:
        await db.add_user(user.id, user.username, user.first_name)
    except Exception:
        pass
    return user.id


async def is_admin(user_id: int) -> bool:
    if config.is_admin(user_id):
        return True
    try:
        return user_id in await db.list_admins()
    except Exception:
        return False


async def gate(client, message) -> bool:
    """Return True when the user may continue (not banned, subscribed)."""
    user_id = await upsert_user(message)
    chat_id = message.chat.id
    if await db.is_banned(user_id):
        await send_card(client, chat_id, cards.banned_card())
        return False
    if config.ALLOWED_USERS and user_id not in config.ALLOWED_USERS and not await is_admin(user_id):
        await send_card(client, chat_id, cards.simple_card(
            "🔒 Private bot", "This bot is limited to allowed users."))
        return False
    if not await fsub.is_subscribed(client, user_id):
        links = await fsub.links()
        await send_card(client, chat_id, cards.fsub_card(links), cards.fsub_buttons(links))
        return False
    return True


async def gate_callback(client, callback) -> bool:
    user_id = await upsert_user(callback)
    if await db.is_banned(user_id):
        try:
            await callback.answer("You are banned from this bot.", show_alert=True)
        except Exception:
            pass
        return False
    if config.ALLOWED_USERS and user_id not in config.ALLOWED_USERS and not await is_admin(user_id):
        try:
            await callback.answer("This bot is limited to allowed users.", show_alert=True)
        except Exception:
            pass
        return False
    if not await fsub.is_subscribed(client, user_id):
        try:
            await callback.answer("Please join the channel first.", show_alert=True)
        except Exception:
            pass
        msg = getattr(callback, "message", None)
        if msg is not None:
            links = await fsub.links()
            await send_card(client, msg.chat.id, cards.fsub_card(links), cards.fsub_buttons(links))
        return False
    return True


def parse_user_list(text: str) -> list[int]:
    import re
    return [int(x) for x in re.findall(r"-?\d+", text or "")]
