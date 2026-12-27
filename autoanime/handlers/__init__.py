"""Handler registration + plain-text router."""

from __future__ import annotations

import logging

from autoanime.handlers import admin, anime, callbacks, channels, manga, ongoing, payments, posters, start, tube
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
        "cancel": admin.cancel_cmd,
        "engines": admin.engines_cmd,
        "premium": payments.premium_cmd,
        # pass 4: channels, favorites, force-sub, poster channels
        "setmap": channels.setmap_cmd,
        "maplist": channels.maplist_cmd,
        "unmap": channels.unmap_cmd,
        "makechannel": channels.makechannel_cmd,
        "favorites": anime.favorites_cmd,
        "favs": anime.favorites_cmd,
        "fsub": channels.fsub_cmd,
        "fsubadd": channels.fsubadd_cmd,
        "fsubdel": channels.fsubdel_cmd,
        "fsubapprove": channels.fsubapprove_cmd,
        "addchnl": channels.addchnl_cmd,
        "mychnls": channels.mychnls_cmd,
        "removechnl": channels.removechnl_cmd,
        "brand": channels.brand_cmd,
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
            if mode == "range":
                return await anime.finish_range(client, message, text, pending)
            if mode == "manga_range":
                return await manga.finish_manga_range(client, message, text, pending)
            if mode == "brand":
                return await channels.finish_brand(client, message, text, pending)
            if mode == "post_text":
                return await channels.finish_post_text(client, message, text, pending)
            if mode == "post_buttons":
                return await channels.finish_post_buttons(client, message, text, pending)
            if mode == "fsub_add":
                return await channels.finish_fsub_add(client, message, text, pending)
            if mode == "fsub_link":
                return await channels.finish_fsub_link(client, message, text, pending)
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
    try:
        from wzgram.handlers import PreCheckoutQueryHandler
        app.add_handler(PreCheckoutQueryHandler(payments.pre_checkout_handler))
    except Exception as exc:  # noqa: BLE001
        log.debug("pre-checkout handler unavailable: %s", exc)
    app.add_handler(MessageHandler(payments.successful_payment_handler, filters.successful_payment))
    refunded_filter = filters.create(lambda _, __, m: bool(getattr(m, "refunded_payment", None)))
    app.add_handler(MessageHandler(payments.refunded_payment_handler, refunded_filter))
    # Join-request capture only when the client library exposes it (optional).
    try:
        import wzgram.handlers as wh
        jr = getattr(wh, "ChatJoinRequestHandler", None)
        if jr is not None:
            app.add_handler(jr(channels.on_join_request))
            log.info("join-request handler registered")
    except Exception as exc:  # noqa: BLE001
        log.debug("join-request handler unavailable: %s", exc)
    log.info("handlers registered: %d commands + text + callbacks", len(cmd_names))
