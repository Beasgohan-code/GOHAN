"""Admin + user settings handlers."""

from __future__ import annotations

import asyncio
import logging
import os
import shutil
import sys
import time
from pathlib import Path

import richgram

import config
from autoanime import db as db_module
from autoanime.handlers.common import gate, gate_callback, is_admin, parse_user_list, upsert_user
from autoanime.handlers.state import PENDING, START_TIME
from autoanime.services import anime_search, manga as manga_service, tube as tube_service, user_session
from autoanime.services.encoder import active_qualities, get_profile
from autoanime.services.jobs import manager
from autoanime.services.tracker import tracker
from autoanime.ui import cards
from autoanime.ui.keys import btn, kb, PRIMARY, SUCCESS, DANGER
from autoanime.ui.send import answer_cb, edit_card, send_card
from autoanime.utils import fsub
from autoanime.utils.formatting import escape, human_size, human_time

log = logging.getLogger("autoanime.admin")
db = db_module.db
_BROADCAST_STOP: set[int] = set()


def log_path() -> Path:
    return Path(config.LOG_FILE) if config.LOG_FILE else Path(config.DATA_DIR) / "AutoAnimeBot.log"


async def send_log_file(client, chat_id: int) -> bool:
    """Send the rotating log file (or its tail) to an admin chat."""
    path = log_path()
    if not path.exists():
        await send_card(client, chat_id, cards.simple_card(
            "🧾 Log file", "No log file yet. It is created on the first log line at "
                           f"<code>{escape(str(path))}</code>."))
        return False
    try:
        if path.stat().st_size > 40 * 1024 * 1024:
            tail = "\n".join(path.read_text(errors="replace").splitlines()[-300:])
            await send_card(client, chat_id, cards.shell(
                "🧾 Log tail", f"<pre>{escape(tail[-3500:])}</pre>"))
        else:
            await client.send_document(chat_id, str(path), caption=f"🧾 {path.name}",
                                       file_name=path.name)
        return True
    except Exception as exc:  # noqa: BLE001
        log.warning("send_log_file failed: %s", exc)
        await send_card(client, chat_id, cards.simple_card(
            "❌ Could not send the log", escape(str(exc)[:180])))
        return False


# ---------------------------------------------------------------------------
# admin settings card
# ---------------------------------------------------------------------------
async def _manage_card():
    s = await db.all_settings()
    auto_upload = s.get("auto_upload", "1" if config.TRACKER_ENABLED else "0")
    track_all = s.get("track_all", "1" if config.TRACK_ALL else "0")
    auto_delete = s.get("auto_delete", str(config.AUTO_DELETE_SECS))
    default_q = s.get("default_quality", config.DEFAULT_QUALITY)
    def _flag(key: str, attr: str) -> str:
        val = s.get(key)
        if val is None:
            val = "1" if getattr(config, attr) else "0"
        return "✅ ON" if val == "1" else "❌ OFF"

    pairs = [
        ("🚀 Auto upload (tracker)", "✅ ON" if auto_upload == "1" else "❌ OFF"),
        ("📡 Track all feed items", "✅ ON" if track_all == "1" else "❌ OFF"),
        ("🗑️ Auto-delete PM card", f"{auto_delete}s" if str(auto_delete) != "0" else "OFF"),
        ("🎚️ Default quality", escape(default_q)),
        ("📤 Button upload", "✅ ON" if config.BUTTON_UPLOAD else "❌ OFF"),
        ("🧩 Encode", _flag("encode", "ENCODE_ENABLED")),
        ("📁 Original upload (OG)", _flag("og_upload", "OG_UPLOAD")),
        ("📺 Samples & screenshots", _flag("ss_upload", "SS_UPLOAD")),
        ("📝 Log on main channel", _flag("log_on_main", "LOG_ON_MAIN")),
        ("🎞️ Qualities", escape(", ".join(config.QUALITIES))),
        ("📢 Main channel", str(config.MAIN_CHANNEL or "—")),
        ("🗂️ Backup channel", str(config.BACKUP_CHANNEL or "—")),
        ("📝 Log channel", str(config.LOG_CHANNEL or "—")),
        ("👤 User session", user_session.status()),
        ("🗂️ Anime channels (needs session)", _flag("separate_upload", "SEPARATE_CHANNEL_UPLOAD")),
        ("🗺️ Mapping mode", "✅ ON (batch)" if _flag("mapping_mode", "MAPPING_BATCH_MODE") == "✅ ON" else "❌ OFF (single)"),
        ("📡 Force-sub channels", str(len(await db.list_fsub_channels()))),
        ("🗺️ Mapped channels", str(len({m["chat_id"] for m in await db.list_mappings()}))),
        ("🎨 Your poster channels", str(len(await db.list_user_channels(config.OWNER_ID))) if config.OWNER_ID else "—"),
        ("📡 Last tracker poll", escape(tracker.last_check)),
    ]
    return cards.settings_card("⚙️ Admin settings", pairs, note="Changes apply immediately.")


