"""Channel features (pass 4): mapped anime channels, force-sub admin UI,
poster channels, brand, and the user-session /makechannel flow.

Callbacks: fsub:*, pch:*
Commands: /setmap /maplist /unmap /makechannel /fsub /fsubadd /fsubdel
          /fsubapprove /addchnl /mychnls /removechnl /brand
"""

from __future__ import annotations

import logging

import config
from autoanime import db as db_module
from autoanime.handlers.admin import _require_admin
from autoanime.handlers.common import gate, gate_callback, is_admin
from autoanime.handlers.state import LAST_POSTER, PENDING, POST_FLOW, POSTER_CACHE, new_token
from autoanime.services import user_session
from autoanime.services.channels import (
    ChannelError, bot_is_admin, buttons_markup, channel_link, parse_channel_ref,
    parse_post_buttons, resolve_channel,
)
from autoanime.ui import cards
from autoanime.ui.keys import btn, kb, DANGER, PRIMARY, SUCCESS
from autoanime.ui.send import answer_cb, edit_card, send_card
from autoanime.utils import fsub
from autoanime.utils.formatting import escape

log = logging.getLogger("autoanime.channels")
db = db_module.db


async def _brand(user_id: int) -> str:
    try:
        brand = await db.get_user_setting(user_id, "brand", "") or ""
    except Exception:  # noqa: BLE001
        brand = ""
    return brand or config.BRAND_NAME


def _cancel_row(extra: list | None = None):
    row = [btn("❌ Cancel", "pch:cancel", style=DANGER)]
    return kb(*([extra] if extra else []), row)


# ---------------------------------------------------------------------------
# mapped anime channels  (/setmap /maplist /unmap)
# ---------------------------------------------------------------------------
async def setmap_cmd(client, message) -> None:
    if not await _require_admin(client, message):
        return
    parts = (message.text or "").split(None, 2)
    if len(parts) < 3:
        await send_card(client, message.chat.id, cards.simple_card(
            "🗺️ Map a channel to an anime",
            "Use: <code>/setmap &lt;channel&gt; &lt;anime name&gt;</code><br/>"
            "The channel can be <code>@username</code>, <code>t.me/name</code> or "
            "<code>-100…</code>. Add me as an admin there first.<br/>"
            "Example: <code>/setmap @MyAnimeChannel Solo Leveling</code>",
        ), reply_to=message.id)
        return
    ref_raw, anime = parts[1].strip(), parts[2].strip()
    ref = parse_channel_ref(ref_raw)
    if ref is None:
        await send_card(client, message.chat.id, cards.simple_card(
            "❌ Bad channel", "Send one channel: <code>@username</code>, a link, or a numeric id."),
            reply_to=message.id)
        return
    try:
        info = await resolve_channel(client, ref)
    except ChannelError as exc:
        await send_card(client, message.chat.id, cards.simple_card("❌ Channel check failed", str(exc)),
                        reply_to=message.id)
        return
    await db.set_mapped_channel(anime, info["id"], title=info["title"], username=info["username"],
                                invite_link=info["invite_link"], added_by=message.from_user.id)
    link = channel_link(info) or "no public link yet"
    await send_card(client, message.chat.id, cards.simple_card(
        "✅ Channel mapped",
        f"<b>{escape(anime)}</b> → <b>{escape(info['title'])}</b> (<code>{info['id']}</code>)<br/>"
        f"Link: {escape(link)}<br/><br/>"
        "New episodes of this anime upload to that channel with quality buttons. "
        "The main channel gets a 📥 Download button that opens it.",
    ), kb([btn("🗺️ All mappings", "adm:maps", style=PRIMARY, raw=True),
           btn("🏠 Home", "home", style=DANGER)]), reply_to=message.id)


async def maplist_cmd(client, message) -> None:
    if not await _require_admin(client, message):
        return
    await send_card(client, message.chat.id, cards.mapped_card(await db.list_mappings()),
                    kb([btn("🏠 Home", "home", style=DANGER)]), reply_to=message.id)


