"""Handler registration + plain-text router."""

from __future__ import annotations

import logging

from autoanime.handlers import admin, anime, callbacks, manga, ongoing, posters, start, tube
from autoanime.handlers.state import PENDING

log = logging.getLogger("autoanime.handlers")


def _command_map():
    return {
        "start": start.start_cmd,
        "help": start.help_cmd,
        "about": start.about_cmd,
        "ping": start.ping_cmd,
        "anime": anime.anime_cmd,
        "manga": manga.manga_cmd,
        "tube": tube.tube_cmd,
        "search": manga.search_cmd,
        "dl": manga.dl_cmd,
        "sources": manga.sources_cmd,
        "format": manga.format_cmd,
        "ongoing": ongoing.ongoing_cmd,
        "schedule": ongoing.ongoing_cmd,
        "track": ongoing.track_cmd,
        "untrack": ongoing.untrack_cmd,
        "tracks": ongoing.tracks_cmd,
        "poster": posters.poster_cmd,
        "styles": posters.styles_cmd,
        "manage": admin.manage_cmd,
        "settings": admin.settings_cmd,
        "admins": admin.admins_cmd,
        "users": admin.users_cmd,
        "stats": admin.stats_cmd,
        "broadcast": admin.broadcast_cmd,
        "addadmin": admin.addadmin_cmd,
        "rmadmin": admin.rmadmin_cmd,
        "add_admin": admin.addadmin_cmd,      # AniwatchTvdl alias
        "rm_admin": admin.rmadmin_cmd,          # AniwatchTvdl alias
        "getlog": admin.getlog_cmd,             # AutoAnimeBot admin panel
        "ban": admin.ban_cmd,
        "unban": admin.unban_cmd,
        "autodel": admin.autodel_cmd,
        "restart": admin.restart_cmd,
    }


async def _command_dispatcher(client, message) -> None:
    try:
        text = (message.text or "").strip()
        first = text.split(None, 1)[0] if text else ""
        cmd = first.lstrip("/").split("@")[0].lower()
        fn = _command_map().get(cmd)
        if fn is None:
            await start.help_cmd(client, message)
            return
        await fn(client, message)
    except Exception as exc:  # noqa: BLE001
        log.exception("command failed: %s", exc)


async def _text_router(client, message) -> None:
    try:
        text = (message.text or "").strip()
        if not text or text.startswith("/"):
            return
        user_id = message.from_user.id
        pending = PENDING.pop(user_id, None)
        if pending:
            mode = pending.get("mode")
            if mode == "manga":
                return await manga.search_and_show(client, message, text)
            if mode == "poster":
                return await posters.poster_search_and_show(client, message, text)
            if mode == "anime":
                return await anime.search_and_show(client, message, text)
            if mode == "tube":
                return await tube.search_and_show(client, message, text)
            if mode == "broadcast":
                return await admin.finish_broadcast(client, message, text)
        # default: anime search
        return await anime.search_and_show(client, message, text)
    except Exception as exc:  # noqa: BLE001
        log.exception("text handler failed: %s", exc)


def register(app) -> None:
    """Attach every handler to the wzgram client."""
    from wzgram import filters
    from wzgram.handlers import CallbackQueryHandler, MessageHandler

    cmd_names = list(_command_map().keys())
    app.add_handler(MessageHandler(_command_dispatcher, filters.command(cmd_names)))
    app.add_handler(MessageHandler(_text_router, filters.text & filters.private & ~filters.via_bot))
    app.add_handler(CallbackQueryHandler(callbacks.callback_router))
    log.info("handlers registered: %d commands + text + callbacks", len(cmd_names))