def _manage_buttons():
    return kb(
        [btn("🚀 Auto Upload", "adm:toggle:auto_upload", style=SUCCESS),
         btn("📡 Track All", "adm:toggle:track_all", style=PRIMARY)],
        [btn("🗑️ Auto-Delete", "adm:cycle:auto_delete", style=PRIMARY),
         btn("🎚️ Quality", "adm:cycle:default_quality", style=PRIMARY)],
        [btn("🧩 Encode", "adm:toggle:encode", style=PRIMARY),
         btn("📁 OG Upload", "adm:toggle:og_upload", style=PRIMARY)],
        [btn("📺 Samples", "adm:toggle:ss_upload", style=PRIMARY),
         btn("📝 Log on main", "adm:toggle:log_on_main", style=PRIMARY)],
        [btn("📡 Force-Sub", "adm:fsub", style=PRIMARY, raw=True),
         btn("🗺️ Mappings", "adm:maps", style=PRIMARY, raw=True),
         btn("📺 Anime channels", "adm:toggle:separate_upload", style=PRIMARY, raw=True)],
        [btn("🔁 Mapping mode", "adm:toggle:mapping_mode", style=PRIMARY, raw=True),
         btn("🔄 Check feeds now", "adm:trackcheck", style=SUCCESS, raw=True)],
        [btn("🚀 Engines", "adm:engines", style=PRIMARY, raw=True),
         btn("🧾 Log file", "adm:logs", style=PRIMARY, raw=True),
         btn("❌ Close", "home", style=DANGER)],
    )


_TOGGLE_FLAGS = {
    "auto_upload": "TRACKER_ENABLED",
    "track_all": "TRACK_ALL",
    "encode": "ENCODE_ENABLED",
    "og_upload": "OG_UPLOAD",
    "ss_upload": "SS_UPLOAD",
    "log_on_main": "LOG_ON_MAIN",
    "separate_upload": "SEPARATE_CHANNEL_UPLOAD",
    "mapping_mode": "MAPPING_BATCH_MODE",
}


async def _require_admin(client, message) -> bool:
    if not await gate(client, message):
        return False
    if not await is_admin(message.from_user.id):
        await send_card(client, message.chat.id,
                        cards.simple_card("🚫 Admins only", "You do not have permission for this command."),
                        reply_to=message.id)
        return False
    return True


async def manage_cmd(client, message) -> None:
    if not await _require_admin(client, message):
        return
    await send_card(client, message.chat.id, await _manage_card(), _manage_buttons(), reply_to=message.id)