async def unmap_cmd(client, message) -> None:
    if not await _require_admin(client, message):
        return
    arg = (message.text or "").split(None, 1)
    if len(arg) < 2 or not arg[1].strip():
        await send_card(client, message.chat.id, cards.simple_card(
            "🗺️ Remove a mapping", "Use <code>/unmap &lt;channel or anime name&gt;</code>."),
            reply_to=message.id)
        return
    target = arg[1].strip()
    removed = 0
    ref = parse_channel_ref(target)
    if isinstance(ref, int) and ref < 0:
        removed = await db.remove_mapping(chat_id=ref)
    else:
        low = target.lower().lstrip("@")
        rows = await db.list_mappings()
        for row in rows:
            if (row["anime_key"] == " ".join(target.lower().split())
                    or (row.get("username") or "").lower() == low
                    or (row.get("title") or "").lower() == low):
                removed += await db.remove_mapping(anime_key=row["anime_key"])
                if row.get("username", "").lower() == low or (row.get("title") or "").lower() == low:
                    removed += await db.remove_mapping(chat_id=int(row["chat_id"]))
                    break
    await send_card(client, message.chat.id, cards.simple_card(
        "✅ Mapping removed" if removed else "❔ Nothing removed",
        f"Removed <b>{removed}</b> mapping(s). Use /maplist to check.",
    ), kb([btn("🗺️ All mappings", "adm:maps", style=PRIMARY, raw=True),
           btn("🏠 Home", "home", style=DANGER)]), reply_to=message.id)


async def mapped_panel(client, cb) -> None:
    await edit_card(client, cb.message.chat.id, cb.message.id, cards.mapped_card(await db.list_mappings()),
                    kb([btn("◀ Manage", "adm:open", style=DANGER),
                        btn("🏠 Home", "home", style=PRIMARY)]))
    await answer_cb(cb)


# ---------------------------------------------------------------------------
# user-session anime channels  (/makechannel)
# ---------------------------------------------------------------------------
async def makechannel_cmd(client, message) -> None:
    if not await _require_admin(client, message):
        return
    parts = (message.text or "").split(None, 1)
    anime = parts[1].strip() if len(parts) > 1 else ""
    if not anime:
        await send_card(client, message.chat.id, cards.simple_card(
            "📺 Make a channel", "Use <code>/makechannel &lt;anime name&gt;</code>.<br/>"
            "The bot creates a channel with the user session, makes itself admin, exports an invite "
            "link, and maps the anime to it."), reply_to=message.id)
        return
    if not user_session.configured():
        await send_card(client, message.chat.id, cards.simple_card(
            "⚠️ User session needed",
            user_session.missing_message() + "<br/><br/>"
            "Without SESSION you can still map an existing channel: "
            "<code>/setmap @channel " + escape(anime) + "</code>",
        ), kb([btn("🏠 Home", "home", style=DANGER)]), reply_to=message.id)
        return
    try:
        info = await user_session.create_anime_channel(client, anime, added_by=message.from_user.id)
    except user_session.UserSessionError as exc:
        await send_card(client, message.chat.id, cards.simple_card("⚠️ User session problem", str(exc)),
                        kb([btn("🏠 Home", "home", style=DANGER)]), reply_to=message.id)
        return
    except Exception as exc:  # noqa: BLE001
        log.warning("makechannel failed: %s", exc)
        await send_card(client, message.chat.id, cards.simple_card(
            "❌ Could not create the channel", escape(str(exc)[:200])), reply_to=message.id)
        return
    await send_card(client, message.chat.id, cards.simple_card(
        "✅ Anime channel ready",
        f"<b>{escape(info['title'])}</b> (<code>{info['chat_id']}</code>)<br/>"
        f"Invite link: {escape(info.get('invite_link') or '—')}<br/><br/>"
        "The anime is mapped to this channel. Turn on <b>Separate channel upload</b> in /manage "
        "to auto-create channels for other anime too.",
    ), kb([btn("🗺️ All mappings", "adm:maps", style=PRIMARY, raw=True),
           btn("🏠 Home", "home", style=DANGER)]), reply_to=message.id)


# ---------------------------------------------------------------------------
# force-sub admin UI  (/fsub + callbacks + commands)
# ---------------------------------------------------------------------------
async def _fsub_status() -> list[tuple[str, str]]:
    rows = await db.list_fsub_channels()
    pending = 0
    for r in rows:
        pending += len(await db.list_fsub_requests(int(r["chat_id"])))
    return [
        ("✅ Active channels", str(sum(1 for r in rows if str(r.get("mode")) == "off") + 0)),
        ("⏳ Join-request mode", str(sum(1 for r in rows if str(r.get("mode")) == "on"))),
        ("📨 Recorded requests", str(pending)),
        ("🔑 Legacy env channel", str(config.FORCESUB_CHANNEL or "—")),
    ]


