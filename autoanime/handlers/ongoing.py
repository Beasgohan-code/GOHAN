"""Ongoing schedule (/ongoing, /schedule) and tracked titles (/track, /untrack, /tracks)."""

from __future__ import annotations

import asyncio

import config
from autoanime import db as db_module
from autoanime.handlers.common import gate
from autoanime.services import anilist
from autoanime.ui import cards
from autoanime.ui.keys import btn, kb, PRIMARY, SUCCESS, DANGER
from autoanime.ui.send import answer_cb, edit_card, send_card
from autoanime.services.tracker import tracker
from autoanime.utils.formatting import escape

db = db_module.db


def _schedule_buttons(offset: int):
    return kb(
        [btn("◀ Previous day", f"schedule:{offset - 1}", style=PRIMARY),
         btn("Today", "schedule:0", style=SUCCESS)],
        [btn("Next day ▶", f"schedule:{offset + 1}", style=PRIMARY),
         btn("🏠 Home", "home", style=DANGER)],
    )


async def _schedule_card(offset: int) -> str:
    data = await anilist.airing_schedule(offset)
    items = [(it["time"], it["title"], it["episode"]) for it in data["items"]]
    return cards.schedule_card(data["label"], items)


async def ongoing_cmd(client, message) -> None:
    if not await gate(client, message):
        return
    html = await _schedule_card(0)
    await send_card(client, message.chat.id, html, _schedule_buttons(0), reply_to=message.id)


async def cb_schedule(client, cb, offset: str) -> None:
    off = max(-14, min(14, int(offset)))
    try:
        html = await _schedule_card(off)
    except Exception as exc:  # noqa: BLE001
        await answer_cb(cb, f"Schedule failed: {exc}"[:180], alert=True)
        return
    await edit_card(client, cb.message.chat.id, cb.message.id, html, _schedule_buttons(off))
    await answer_cb(cb)


async def track_cmd(client, message) -> None:
    if not await gate(client, message):
        return
    parts = (message.text or "").split(None, 1)
    if len(parts) < 2 or not parts[1].strip():
        tracks = await db.list_tracks()
        track_all = config.TRACK_ALL or (await db.get_setting("track_all", "0")) == "1"
        await send_card(client, message.chat.id, cards.tracker_card(tracks, track_all),
                        kb([btn("🏠 Home", "home", style=PRIMARY)]), reply_to=message.id)
        return
    title = parts[1].strip()
    await db.add_track(title, message.chat.id, message.from_user.id)
    tracks = await db.list_tracks()
    track_all = config.TRACK_ALL or (await db.get_setting("track_all", "0")) == "1"
    await send_card(
        client, message.chat.id,
        cards.settings_card("📡 Tracking added",
                            [("✅ Title", escape(title)), ("📡 Track all feed", "Yes" if track_all else "No")],
                            note="The tracker checks the RSS feeds every "
                                 f"{config.TRACKER_INTERVAL}s and auto-uploads new episodes."),
        kb([btn("🏠 Home", "home", style=PRIMARY)]), reply_to=message.id,
    )


async def untrack_cmd(client, message) -> None:
    if not await gate(client, message):
        return
    parts = (message.text or "").split(None, 1)
    if len(parts) < 2 or not parts[1].strip():
        await send_card(client, message.chat.id,
                        cards.simple_card("📡 Untrack", "Use <code>/untrack &lt;title&gt;</code>."),
                        reply_to=message.id)
        return
    title = parts[1].strip()
    await db.remove_track(title)
    tracks = await db.list_tracks()
    track_all = config.TRACK_ALL or (await db.get_setting("track_all", "0")) == "1"
    await send_card(client, message.chat.id,
                    cards.simple_card("✅ Removed", f"<b>{escape(title)}</b> is no longer tracked.")
                    + cards.tracker_card(tracks, track_all),
                    kb([btn("🏠 Home", "home", style=PRIMARY)]), reply_to=message.id)


async def tracks_cmd(client, message) -> None:
    if not await gate(client, message):
        return
    tracks = await db.list_tracks()
    track_all = config.TRACK_ALL or (await db.get_setting("track_all", "0")) == "1"
    await send_card(client, message.chat.id, cards.tracker_card(tracks, track_all),
                    kb([btn("🏠 Home", "home", style=PRIMARY)]), reply_to=message.id)
