"""Poster maker — all 14 Anime-Poster-Bot styles on AniList data."""

from __future__ import annotations

import logging
import time

from wzgram.types import InputMediaPhoto

import config
import dataset
from autoanime.handlers.common import gate, gate_callback
from autoanime.handlers.state import LAST_POSTER, PENDING, POSTER_CACHE, new_token, prune
from autoanime.services import anilist
from autoanime.ui import cards
from autoanime.ui.keys import btn, kb, PRIMARY, SUCCESS, DANGER
from autoanime.ui.send import LivePanel, answer_cb, edit_card, send_card
from autoanime.ui.templates import DIVIDER
from autoanime.utils.formatting import escape, truncate

log = logging.getLogger("autoanime.posters")


def _default_opts(style_id: int, brand: str | None = None) -> dict:
    opts = dataset.default_options(style_id)
    name = brand or config.BRAND_NAME
    if name:
        opts["chname"] = name
    return opts


async def _opts_for(style_id: int, user_id: int | None) -> dict:
    """Apply the user's own brand (/brand), falling back to BRAND_NAME."""
    brand = ""
    if user_id:
        try:
            from autoanime import db as db_module
            brand = await db_module.db.get_user_setting(user_id, "brand", "") or ""
        except Exception:  # noqa: BLE001
            brand = ""
    return _default_opts(style_id, brand or config.BRAND_NAME)


def _art_label(anime, style_id: int, opts: dict) -> str:
    try:
        count, label, idx, _listed = dataset.art_state(anime, style_id, opts.get("pic"))
        return f"{label} ({idx + 1}/{max(count, 1)})"
    except Exception:  # noqa: BLE001
        return "default"


def _poster_caption(entry: dict, art_label: str) -> str:
    meta = entry.get("meta") or {}
    style = entry["style"]
    prof = dataset.POSTERS.get(style)
    title = meta.get("title") or getattr(entry["anime"], "title", "Anime")
    syn = meta.get("synopsis") or dataset.clean_text((entry["anime"].raw or {}).get("description"), 260)
    return (
        f"<b>✦ {escape(title)} ✦</b>\n{DIVIDER}\n"
        f"➥ <b>Style</b> : <code>{escape(prof.label if prof else str(style))}</code>\n"
        f"➥ <b>Art</b>   : <code>{escape(art_label)}</code>\n"
        f"{DIVIDER}\n"
        f"<blockquote>“{escape(truncate(syn, 260) or 'Anime poster')}”</blockquote>"
    )[:1024]


async def _render_and_send(client, chat_id: int, entry: dict, token: str,
                           message_id: int | None = None) -> None:
    r = await dataset.make_poster(entry["style"], entry["anime"], entry["opts"])
    art_label = _art_label(entry["anime"], entry["style"], entry["opts"])
    LAST_POSTER[token] = {"rendered": r, "entry": entry, "art_label": art_label, "ts": time.time()}
    prune(LAST_POSTER)
    caption = _poster_caption(entry, art_label)
    buttons = cards.poster_buttons(token, entry["style"])
    if message_id:
        try:
            await client.edit_message_media(
                chat_id=chat_id, message_id=message_id,
                media=InputMediaPhoto(media=r.jpg, caption=caption),
                reply_markup=buttons,
            )
            return
        except Exception as exc:  # noqa: BLE001 — text -> photo edits are not supported
            log.debug("edit_message_media failed: %s", exc)
    await client.send_photo(chat_id=chat_id, photo=r.jpg, caption=caption, reply_markup=buttons)


async def poster_search_and_show(client, message, query: str) -> None:
    if not await gate(client, message):
        return
    query = (query or "").strip()
    if not query:
        await send_card(client, message.chat.id,
                        cards.simple_card("🎨 Poster maker", "Send an anime name, e.g. <code>/poster Frieren</code>."),
                        reply_to=message.id)
        return
    chat_id = message.chat.id
    panel = LivePanel(client, chat_id,
                      cards.simple_card("🎨 Searching AniList", f"Looking for <b>{escape(query)}</b>…"))
    await panel.start()
    metas = await anilist.search_anime(query, limit=6)
    if not metas:
        await panel.finish(cards.simple_card("❌ No results", f"AniList has no match for <b>{escape(query)}</b>."),
                           kb([btn("🏠 Home", "home", style=PRIMARY)]))
        return
    token = new_token()
    POSTER_CACHE[token] = {"results": metas, "ts": time.time()}
    prune(POSTER_CACHE)
    rows = [[btn(f"{i + 1}. {m['title']}"[:50], f"ppick:{token}:{i}", style=PRIMARY, raw=True)]
            for i, m in enumerate(metas)]
    rows.append([btn("🏠 Home", "home", style=DANGER)])
    html = cards.settings_card(
        "🎨 Pick an anime",
        [(f"Anime {i + 1}", escape(m["title"])) for i, m in enumerate(metas)],
        note="Tap a title to render Style 1. You can switch all 14 styles afterwards.",
    )
    await panel.finish(html, kb(*rows))


async def poster_cmd(client, message) -> None:
    parts = (message.text or "").split(None, 1)
    await poster_search_and_show(client, message, parts[1] if len(parts) > 1 else "")