async def _fsub_markup():
    rows = await db.list_fsub_channels()
    out = []
    for ch in rows:
        cid = int(ch["chat_id"])
        mode = "request" if str(ch.get("mode")) == "on" else "join"
        out.append([btn(f"📡 {ch.get('title') or cid} — {mode}"[:48], f"fsub:toggle:{cid}", style=PRIMARY, raw=True)])
        out.append([
            btn("🔗 Set invite link", f"fsub:link:{cid}", style=PRIMARY, raw=True),
            btn("🗑 Remove", f"fsub:del:{cid}", style=DANGER, raw=True),
        ])
    out.append([btn("➕ Add channel", "fsub:add", style=SUCCESS, raw=True),
                btn("🔄 Refresh", "fsub:refresh", style=PRIMARY, raw=True)])
    out.append([btn("◀ Manage", "adm:open", style=DANGER),
                btn("🏠 Home", "home", style=PRIMARY)])
    return kb(*out)


async def fsub_panel(client, cb) -> None:
    text = cards.fsub_admin_card(await db.list_fsub_channels(), await _fsub_status())
    await edit_card(client, cb.message.chat.id, cb.message.id, text, await _fsub_markup())


async def fsub_callback(client, cb, action: str, key: str) -> None:
    if not await gate_callback(client, cb):
        return
    if not await is_admin(cb.from_user.id):
        await answer_cb(cb, "Admins only.", alert=True)
        return
    uid = cb.from_user.id
    if action == "add":
        PENDING[uid] = {"mode": "fsub_add"}
        await edit_card(client, cb.message.chat.id, cb.message.id, cards.prompt_card(
            "📡 Add force-sub channel",
            "Send the channel: <code>@username</code>, <code>t.me/name</code>, a private invite link "
            "or its numeric id. Add me as an admin there first."),
            _cancel_row())
        await answer_cb(cb)
    elif action == "link":
        try:
            cid = int(key)
        except ValueError:
            await answer_cb(cb, "Bad channel id.", alert=True)
            return
        PENDING[uid] = {"mode": "fsub_link", "chat_id": cid}
        await edit_card(client, cb.message.chat.id, cb.message.id, cards.prompt_card(
            "🔗 Invite link", "Send the public link for this channel (e.g. <code>https://t.me/+abc</code>)."),
            _cancel_row())
        await answer_cb(cb)
    elif action == "toggle":
        try:
            cid = int(key)
        except ValueError:
            await answer_cb(cb, "Bad channel id.", alert=True)
            return
        ch = await db.get_fsub_channel(cid)
        if not ch:
            await answer_cb(cb, "Channel not found.", alert=True)
            return
        new_mode = "off" if str(ch.get("mode")) == "on" else "on"
        await db.set_fsub_mode(cid, new_mode)
        await answer_cb(cb, "Join-request mode: ON" if new_mode == "on" else "Join channel mode: ON")
        await fsub_panel(client, cb)
        return
    elif action == "del":
        try:
            cid = int(key)
        except ValueError:
            await answer_cb(cb, "Bad channel id.", alert=True)
            return
        await db.remove_fsub_channel(cid)
        await answer_cb(cb, "Channel removed.")
        await fsub_panel(client, cb)
        return
    elif action == "refresh":
        await answer_cb(cb, "Refreshed.")
        await fsub_panel(client, cb)
        return
    else:
        await answer_cb(cb)


async def fsub_cmd(client, message) -> None:
    if not await _require_admin(client, message):
        return
    text = cards.fsub_admin_card(await db.list_fsub_channels(), await _fsub_status())
    await send_card(client, message.chat.id, text, await _fsub_markup(), reply_to=message.id)


async def _add_fsub_from_ref(client, message, ref, invite_link: str = "") -> bool:
    try:
        info = await resolve_channel(client, ref)
    except ChannelError as exc:
        await send_card(client, message.chat.id, cards.simple_card("❌ Channel check failed", str(exc)),
                        reply_to=message.id)
        return False
    if invite_link and not str(invite_link).startswith(("http://", "https://")):
        invite_link = ""
    await db.add_fsub_channel(info["id"], title=info["title"], username=info["username"],
                              invite_link=invite_link or info.get("invite_link", ""), mode="off")
    await send_card(client, message.chat.id, cards.simple_card(
        "✅ Force-sub channel added",
        f"<b>{escape(info['title'])}</b> (<code>{info['id']}</code>)<br/>"
        "New users must join it before using the bot. Open /fsub to switch it to join-request mode, "
        "change the invite link, or remove it."),
        await _fsub_markup(), reply_to=message.id)
    return True


async def fsubadd_cmd(client, message) -> None:
    if not await _require_admin(client, message):
        return
    parts = (message.text or "").split(None, 2)
    if len(parts) < 2:
        await send_card(client, message.chat.id, cards.simple_card(
            "📡 Add force-sub channel",
            "Use: <code>/fsubadd &lt;channel&gt; [invite link]</code><br/>"
            "Example: <code>/fsubadd @MyChannel https://t.me/+abc</code>"), reply_to=message.id)
        return
    ref = parse_channel_ref(parts[1])
    if ref is None:
        await send_card(client, message.chat.id, cards.simple_card("❌ Bad channel", "Send one @username, link or id."),
                        reply_to=message.id)
        return
    await _add_fsub_from_ref(client, message, ref, parts[2].strip() if len(parts) > 2 else "")