async def cb_admin(client, cb, action: str, key: str = "") -> None:
    if not await gate_callback(client, cb):
        return
    if not await is_admin(cb.from_user.id):
        await answer_cb(cb, "Admins only.", alert=True)
        return

    if action == "fsub":
        from autoanime.handlers import channels as channel_handlers
        await channel_handlers.fsub_panel(client, cb)
        return
    if action == "maps":
        from autoanime.handlers import channels as channel_handlers
        await channel_handlers.mapped_panel(client, cb)
        return
    if action == "logs":
        await answer_cb(cb, "📄 Sending the log file…")
        await send_log_file(client, cb.message.chat.id)
        return
    if action == "engines":
        html, markup = _engines_view()
        await edit_card(client, cb.message.chat.id, cb.message.id, html, markup)
        await answer_cb(cb)
        return
    if action == "open":
        await answer_cb(cb)
    elif action == "enginetest":
        await answer_cb(cb, "🧪 Testing engines on a small file…")
        from autoanime.services import engines as engine_layer
        tmp = Path(config.DOWNLOAD_DIR) / "engine_test"
        try:
            res = await asyncio.to_thread(
                engine_layer.download, "https://raw.githubusercontent.com/git/git/master/README.md",
                tmp, "engine_test.txt", kind="direct", label="engine self-test",
            )
            msg = f"✅ Engine {res['engine']} downloaded {res.get('bytes', 0)} bytes"
        except Exception as exc:  # noqa: BLE001
            msg = f"❌ All engines failed: {str(exc)[:160]}"
        html, markup = _engines_view()
        await edit_card(client, cb.message.chat.id, cb.message.id, html, markup)
        await answer_cb(cb, msg[:190], alert="❌" in msg)
        return
    elif action == "toggle" and key in _TOGGLE_FLAGS:
        attr = _TOGGLE_FLAGS[key]
        current = await db.get_setting(key, "1" if getattr(config, attr, False) else "0")
        new = "0" if current == "1" else "1"
        if key == "separate_upload" and new == "1" and not user_session.configured():
            await answer_cb(cb, user_session.missing_message(), alert=True)
            return
        await db.set_setting(key, new)
        setattr(config, attr, new == "1")  # apply immediately (no restart)
        await answer_cb(cb, f"{key.replace('_', ' ').title()}: {'ON' if new == '1' else 'OFF'}")
    elif action == "cycle" and key == "auto_delete":
        current = await db.get_setting("auto_delete", str(config.AUTO_DELETE_SECS))
        cycle = ["0", "30", "60", "300", "600"]
        try:
            new = cycle[(cycle.index(str(current)) + 1) % len(cycle)]
        except ValueError:
            new = "0"
        await db.set_setting("auto_delete", new)
        await answer_cb(cb, f"Auto-delete: {new}s" if new != "0" else "Auto-delete: OFF")
    elif action == "cycle" and key == "default_quality":
        keys = [p.key for p in active_qualities()]
        current = await db.get_setting("default_quality", config.DEFAULT_QUALITY)
        try:
            new = keys[(keys.index(get_profile(current).key) + 1) % len(keys)]
        except ValueError:
            new = keys[0]
        await db.set_setting("default_quality", new)
        await answer_cb(cb, f"Default quality: {new}")
    elif action == "trackcheck":
        try:
            queued = await tracker.check_once()
            await answer_cb(cb, f"Feed check done — {queued} new episode(s) queued.")
        except Exception as exc:  # noqa: BLE001
            await answer_cb(cb, f"Tracker error: {exc}"[:180], alert=True)
            return
    else:
        await answer_cb(cb)

    await edit_card(client, cb.message.chat.id, cb.message.id, await _manage_card(), _manage_buttons())


async def autodel_cmd(client, message) -> None:
    if not await _require_admin(client, message):
        return
    parts = (message.text or "").split(None, 1)
    try:
        secs = max(0, int(parts[1].strip())) if len(parts) > 1 else None
    except ValueError:
        secs = None
    if secs is None:
        current = await db.get_setting("auto_delete", str(config.AUTO_DELETE_SECS))
        await send_card(client, message.chat.id,
                        cards.simple_card("🗑️ Auto-delete", f"Current: <code>{escape(current)}s</code>"),
                        reply_to=message.id)
        return
    await db.set_setting("auto_delete", str(secs))
    await send_card(client, message.chat.id,
                    cards.simple_card("✅ Auto-delete saved",
                                      f"PM episode cards will be deleted after <code>{secs}s</code>." if secs else "Auto-delete is OFF."),
                    reply_to=message.id)


