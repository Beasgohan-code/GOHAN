"""Basic commands: /start, /help, /about, /ping + home card."""

from __future__ import annotations

import time

import richgram

import config
from autoanime import db as db_module
from autoanime.handlers.common import gate, upsert_user
from autoanime.handlers.state import START_TIME
from autoanime.services import anime_search, tube as tube_service
from autoanime.services.downloader import copy_stored_file
from autoanime.services.manga import list_manga_sources
from autoanime.ui import cards
from autoanime.ui.templates import decode_deeplink
from autoanime.ui.keys import btn, kb, PRIMARY, SUCCESS, DANGER
from autoanime.ui.send import answer_cb, send_card, edit_card
db = db_module.db

HELP_COMMANDS = [
    ("start", "Home card and quick buttons"),
    ("help", "This command list"),
    ("anime <name>", "Search anime across every source"),
    ("manga <name>", "Search manhua / manga (PDF or CBZ)"),
    ("tube <name|url>", "Search tube sites or resolve a video URL (yt-dlp)"),
    ("dl <source> <id> [ch]", "Direct manhua chapter download"),
    ("sources", "List every loaded anime + manga source"),
    ("format pdf|cbz", "Pick your manhua file format"),
    ("poster <name>", "Make an AniList poster (14 styles)"),
    ("styles", "Preview all 14 poster styles"),
    ("ongoing", "Today's anime release schedule (IST)"),
    ("schedule", "Same as /ongoing"),
    ("track <title>", "Follow a title in the auto-upload tracker"),
    ("untrack <title>", "Stop following a title"),
    ("tracks", "List followed titles"),
    ("settings", "Your personal settings"),
    ("manage", "Admin settings panel"),
    ("admins", "List bot admins"),
    ("users", "User count (admin)"),
    ("stats", "Bot statistics (admin)"),
    ("broadcast", "Send a message to all users (owner)"),
    ("addadmin / rmadmin", "Add or remove an admin (owner)"),
    ("add_admin / rm_admin", "Aliases for addadmin / rmadmin (owner)"),
    ("ban / unban", "Block or unblock a user (admin)"),
    ("autodel <secs>", "Auto-delete the PM card after N seconds"),
    ("ping", "Check bot latency"),
    ("restart", "Restart the bot (owner)"),
    ("about", "About and credits"),
    ("engines", "Download engine health and fallback stats (admin)"),
    ("favorites", "Your saved anime (❤ on any episode list)"),
    ("cancel", "Cancel the current prompt or broadcast"),
    ("setmap <channel> <anime>", "Send an anime's episodes to its own channel (admin)"),
    ("maplist / unmap", "List or remove mapped channels (admin)"),
    ("makechannel <anime>", "Create an anime channel with the user session (admin)"),
    ("fsub", "Force-sub channel admin panel (admin)"),
    ("fsubadd / fsubdel <channel>", "Add or remove a force-sub channel (admin)"),
    ("addchnl / mychnls / removechnl", "Manage your poster channels"),
    ("brand <text>", "Set the brand text drawn on your posters"),
]


async def _home_stats() -> dict:
    try:
        users = await db.count_users()
    except Exception:
        users = 0
    return {
        "users": users,
        "anime_sources": len(anime_search.available_anime_sources()),
        "manga_sources": len(list_manga_sources()),
        "tube_sources": len(tube_service.list_tube_sources()) if config.TUBE_ENABLED else 0,
    }


async def deliver_deeplink(client, chat_id: int, payload: str) -> tuple[bool, str] | None:
    """Handle /start dl_<token> deep links (AniwatchTvdl channel buttons).

    Returns None when the payload is not a file link, else (ok, message).
    """
    payload = (payload or "").strip()
    if not payload.startswith("dl_"):
        return None
    decoded = decode_deeplink(payload[3:])
    if not decoded:
        return False, "This file link is not valid."
    ep_key, qkey = decoded
    rec = await db.get_file(ep_key, qkey)
    if not rec:
        return False, "This file is not available anymore."
    try:
        await copy_stored_file(client, chat_id, rec)
        return True, "File sent — check the message above."
    except Exception:  # noqa: BLE001
        return False, "Could not send the file. Start the bot in private chat first."