async def fsubdel_cmd(client, message) -> None:
    if not await _require_admin(client, message):
        return
    parts = (message.text or "").split(None, 1)
    if len(parts) < 2:
        await send_card(client, message.chat.id, cards.simple_card(
            "📡 Remove force-sub channel", "Use: <code>/fsubdel &lt;channel&gt;</code>"), reply_to=message.id)
        return
    raw = parts[1].strip()
    ref = parse_channel_ref(raw)
    removed = False
    if isinstance(ref, int):
        removed = await db.remove_fsub_channel(ref)
    else:
        for ch in await db.list_fsub_channels():
            names = {str(ch.get("username") or "").lower(), str(ch.get("title") or "").lower()}
            if (isinstance(ref, str) and ref.lower() in names) or str(ref).lower() in names:
                removed = await db.remove_fsub_channel(int(ch["chat_id"])) or removed
    await send_card(client, message.chat.id, cards.simple_card(
        "✅ Removed" if removed else "❔ Not found",
        "Channel removed from force-sub." if removed else "No force-sub channel matched that name.",
    ), reply_to=message.id)


async def fsubapprove_cmd(client, message) -> None:
    """Record / approve a pending join request: /fsubapprove <channel> <user_id>."""
    if not await _require_admin(client, message):
        return
    parts = (message.text or "").split()
    if len(parts) < 3:
        await send_card(client, message.chat.id, cards.simple_card(
            "✅ Approve join request",
            "Use: <code>/fsubapprove &lt;channel&gt; &lt;user_id&gt;</code><br/>"
            "The user counts as subscribed, and I try to approve the request in the channel."),
            reply_to=message.id)
        return
    ref = parse_channel_ref(parts[1])
    try:
        uid = int(parts[2])
    except ValueError:
        await send_card(client, message.chat.id, cards.simple_card("❌ Bad user id", "Use a numeric user id."),
                        reply_to=message.id)
        return
    cid = None
    if isinstance(ref, int):
        cid = ref
    elif ref is None:
        for ch in await db.list_fsub_channels():
            if (ch.get("username") or "").lower() == parts[1].lower().lstrip("@") or \
                    (ch.get("title") or "").lower() == parts[1].lower():
                cid = int(ch["chat_id"])
                break
    if cid is None:
        await send_card(client, message.chat.id, cards.simple_card(
            "❌ Channel not found", "Add it with /fsubadd first."), reply_to=message.id)
        return
    if await db.get_fsub_channel(cid) is None:
        await db.add_fsub_channel(cid, title=parts[1])
    await db.add_fsub_request(cid, uid)
    approved = False
    try:
        await client.approve_chat_join_request(cid, uid)
        approved = True
    except Exception:  # noqa: BLE001
        approved = False
    await send_card(client, message.chat.id, cards.simple_card(
        "✅ Request approved",
        f"User <code>{uid}</code> now passes the force-sub check for <code>{cid}</code>."
        + (" The join request was also approved in the channel." if approved
           else " Approve it in Telegram if it is still pending."),
    ), reply_to=message.id)


async def finish_fsub_add(client, message, text: str, pending: dict) -> None:
    if not await is_admin(message.from_user.id):
        return
    ref = parse_channel_ref(text)
    if ref is None and text.strip().startswith(("http://", "https://")) and "joinchat" not in text:
        ref = text.strip()  # public t.me link with extra path
    if ref is None and text.strip().startswith("https://t.me/+"):
        await send_card(client, message.chat.id, cards.simple_card(
            "❌ Invite link only", "I need the channel itself. Send <code>@username</code>, "
            "<code>t.me/name</code> or <code>-100…</code>, then set the invite link from /fsub."),
            reply_to=message.id)
        PENDING[message.from_user.id] = pending
        return
    if isinstance(ref, str) and ref.startswith("http"):
        ref = ref.rstrip("/").rsplit("/", 1)[-1]
    if not await _add_fsub_from_ref(client, message, ref):
        PENDING[message.from_user.id] = pending


