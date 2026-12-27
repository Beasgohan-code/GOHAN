"""Central callback router for every inline button."""

from __future__ import annotations

import logging

from autoanime import db as db_module
from autoanime.handlers import admin, anime, channels, manga, ongoing, posters, start, tube
from autoanime.handlers.common import gate_callback
from autoanime.handlers.state import PENDING
from autoanime.services.jobs import send_stored_quality
from autoanime.ui import cards
from autoanime.ui.keys import btn, kb, DANGER
from autoanime.ui.send import answer_cb, edit_card
from autoanime.utils import fsub

log = logging.getLogger("autoanime.callbacks")
db = db_module.db

HINTS = {
    "anime": ("🔍 Search anime", "Send the <b>anime name</b> in this chat."),
    "manga": ("📚 Search manhua", "Send the <b>manhua / manga name</b> in this chat."),
    "tube": ("🔞 Tube search", "Send a <b>title</b> or a <b>video page URL</b> in this chat."),
    "poster": ("🎨 Poster maker", "Send the <b>anime name</b> for the poster."),
}


async def _hint(client, cb, mode: str) -> None:
    if not await gate_callback(client, cb):
        return
    PENDING[cb.from_user.id] = {"mode": mode}
    title, body = HINTS.get(mode, ("✏️ Input", "Send the text in this chat."))
    await edit_card(client, cb.message.chat.id, cb.message.id,
                    cards.prompt_card(title, body),
                    kb([btn("🏠 Home", "home", style=DANGER)]))
    await answer_cb(cb)


async def _fsub_check(client, cb) -> None:
    user_id = cb.from_user.id
    if await fsub.is_subscribed(client, user_id):
        await start.home_callback(client, cb)
        return
    # Join-request mode: a pending request counts once the user says they asked.
    recorded = 0
    for ch in await fsub.channels():
        cid = int(ch["chat_id"])
        if str(ch.get("mode") or "off") != "on":
            continue
        status, _ = await fsub.member_status(client, cid, user_id)
        if status == "not_member" and not await db.has_fsub_request(cid, user_id):
            await db.add_fsub_request(cid, user_id)
            recorded += 1
    if recorded and await fsub.is_subscribed(client, user_id):
        await start.home_callback(client, cb)
        return
    await answer_cb(cb, "You have not joined every channel yet.", alert=True)


async def _get_file(client, cb, data: str) -> None:
    if not await gate_callback(client, cb):
        return
    try:
        rest = data.split(":", 1)[1]
        ep_key, qidx_s = rest.rsplit(":", 1)
        qidx = int(qidx_s) if qidx_s.isdigit() else qidx_s  # "og" = original file
    except Exception:
        await answer_cb(cb, "Bad file button.", alert=True)
        return
    ok, msg = await send_stored_quality(client, cb, ep_key, qidx)
    if ok:
        await answer_cb(cb, f"📤 {msg}")
    else:
        await answer_cb(cb, msg, alert=True)