async def cb_post_pick(client, cb, token: str, idx: str) -> None:
    entry = POSTER_CACHE.get(token)
    if not entry or not entry.get("results"):
        await answer_cb(cb, "Expired. Use /poster again.", alert=True)
        return
    metas = entry["results"]
    i = int(idx)
    if not (0 <= i < len(metas)):
        await answer_cb(cb, "Invalid choice.", alert=True)
        return
    meta = metas[i]
    await answer_cb(cb, "🎨 Rendering poster…")
    try:
        anime = await dataset.load_anime(meta["id"])
    except Exception as exc:  # noqa: BLE001
        await answer_cb(cb, f"AniList load failed: {exc}", alert=True)
        return
    entry.update({
        "anime": anime,
        "style": 1,
        "opts": await _opts_for(1, cb.from_user.id),
        "meta": meta,
        "ts": time.time(),
    })
    LAST_POSTER.pop(token, None)
    try:
        await _render_and_send(client, cb.message.chat.id, entry, token, cb.message.id)
    except Exception as exc:  # noqa: BLE001
        log.exception("poster render failed")
        await answer_cb(cb, f"Render failed: {exc}"[:190], alert=True)


async def cb_poster_style(client, cb, token: str, sid: str) -> None:
    entry = POSTER_CACHE.get(token)
    if not entry or not entry.get("anime"):
        await answer_cb(cb, "Pick an anime first: /poster <name>", alert=True)
        return
    style = int(sid)
    if style not in dataset.POSTERS:
        await answer_cb(cb, "Unknown style.", alert=True)
        return
    entry["style"] = style
    entry["opts"] = await _opts_for(style, cb.from_user.id)
    await answer_cb(cb, f"🎨 {dataset.POSTERS[style].label}")
    try:
        await _render_and_send(client, cb.message.chat.id, entry, token, cb.message.id)
    except Exception as exc:  # noqa: BLE001
        log.exception("poster style render failed")
        await answer_cb(cb, f"Render failed: {exc}"[:190], alert=True)


async def cb_poster_art(client, cb, token: str) -> None:
    entry = POSTER_CACHE.get(token)
    if not entry or not entry.get("anime"):
        await answer_cb(cb, "Pick an anime first: /poster <name>", alert=True)
        return
    opts = entry.setdefault("opts", await _opts_for(entry["style"], cb.from_user.id))
    opts["pic"] = int(opts.get("pic", 0)) + 1
    opts["char"] = int(opts.get("char", 0)) + 1
    await answer_cb(cb, "🖼 Next art")
    try:
        await _render_and_send(client, cb.message.chat.id, entry, token, cb.message.id)
    except Exception as exc:  # noqa: BLE001
        log.exception("poster art render failed")
        await answer_cb(cb, f"Render failed: {exc}"[:190], alert=True)


async def cb_poster_png(client, cb, token: str) -> None:
    entry = POSTER_CACHE.get(token)
    last = LAST_POSTER.get(token)
    if not entry or not entry.get("anime"):
        await answer_cb(cb, "Pick an anime first: /poster <name>", alert=True)
        return
    if not last or last.get("entry") is not entry:
        try:
            await _render_and_send(client, cb.message.chat.id, entry, token)
            last = LAST_POSTER.get(token)
        except Exception as exc:  # noqa: BLE001
            await answer_cb(cb, f"Render failed: {exc}"[:190], alert=True)
            return
    await answer_cb(cb, "📁 Sending PNG…")
    rendered = last["rendered"]
    title = (entry.get("meta") or {}).get("title") or getattr(entry["anime"], "title", "poster")
    file_name = f"{config.BRAND_NAME or 'poster'}_{entry['style']}_{title}".replace(" ", "_")[:60] + ".png"
    await client.send_document(
        chat_id=cb.message.chat.id, document=rendered.png,
        file_name=file_name,
        caption=_poster_caption(entry, last.get("art_label", "default")),
        reply_markup=kb([btn("🏠 Home", "home", style=PRIMARY)]),
    )


async def styles_cmd(client, message) -> None:
    if not await gate(client, message):
        return
    if not config.SAMPLE_ANIME_ID:
        await send_card(client, message.chat.id,
                        cards.simple_card("🎨 Styles", "Set SAMPLE_ANIME_ID to preview styles."))
        return
    panel = LivePanel(client, message.chat.id,
                      cards.simple_card("🎨 Loading preview", "Preparing all 14 poster styles…"))
    await panel.start()
    try:
        anime = await dataset.load_anime(config.SAMPLE_ANIME_ID)
    except Exception as exc:  # noqa: BLE001
        await panel.finish(cards.simple_card("❌ Preview unavailable", escape(str(exc)[:160])))
        return
    token = new_token()
    POSTER_CACHE[token] = {
        "anime": anime, "style": 1, "opts": await _opts_for(1, message.from_user.id),
        "meta": {"title": anime.title, "synopsis": dataset.clean_text((anime.raw or {}).get("description"), 240)},
        "ts": time.time(),
    }
    prune(POSTER_CACHE)
    rows, current = [], []
    for sid, prof in dataset.POSTERS.items():
        current.append(btn(f"{sid}. {prof.label}", f"pstyle:{token}:{sid}", style=PRIMARY, raw=True))
        if len(current) == 4:
            rows.append(current)
            current = []
    if current:
        rows.append(current)
    rows.append([btn("🏠 Home", "home", style=DANGER)])
    html = cards.settings_card(
        "🎨 14 poster styles",
        [(str(sid), escape(prof.blurb)) for sid, prof in dataset.POSTERS.items()],
        note="Tap a style to render the sample anime in it.",
    )
    await panel.finish(html, kb(*rows))