async def finish_fsub_link(client, message, text: str, pending: dict) -> None:
    if not await is_admin(message.from_user.id):
        return
    cid = int(pending.get("chat_id") or 0)
    link = text.strip()
    if not link.startswith(("http://", "https://", "t.me/")):
        link = "https://" + link if "t.me/" in link else link
    if not link.startswith(("http://", "https://")):
        PENDING[message.from_user.id] = pending
        await send_card(client, message.chat.id, cards.simple_card(
            "❌ Bad link", "Send a link like <code>https://t.me/+abc</code> or <code>https://t.me/mychannel</code>."),
            reply_to=message.id)
        return
    await db.add_fsub_channel(cid, invite_link=link)
    await send_card(client, message.chat.id, cards.simple_card(
        "✅ Invite link saved", f"<code>{escape(link)}</code>"), await _fsub_markup(), reply_to=message.id)


# ---------------------------------------------------------------------------
# poster channels  (/addchnl /mychnls /removechnl /brand) + post flow
# ---------------------------------------------------------------------------
async def addchnl_cmd(client, message) -> None:
    if not await gate(client, message):
        return
    parts = (message.text or "").split(None, 1)
    if len(parts) < 2:
        await send_card(client, message.chat.id, cards.simple_card(
            "🗂️ Add a poster channel",
            "Use: <code>/addchnl &lt;@channel or link&gt;</code><br/>"
            "Add me as an admin in the channel first. Then you can post posters and cards there."),
            reply_to=message.id)
        return
    ref = parse_channel_ref(parts[1])
    if ref is None:
        await send_card(client, message.chat.id, cards.simple_card(
            "❌ Bad channel", "Send one channel: <code>@username</code>, a t.me link or <code>-100…</code>."),
            reply_to=message.id)
        return
    try:
        info = await resolve_channel(client, ref, user_id=message.from_user.id, require_user_admin=True)
    except ChannelError as exc:
        await send_card(client, message.chat.id, cards.simple_card("❌ Channel check failed", str(exc)),
                        reply_to=message.id)
        return
    await db.add_user_channel(message.from_user.id, info["id"], title=info["title"],
                              username=info["username"], invite_link=info["invite_link"])
    if not await db.get_user_setting(message.from_user.id, "brand", ""):
        await db.set_user_setting(message.from_user.id, "brand", (info["title"] or "")[:32])
    await send_card(client, message.chat.id, cards.simple_card(
        "✅ Channel added",
        f"<b>{escape(info['title'])}</b> (<code>{info['id']}</code>)<br/>"
        "Post posters and cards there from any poster card (📣 Post to Channel)."),
        kb([btn("🗂️ My channels", "pch:list", style=PRIMARY, raw=True),
            btn("🏠 Home", "home", style=DANGER)]), reply_to=message.id)


async def mychnls_cmd(client, message) -> None:
    if not await gate(client, message):
        return
    uid = message.from_user.id
    channels = await db.list_user_channels(uid)
    rows = [[btn(f"🗑 Remove {c.get('title') or c['chat_id']}"[:48], f"pch:rm:{c['chat_id']}", style=DANGER, raw=True)]
            for c in channels]
    rows.append([btn("📣 Post to channel", "pch:post", style=SUCCESS, raw=True),
                 btn("🎨 Change brand", "pch:brand", style=PRIMARY, raw=True)])
    rows.append([btn("🏠 Home", "home", style=DANGER)])
    await send_card(client, message.chat.id, cards.user_channels_card(channels, await _brand(uid)),
                    kb(*rows), reply_to=message.id)


async def removechnl_cmd(client, message) -> None:
    if not await gate(client, message):
        return
    parts = (message.text or "").split(None, 1)
    if len(parts) < 2:
        await send_card(client, message.chat.id, cards.simple_card(
            "🗑 Remove poster channel", "Use: <code>/removechnl &lt;@channel or id&gt;</code>"),
            reply_to=message.id)
        return
    raw = parts[1].strip().lower()
    ref = parse_channel_ref(parts[1])
    removed = False
    for ch in await db.list_user_channels(message.from_user.id):
        if (isinstance(ref, int) and int(ch["chat_id"]) == ref) \
                or raw.lstrip("@") in ((ch.get("username") or "").lower(), (ch.get("title") or "").lower(), str(ch["chat_id"])):
            removed = await db.remove_user_channel(message.from_user.id, int(ch["chat_id"])) or removed
    await send_card(client, message.chat.id, cards.simple_card(
        "✅ Channel removed" if removed else "❔ Not found",
        "It will no longer appear in your poster channels." if removed else "No channel matched that name."),
        reply_to=message.id)


async def brand_cmd(client, message) -> None:
    if not await gate(client, message):
        return
    uid = message.from_user.id
    parts = (message.text or "").split(None, 1)
    if len(parts) < 2 or not parts[1].strip():
        PENDING[uid] = {"mode": "brand"}
        await send_card(client, message.chat.id, cards.brand_card(await _brand(uid)),
                        kb([btn("🏠 Home", "home", style=DANGER)]), reply_to=message.id)
        return
    await _save_brand(client, message, parts[1].strip())