# ---------------------------------------------------------------------------
# user commands
# ---------------------------------------------------------------------------
async def settings_cmd(client, message) -> None:
    if not await gate(client, message):
        return
    uid = message.from_user.id
    fmt = await db.get_user_setting(uid, "manga_fmt", "pdf") or "pdf"
    await send_card(
        client, message.chat.id,
        cards.settings_card("⚙️ Your settings", [
            ("🗂️ Manhua format", escape(fmt.upper())),
            ("🎬 Anime search", "Plain text in private chat"),
            ("📥 Files", "Quality buttons arrive in private chat"),
        ], note="Tap a format button to change it."),
        kb([btn("📄 PDF", "fmt:pdf", style=SUCCESS), btn("🗜️ CBZ", "fmt:cbz", style=SUCCESS)],
           [btn("🏠 Home", "home", style=PRIMARY)]),
        reply_to=message.id,
    )


async def settings_callback(client, cb) -> None:
    uid = cb.from_user.id
    fmt = await db.get_user_setting(uid, "manga_fmt", "pdf") or "pdf"
    await edit_card(
        client, cb.message.chat.id, cb.message.id,
        cards.settings_card("⚙️ Your settings", [
            ("🗂️ Manhua format", escape(fmt.upper())),
            ("🎬 Anime search", "Plain text in private chat"),
            ("📥 Files", "Quality buttons arrive in private chat"),
        ], note="Tap a format button to change it."),
        kb([btn("📄 PDF", "fmt:pdf", style=SUCCESS), btn("🗜️ CBZ", "fmt:cbz", style=SUCCESS)],
           [btn("🏠 Home", "home", style=PRIMARY)]),
    )
    await answer_cb(cb)


async def cb_format(client, cb, fmt: str) -> None:
    if fmt not in ("pdf", "cbz"):
        await answer_cb(cb, "Unknown format.", alert=True)
        return
    await db.set_user_setting(cb.from_user.id, "manga_fmt", fmt)
    await answer_cb(cb, f"Format saved: {fmt.upper()}")
    await settings_callback(client, cb)


async def admins_cmd(client, message) -> None:
    if not await gate(client, message):
        return
    admins = set(await db.list_admins()) | set(config.ADMINS) | ({config.OWNER_ID} if config.OWNER_ID else set())
    lines = richgram.rich_list([f"<code>{uid}</code>" + (" 👑" if uid == config.OWNER_ID else "") for uid in sorted(admins)])
    await send_card(client, message.chat.id,
                    cards.shell("👮 Admins", lines),
                    kb([btn("🏠 Home", "home", style=PRIMARY)]), reply_to=message.id)


async def users_cmd(client, message) -> None:
    if not await _require_admin(client, message):
        return
    count = await db.count_users()
    await send_card(client, message.chat.id,
                    cards.stats_card([("👥 Total users", str(count))]),
                    reply_to=message.id)


async def stats_cmd(client, message) -> None:
    if not await _require_admin(client, message):
        return
    try:
        usage = shutil.disk_usage(config.DATA_DIR)
        disk = f"{human_size(usage.used)} / {human_size(usage.total)} used"
    except Exception:  # noqa: BLE001
        disk = "—"
    try:
        db_size = human_size(config.DB_PATH.stat().st_size) if config.DB_PATH.exists() else "—"
    except Exception:  # noqa: BLE001
        db_size = "—"
    admins = set(await db.list_admins()) | set(config.ADMINS) | ({config.OWNER_ID} if config.OWNER_ID else set())
    rows = [
        ("👥 Users", str(await db.count_users())),
        ("👮 Admins", str(len(admins))),
        ("📋 Queue / active", f"{manager.queue_size()} / {len(manager.active)}"),
        ("✅ Jobs done", str(manager.stats["done"])),
        ("❌ Jobs failed", str(manager.stats["failed"])),
        ("⏱️ Uptime", human_time(time.time() - START_TIME)),
        ("🎞️ Qualities", escape(", ".join(config.QUALITIES))),
        ("🎬 Anime sources", str(len(anime_search.available_anime_sources()))),
        ("📚 Manga sources", str(len(manga_service.list_manga_sources(include_adult=config.MANGA_ADULT_SOURCES)))),
        ("🔞 Tube sources", str(len(tube_service.list_tube_sources())) if config.TUBE_ENABLED else "OFF"),
        ("📡 Force-sub channels", str(len(await db.list_fsub_channels()))),
        ("🗺️ Mapped channels", str(len({m["chat_id"] for m in await db.list_mappings()}))),
        ("👤 User session", user_session.status()),
        ("💾 Database", f"{escape(str(config.DB_PATH))} ({db_size})"),
        ("💽 Disk", disk),
        ("📡 Tracker", "ON" if config.TRACKER_ENABLED else "OFF"),
    ]
    await send_card(client, message.chat.id, cards.stats_card(rows),
                    kb([btn("⚙️ Manage", "adm:open", style=PRIMARY, raw=True),
                        btn("🧾 Log file", "adm:logs", style=PRIMARY, raw=True),
                        btn("🏠 Home", "home", style=DANGER)]),
                    reply_to=message.id)