async def callback_router(client, callback) -> None:
    data = callback.data or ""
    if not data:
        await answer_cb(callback)
        return
    try:
        if data == "noop":
            await answer_cb(callback)
            return
        if data == "home":
            if not await gate_callback(client, callback):
                return
            await start.home_callback(client, callback)
            return
        if data == "help":
            if not await gate_callback(client, callback):
                return
            await start.help_callback(client, callback)
            return
        if data == "fsub:check":
            await _fsub_check(client, callback)
            return
        if data == "settings":
            if not await gate_callback(client, callback):
                return
            await admin.settings_callback(client, callback)
            return
        if data.startswith("fmt:"):
            if not await gate_callback(client, callback):
                return
            await admin.cb_format(client, callback, data.split(":", 1)[1])
            return
        if data.startswith("hint:"):
            await _hint(client, callback, data.split(":", 1)[1])
            return
        if data.startswith("get:"):
            await _get_file(client, callback, data)
            return
        if data == "sources":
            if not await gate_callback(client, callback):
                return
            await manga.sources_callback(client, callback)
            return

        # everything below needs a valid, subscribed user
        if not await gate_callback(client, callback):
            return
        parts = data.split(":")
        head = parts[0]

        if head == "as" and len(parts) >= 3:
            await anime.cb_search_page(client, callback, parts[1], parts[2])
        elif head == "ap" and len(parts) >= 3:
            await anime.cb_pick(client, callback, parts[1], parts[2])
        elif head == "ae" and len(parts) >= 3:
            if len(parts) >= 4:
                await anime.cb_episodes_page(client, callback, parts[1], parts[2], parts[3])
            else:
                await anime.cb_back_episodes(client, callback, parts[1], parts[2])
        elif head == "aq" and len(parts) >= 4:
            await anime.cb_episode_pick(client, callback, parts[1], parts[2], parts[3])
        elif head == "adl" and len(parts) >= 5:
            await anime.cb_download(client, callback, parts[1], parts[2], parts[3], parts[4])
        elif head == "ada" and len(parts) >= 4:
            await anime.cb_download_all(client, callback, parts[1], parts[2], parts[3])
        elif head == "ab" and len(parts) >= 3:
            await anime.cb_back_episodes(client, callback, parts[1], parts[2])
        # favorites
        elif head == "favs" and len(parts) >= 2:
            await anime.cb_fav_page(client, callback, parts[1])
        elif head == "favopen" and len(parts) >= 3:
            await anime.cb_fav_open(client, callback, parts[1], parts[2])
        elif head == "afav" and len(parts) >= 4:
            await anime.cb_favorite(client, callback, parts[1], parts[2], True,
                                    parts[3] if len(parts) > 3 else "1")
        elif head == "rfav" and len(parts) >= 3:
            await anime.cb_favorite(client, callback, parts[1], parts[2], False,
                                    parts[3] if len(parts) > 3 else "1")
        # anime ranges
        elif head == "arng" and len(parts) >= 3:
            await anime.cb_range_prompt(client, callback, parts[1], parts[2])
        elif head == "arq" and len(parts) >= 6:
            await anime.cb_range_toggle(client, callback, parts[1], parts[2], parts[3], parts[4], parts[5])
        elif head == "arr" and len(parts) >= 5:
            await anime.cb_range_start(client, callback, parts[1], parts[2], parts[3], parts[4])
        # manga
        elif head == "msearch" and len(parts) >= 3:
            await manga.cb_manga_page(client, callback, parts[1], parts[2])
        elif head == "mres" and len(parts) >= 3:
            await manga.cb_result(client, callback, parts[1], parts[2])
        elif head == "mch" and len(parts) >= 4:
            await manga.cb_chapters_page(client, callback, parts[1], parts[2], parts[3])
        elif head == "mdl" and len(parts) >= 4:
            await manga.cb_download_chapter(client, callback, parts[1], parts[2], parts[3])
        elif head == "mrng" and len(parts) >= 3:
            await manga.cb_chapter_range(client, callback, parts[1], parts[2])
        # tube
        elif head == "tsearch" and len(parts) >= 3:
            await tube.cb_search_page(client, callback, parts[1], parts[2])
        elif head == "tpick" and len(parts) >= 3:
            await tube.cb_pick(client, callback, parts[1], parts[2])
        elif head == "tb" and len(parts) >= 2:
            await tube.cb_back(client, callback, parts[1])
        elif head == "tq" and len(parts) >= 4:
            await tube.cb_download(client, callback, parts[1], parts[2], parts[3])
        elif head == "tqa" and len(parts) >= 3:
            await tube.cb_download_all(client, callback, parts[1], parts[2])
        # posters
        elif head == "ppick" and len(parts) >= 3:
            await posters.cb_post_pick(client, callback, parts[1], parts[2])
        elif head == "pstyle" and len(parts) >= 3:
            await posters.cb_poster_style(client, callback, parts[1], parts[2])
        elif head == "part" and len(parts) >= 2:
            await posters.cb_poster_art(client, callback, parts[1])
        elif head == "ppng" and len(parts) >= 2:
            await posters.cb_poster_png(client, callback, parts[1])
        # poster channels
        elif head == "pch":
            action = parts[1] if len(parts) > 1 else ""
            key = ":".join(parts[2:]) if len(parts) > 2 else ""
            await channels.cb_post(client, callback, action, key)
        # force-sub admin UI
        elif head == "fsub":
            action = parts[1] if len(parts) > 1 else ""
            key = parts[2] if len(parts) > 2 else ""
            await channels.fsub_callback(client, callback, action, key)
        elif head == "schedule" and len(parts) >= 2:
            await ongoing.cb_schedule(client, callback, parts[1])
        elif head == "ongoing":
            await ongoing.cb_schedule(client, callback, parts[1] if len(parts) > 1 else "0")
        elif head == "adm":
            action = parts[1] if len(parts) > 1 else ""
            key = parts[2] if len(parts) > 2 else ""
            await admin.cb_admin(client, callback, action, key)
        else:
            await answer_cb(callback, "This button is not active anymore.", alert=False)
    except Exception as exc:  # noqa: BLE001
        log.exception("callback error (%s): %s", data, exc)
        await answer_cb(callback, "Something went wrong. Try again.", alert=True)