async def _save_brand(client, message_or_cb, text: str, *, edit: bool = False) -> None:
    uid = message_or_cb.from_user.id
    brand = " ".join(text.split())[:32]
    if not brand:
        PENDING[uid] = {"mode": "brand"}
        return
    await db.set_user_setting(uid, "brand", brand)
    html = cards.simple_card("✅ Brand saved",
                             f"Posters you make now show <b>{escape(brand)}</b>.")
    markup = kb([btn("🗂️ My channels", "pch:list", style=PRIMARY, raw=True),
                 btn("🏠 Home", "home", style=DANGER)])
    if edit:
        await edit_card(client, message_or_cb.message.chat.id, message_or_cb.message.id, html, markup)
    else:
        await send_card(client, message_or_cb.chat.id, html, markup, reply_to=getattr(message_or_cb, "id", None))


async def finish_brand(client, message, text: str, pending: dict) -> None:
    brand = " ".join((text or "").split())[:32]
    if not brand:
        PENDING[message.from_user.id] = pending
        return
    await _save_brand(client, message, brand)


async def _post_channels_panel(client, cb, token: str = "") -> None:
    uid = cb.from_user.id
    channels = await db.list_user_channels(uid)
    rows = [[btn(f"📣 {c.get('title') or c['chat_id']}"[:48], f"pch:pick:{c['chat_id']}:{token or '-'}", style=PRIMARY, raw=True)]
            for c in channels]
    if not channels:
        rows.append([btn("➕ How to add a channel", "pch:add", style=PRIMARY, raw=True)])
    rows.append([btn("❌ Close", "pch:cancel", style=DANGER)])
    await edit_card(client, cb.message.chat.id, cb.message.id,
                    cards.channel_pick_card(channels, has_poster=bool(token and LAST_POSTER.get(token))),
                    kb(*rows))