async def broadcast_cmd(client, message) -> None:
    if not await _require_admin(client, message):
        return
    if message.from_user.id != config.OWNER_ID:
        await send_card(client, message.chat.id, cards.simple_card("🚫 Owner only", "Only the owner can broadcast."))
        return
    PENDING[message.from_user.id] = {"mode": "broadcast"}
    _BROADCAST_STOP.discard(message.from_user.id)
    await send_card(client, message.chat.id,
                    cards.prompt_card("📢 Broadcast", "Send the message (text, photo, video or document) you want "
                                      "to send to <b>every user</b>. Send /cancel to stop a running broadcast."),
                    reply_to=message.id)


async def finish_broadcast(client, message, text: str) -> None:
    if message.from_user.id != config.OWNER_ID:
        return
    user_ids = await db.all_user_ids()
    sent = failed = 0
    uid_from = message.from_user.id
    status = await send_card(client, message.chat.id,
                             cards.simple_card("📢 Broadcasting", f"Sending to <b>{len(user_ids)}</b> users…<br/>"
                                               "Send /cancel to stop."))
    is_media = any(getattr(message, k, None) for k in ("photo", "video", "document", "animation"))
    stopped = False
    for uid in user_ids:
        if uid_from in _BROADCAST_STOP:
            stopped = True
            break
        try:
            if is_media:
                await client.copy_message(uid, message.chat.id, message.id)
            else:
                await client.send_message(uid, text)
            sent += 1
        except Exception:  # noqa: BLE001
            failed += 1
        await asyncio.sleep(0.05)
    _BROADCAST_STOP.discard(uid_from)
    rows = [("📢 Sent", str(sent)), ("❌ Failed", str(failed))]
    if stopped:
        rows.append(("⏹️ Stopped", "cancelled by admin"))
    await edit_card(client, message.chat.id, status.id, cards.stats_card(rows))


async def cancel_cmd(client, message) -> None:
    """Cancel a pending prompt or a running broadcast."""
    if not await gate(client, message):
        return
    uid = message.from_user.id
    PENDING.pop(uid, None)
    _BROADCAST_STOP.add(uid)
    await send_card(client, message.chat.id, cards.simple_card(
        "⏹️ Cancelled", "Pending input cleared. A running broadcast stops after the current user."),
        reply_to=message.id)


async def addadmin_cmd(client, message) -> None:
    if not await _require_admin(client, message):
        return
    if message.from_user.id != config.OWNER_ID:
        await send_card(client, message.chat.id, cards.simple_card("🚫 Owner only", "Only the owner can add admins."))
        return
    ids = parse_user_list((message.text or "")[len("/addadmin"):])
    if not ids:
        await send_card(client, message.chat.id, cards.simple_card("👮 Add admin", "Use <code>/addadmin &lt;user_id&gt;</code>."))
        return
    for uid in ids:
        await db.ensure_user_row(uid)
        await db.add_admin(uid)
    await send_card(client, message.chat.id,
                    cards.simple_card("✅ Admin added", f"Added: <code>{', '.join(map(str, ids))}</code>"))


async def rmadmin_cmd(client, message) -> None:
    if not await _require_admin(client, message):
        return
    if message.from_user.id != config.OWNER_ID:
        await send_card(client, message.chat.id, cards.simple_card("🚫 Owner only", "Only the owner can remove admins."))
        return
    ids = parse_user_list((message.text or "")[len("/rmadmin"):])
    if not ids:
        await send_card(client, message.chat.id, cards.simple_card("👮 Remove admin", "Use <code>/rmadmin &lt;user_id&gt;</code>."))
        return
    for uid in ids:
        await db.remove_admin(uid)
    await send_card(client, message.chat.id,
                    cards.simple_card("✅ Admin removed", f"Removed: <code>{', '.join(map(str, ids))}</code>"))