async def start_cmd(client, message) -> None:
    if not await gate(client, message):
        return
    parts = (message.text or "").split(None, 1)
    if len(parts) > 1 and parts[1].strip().startswith("dl_"):
        res = await deliver_deeplink(client, message.chat.id, parts[1].strip())
        if res is not None:
            ok, msg = res
            await send_card(client, message.chat.id,
                            cards.simple_card("📥 File link" if ok else "⚠️ File link", msg),
                            reply_to=message.id)
    user = message.from_user
    stats = await _home_stats()
    html = cards.home_card(config.BOT_NAME, user.first_name or "friend", stats)
    await send_card(client, message.chat.id, html, cards.home_buttons(), reply_to=message.id)


async def help_cmd(client, message) -> None:
    if not await gate(client, message):
        return
    await send_card(client, message.chat.id, cards.help_card(HELP_COMMANDS),
                    cards.help_buttons(), reply_to=message.id)


async def about_cmd(client, message) -> None:
    if not await gate(client, message):
        return
    body = (
        f"<p><b>{richgram.rich_esc(config.BOT_NAME)}</b> v{config.VERSION}</p>"
        + richgram.rich_kv_table([
            ("🎬 Anime engine", "AnimeDL multi-source providers"),
            ("📚 Manga engine", "Manhua-Bot scrapers + compat layer"),
            ("🔞 Tube engine", "yt-dlp + site scrapers (search → stream → 5 qualities)"),
            ("🎨 Posters", "Anime-Poster-Bot 14 styles"),
            ("📡 Auto upload", "AutoAnimeBot RSS tracker + button file store"),
            ("💎 Rich UI", "wzgram + richgram (Bot API 10.x)"),
            ("🧩 Encode", "FFmpeg · 5 qualities per episode"),
        ])
        + richgram.rich_details("🙏 Credits", richgram.rich_list([
            "kaif-00z/AutoAnimeBot — RSS auto-upload, button uploads, quality set",
            "abhinai2244/AniwatchTvdl — scrapers + UI ideas",
            "abhinai2244/Anime-Poster-Bot — 14 poster styles",
            "Beasgohan-code/Manhua-Bot — manhua scrapers",
            "Beasgohan-code/AnimeDL — anime multi-source engine",
        ]))
    )
    await send_card(
        client, message.chat.id,
        cards.shell("ℹ️ About", body, config.BOT_REPO),
        kb([btn("📢 Channel", url=config.MAIN_CHANNEL_URL, style=PRIMARY),
            btn("🏠 Home", "home", style=PRIMARY)]),
        reply_to=message.id,
    )


async def ping_cmd(client, message) -> None:
    from autoanime.utils.formatting import human_time
    t0 = time.perf_counter()
    msg = await send_card(client, message.chat.id,
                          cards.simple_card("🏓 Pong", "Measuring latency…"))
    ms = (time.perf_counter() - t0) * 1000
    await edit_card(
        client, message.chat.id, msg.id,
        cards.stats_card([
            ("🏓 Latency", f"{ms:.0f} ms"),
            ("⏱️ Uptime", human_time(time.time() - START_TIME)),
            ("🤖 Version", config.VERSION),
        ]),
    )


async def home_callback(client, cb) -> None:
    await upsert_user(cb)
    user = cb.from_user
    stats = await _home_stats()
    await edit_card(client, cb.message.chat.id, cb.message.id,
                    cards.home_card(config.BOT_NAME, user.first_name or "friend", stats),
                    cards.home_buttons())
    await answer_cb(cb)


async def help_callback(client, cb) -> None:
    await edit_card(client, cb.message.chat.id, cb.message.id,
                    cards.help_card(HELP_COMMANDS), cards.help_buttons())
    await answer_cb(cb)