async def cb_post(client, cb, action: str, key: str) -> None:
    """Router for pch:* callbacks."""
    if not await gate_callback(client, cb):
        return
    uid = cb.from_user.id
    if action == "post":
        token = key or ""
        if token and not POSTER_CACHE.get(token):
            token = ""
        await _post_channels_panel(client, cb, token)
        await answer_cb(cb)
    elif action == "add":
        await answer_cb(cb, "Use /addchnl @channel — add me as an admin there first.", alert=True)
    elif action == "cancel":
        POST_FLOW.pop(uid, None)
        PENDING.pop(uid, None)
        await edit_card(client, cb.message.chat.id, cb.message.id,
                        cards.simple_card("📣 Post cancelled", "Nothing was sent."),
                        kb([btn("🏠 Home", "home", style=DANGER)]))
        await answer_cb(cb)
    elif action == "list":
        channels = await db.list_user_channels(uid)
        rows = [[btn(f"🗑 Remove {c.get('title') or c['chat_id']}"[:48], f"pch:rm:{c['chat_id']}", style=DANGER, raw=True)]
                for c in channels]
        rows.append([btn("📣 Post to channel", "pch:post", style=SUCCESS, raw=True),
                     btn("🎨 Change brand", "pch:brand", style=PRIMARY, raw=True)])
        rows.append([btn("🏠 Home", "home", style=DANGER)])
        await edit_card(client, cb.message.chat.id, cb.message.id,
                        cards.user_channels_card(channels, await _brand(uid)), kb(*rows))
        await answer_cb(cb)
    elif action == "rm":
        try:
            cid = int(key)
        except ValueError:
            await answer_cb(cb, "Bad channel id.", alert=True)
            return
        await db.remove_user_channel(uid, cid)
        await answer_cb(cb, "Channel removed.")
        channels = await db.list_user_channels(uid)
        rows = [[btn(f"🗑 Remove {c.get('title') or c['chat_id']}"[:48], f"pch:rm:{c['chat_id']}", style=DANGER, raw=True)]
                for c in channels]
        rows.append([btn("📣 Post to channel", "pch:post", style=SUCCESS, raw=True),
                     btn("🎨 Change brand", "pch:brand", style=PRIMARY, raw=True)])
        rows.append([btn("🏠 Home", "home", style=DANGER)])
        await edit_card(client, cb.message.chat.id, cb.message.id,
                        cards.user_channels_card(channels, await _brand(uid)), kb(*rows))
    elif action == "brand":
        PENDING[uid] = {"mode": "brand"}
        await edit_card(client, cb.message.chat.id, cb.message.id, cards.brand_card(await _brand(uid)),
                        _cancel_row())
        await answer_cb(cb)
    elif action == "pick":
        # key = "<chat_id>:<token|->"
        cid_s, _, token = key.partition(":")
        try:
            cid = int(cid_s)
        except ValueError:
            await answer_cb(cb, "Bad channel.", alert=True)
            return
        channel = await db.get_user_channel(uid, cid)
        if not channel:
            await answer_cb(cb, "Add that channel first: /addchnl", alert=True)
            return
        token = "" if token in ("", "-") else token
        PENDING[uid] = {"mode": "post_text", "chat_id": cid, "token": token}
        POST_FLOW[uid] = {"chat_id": cid, "token": token, "text": "", "rows": None,
                          "title": channel.get("title") or str(cid)}
        has_poster = bool(token and LAST_POSTER.get(token))
        body = ("Send the caption text for the poster." if has_poster
                else "Send the text of the channel post.")
        markup = kb([btn("⏭ Skip text", f"pch:notext:{cid}:{token or '-'}", style=PRIMARY, raw=True)],
                    [btn("❌ Cancel", "pch:cancel", style=DANGER)])
        await edit_card(client, cb.message.chat.id, cb.message.id,
                        cards.prompt_card("📣 Post to channel", body), markup)
        await answer_cb(cb)
    elif action == "notext":
        cid_s, _, token = key.partition(":")
        try:
            cid = int(cid_s)
        except ValueError:
            await answer_cb(cb, "Bad channel.", alert=True)
            return
        token = "" if token in ("", "-") else token
        channel = await db.get_user_channel(uid, cid)
        if not channel:
            await answer_cb(cb, "Channel missing. Use /addchnl.", alert=True)
            return
        POST_FLOW[uid] = {"chat_id": cid, "token": token, "text": "",
                          "rows": None, "title": channel.get("title") or str(cid)}
        PENDING[uid] = {"mode": "post_buttons", "chat_id": cid, "token": token, "text": ""}
        await edit_card(client, cb.message.chat.id, cb.message.id,
                        cards.prompt_card("🔗 Buttons",
                                          "Send buttons, one row per line: <code>Watch - https://… | Join - t.me/…</code><br/>"
                                          "Or tap Skip for no buttons."),
                        kb([btn("⏭ No buttons", f"pch:nobtns:{cid}:{token or '-'}", style=PRIMARY, raw=True)],
                           [btn("❌ Cancel", "pch:cancel", style=DANGER)]))
        await answer_cb(cb)
    elif action == "nobtns":
        flow = POST_FLOW.get(uid)
        if not flow:
            await answer_cb(cb, "Expired. Start again from 📣 Post to Channel.", alert=True)
            return
        flow["rows"] = []
        PENDING.pop(uid, None)
        await _show_post_preview(client, cb.message.chat.id, cb.message.id, uid)
        await answer_cb(cb)
    elif action == "go":
        await _post_now(client, cb)
    else:
        await answer_cb(cb)


async def finish_post_text(client, message, text: str, pending: dict) -> None:
    uid = message.from_user.id
    cid = int(pending.get("chat_id") or 0)
    token = pending.get("token") or ""
    if await db.get_user_channel(uid, cid) is None:
        await send_card(client, message.chat.id, cards.simple_card(
            "❌ Channel missing", "Add it again with /addchnl."), reply_to=message.id)
        return
    POST_FLOW[uid] = {"chat_id": cid, "token": token, "text": text.strip(),
                      "rows": None, "title": str(cid)}
    PENDING[uid] = {"mode": "post_buttons", "chat_id": cid, "token": token, "text": text.strip()}
    markup = kb([btn("⏭ No buttons", f"pch:nobtns:{cid}:{token or '-'}", style=PRIMARY, raw=True)],
                [btn("❌ Cancel", "pch:cancel", style=DANGER)])
    await send_card(client, message.chat.id, cards.prompt_card(
        "🔗 Buttons",
        "Send buttons, one row per line: <code>Watch - https://… | Join - t.me/…</code><br/>"
        "Or tap No buttons."), markup, reply_to=message.id)