async def ban_cmd(client, message) -> None:
    if not await _require_admin(client, message):
        return
    ids = parse_user_list((message.text or "")[len("/ban"):])
    if not ids:
        await send_card(client, message.chat.id, cards.simple_card("🚫 Ban", "Use <code>/ban &lt;user_id&gt;</code>."))
        return
    done = []
    for uid in ids:
        if uid == config.OWNER_ID or await is_admin(uid):
            continue
        await db.ensure_user_row(uid)
        await db.set_banned(uid, True)
        done.append(uid)
    await send_card(client, message.chat.id,
                    cards.simple_card("🚫 Banned", f"Banned: <code>{', '.join(map(str, done)) or '—'}</code> (admins are skipped)."))


async def unban_cmd(client, message) -> None:
    if not await _require_admin(client, message):
        return
    ids = parse_user_list((message.text or "")[len("/unban"):])
    if not ids:
        await send_card(client, message.chat.id, cards.simple_card("✅ Unban", "Use <code>/unban &lt;user_id&gt;</code>."))
        return
    for uid in ids:
        await db.ensure_user_row(uid)
        await db.set_banned(uid, False)
    await send_card(client, message.chat.id,
                    cards.simple_card("✅ Unbanned", f"Unbanned: <code>{', '.join(map(str, ids))}</code>"))


def _engines_view():
    from autoanime.services import engines as engine_layer
    avail = engine_layer.availability()
    order_note = ("Preferred order: " + config.DOWNLOAD_ENGINES) if config.DOWNLOAD_ENGINES else \
        "Order: automatic (FFmpeg for HLS, aria2 then curl_cffi/HTTP for direct files, yt-dlp for pages)."
    html = cards.engines_card(engine_layer.stats(), avail, order_note)
    markup = kb([
        btn("🔄 Refresh", "adm:engines", style=PRIMARY, raw=True),
        btn("🧪 Test engines", "adm:enginetest", style=SUCCESS, raw=True),
    ], [
        btn("◀ Manage", "adm:open", style=DANGER),
        btn("🏠 Home", "home", style=PRIMARY),
    ])
    return html, markup


async def engines_cmd(client, message) -> None:
    if not await _require_admin(client, message):
        return
    html, markup = _engines_view()
    await send_card(client, message.chat.id, html, markup, reply_to=message.id)


async def getlog_cmd(client, message) -> None:
    """/getlog — send the bot log file plus recent job/queue status (AutoAnimeBot)."""
    if not await _require_admin(client, message):
        return
    await send_log_file(client, message.chat.id)
    rows = [
        ("🧾 Log file", escape(str(log_path()))),
        ("📋 Queue / active", f"{manager.queue_size()} / {len(manager.active)}"),
        ("✅ Jobs done", str(manager.stats["done"])),
        ("❌ Jobs failed", str(manager.stats["failed"])),
        ("📝 Log channel", str(config.LOG_CHANNEL or "—")),
        ("📢 Main channel", str(config.MAIN_CHANNEL or "—")),
        ("📡 Last tracker poll", escape(tracker.last_check)),
    ]
    await send_card(client, message.chat.id, cards.stats_card(rows),
                    kb([btn("⚙️ Manage", "adm:open", style=PRIMARY, raw=True),
                        btn("🏠 Home", "home", style=DANGER)]),
                    reply_to=message.id)


async def restart_cmd(client, message) -> None:
    if not await _require_admin(client, message):
        return
    if message.from_user.id != config.OWNER_ID:
        await send_card(client, message.chat.id, cards.simple_card("🚫 Owner only", "Only the owner can restart the bot."))
        return
    await send_card(client, message.chat.id, cards.simple_card("♻️ Restarting", "The bot will be back in a few seconds."))
    await asyncio.sleep(1.5)
    try:
        os.execv(sys.executable, [sys.executable] + sys.argv)
    except Exception as exc:  # noqa: BLE001
        log.error("restart failed: %s", exc)
        sys.exit(1)