async def finish_post_buttons(client, message, text: str, pending: dict) -> None:
    uid = message.from_user.id
    body = text.strip()
    if body.lower() in ("skip", "none", "-", "no"):
        rows, errors = [], []
    else:
        rows, errors = parse_post_buttons(body)
    if errors:
        PENDING[uid] = pending
        bad = "<br/>".join(f"• <code>{escape(e)}</code>" for e in errors[:5])
        await send_card(client, message.chat.id, cards.simple_card(
            "❌ Button format", "Use <code>Text - link</code>, separate buttons in a row with "
            f"<code> | </code>.<br/>{bad}"), reply_to=message.id)
        return
    cid = int(pending.get("chat_id") or 0)
    token = pending.get("token") or ""
    if await db.get_user_channel(uid, cid) is None:
        await send_card(client, message.chat.id, cards.simple_card(
            "❌ Channel missing", "Add it again with /addchnl."), reply_to=message.id)
        return
    POST_FLOW[uid] = {"chat_id": cid, "token": token, "text": pending.get("text") or "",
                      "rows": rows, "title": str(cid)}
    sent = await send_card(client, message.chat.id, cards.simple_card("⏳ Preparing preview", "…"))
    await _show_post_preview(client, message.chat.id, sent.id if sent else 0, uid)


async def _show_post_preview(client, chat_id: int, message_id: int, uid: int) -> None:
    flow = POST_FLOW.get(uid)
    if not flow:
        return
    channel = await db.get_user_channel(uid, int(flow["chat_id"])) or {}
    title = channel.get("title") or str(flow["chat_id"])
    text = flow.get("text") or ""
    rows = flow.get("rows") or []
    preview = (text[:600] + ("…" if len(text) > 600 else "")) or "<i>(no text — poster only)</i>"
    body = (f"<p><b>Channel:</b> {escape(title)} (<code>{flow['chat_id']}</code>)</p>"
            f"<p><b>Text:</b><br/>{escape(preview) if text else preview}</p>"
            f"<p><b>Buttons:</b> {sum(len(r) for r in rows)}</p>")
    markup = []
    for row in rows:
        markup.append([btn(label, url=url, raw=True) for label, url in row])
    markup.append([btn("✅ Post now", "pch:go", style=SUCCESS, raw=True),
                   btn("❌ Cancel", "pch:cancel", style=DANGER)])
    await edit_card(client, chat_id, message_id, cards.simple_card("📣 Preview", body), kb(*markup))


async def _post_now(client, cb) -> None:
    uid = cb.from_user.id
    flow = POST_FLOW.pop(uid, None)
    PENDING.pop(uid, None)
    if not flow:
        await answer_cb(cb, "Expired. Start again from 📣 Post to Channel.", alert=True)
        return
    channel = await db.get_user_channel(uid, int(flow["chat_id"]))
    if not channel:
        await answer_cb(cb, "Channel is no longer in your list.", alert=True)
        return
    cid = int(channel["chat_id"])
    title = channel.get("title") or str(cid)
    text = flow.get("text") or ""
    rows = flow.get("rows") or []
    markup = buttons_markup(rows)
    token = flow.get("token") or ""
    last = LAST_POSTER.get(token) if token else None
    jpg = (last or {}).get("rendered")
    jpg = getattr(jpg, "jpg", None) if jpg is not None else None
    try:
        await answer_cb(cb, "📤 Posting…")
        if jpg:
            if len(text) <= 1024:
                await client.send_photo(cid, jpg, caption=text, reply_markup=markup)
            else:
                await client.send_photo(cid, jpg)
                await client.send_message(cid, text[:4096], reply_markup=markup)
        elif text:
            await client.send_message(cid, text[:4096], reply_markup=markup)
        else:
            raise ValueError("no poster and no text")
        await edit_card(client, cb.message.chat.id, cb.message.id, cards.simple_card(
            "✅ Posted", f"Your post is live in <b>{escape(title)}</b>."),
            kb([btn("📣 Post another", "pch:post", style=SUCCESS, raw=True),
                btn("🏠 Home", "home", style=DANGER)]))
        await answer_cb(cb, f"Posted to {title}")
    except Exception as exc:  # noqa: BLE001
        log.warning("post to channel failed: %s", exc)
        await edit_card(client, cb.message.chat.id, cb.message.id, cards.simple_card(
            "❌ Post failed", f"{escape(str(exc)[:200])}<br/>Check that I am an admin with post rights."),
            kb([btn("🏠 Home", "home", style=DANGER)]))
        await answer_cb(cb, "Post failed. Check my admin rights.", alert=True)


# ---------------------------------------------------------------------------
# optional join-request capture (only when the client library supports it)
# ---------------------------------------------------------------------------
async def on_join_request(client, request) -> None:
    """Record pending join requests and approve them automatically."""
    try:
        chat_id = int(request.chat.id)
        user_id = int(request.from_user.id)
    except Exception:  # noqa: BLE001
        return
    try:
        await db.add_fsub_request(chat_id, user_id)
        await client.approve_chat_join_request(chat_id, user_id)
    except Exception as exc:  # noqa: BLE001
        log.debug("join request handling failed: %s", exc)
