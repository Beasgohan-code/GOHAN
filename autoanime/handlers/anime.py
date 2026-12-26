"""Anime search → episodes → quality menu → download job."""

from __future__ import annotations

import time

import config
from autoanime.handlers.common import gate, gate_callback, upsert_user
from autoanime.handlers.state import ANIME_CACHE, new_token, prune
from autoanime.services import anilist, anime_search
from autoanime.services.encoder import active_qualities, get_profile
from autoanime.services.jobs import Job, manager
from autoanime.ui import cards
from autoanime.ui.keys import btn, kb, PRIMARY, SUCCESS, DANGER
from autoanime.ui.send import LivePanel, answer_cb, edit_card, send_card
from autoanime.ui.templates import (
    episode_list_buttons, quality_picker_buttons, search_result_buttons,
)
from autoanime.utils.formatting import escape


# ---------------------------------------------------------------------------
# search (text or /anime)
# ---------------------------------------------------------------------------
async def search_and_show(client, message, query: str) -> None:
    if not await gate(client, message):
        return
    query = (query or "").strip()
    if not query:
        await send_card(client, message.chat.id,
                        cards.simple_card("🔍 Anime search", "Send an anime name, e.g. <code>/anime Solo Leveling</code>."),
                        kb([btn("🏠 Home", "home", style=PRIMARY)]), reply_to=message.id)
        return
    chat_id = message.chat.id
    panel = LivePanel(
        client, chat_id,
        cards.simple_card("🔍 Searching anime", f"Looking for <b>{escape(query)}</b> across all sources…"),
    )
    await panel.start()

    results = await anime_search.search_anime(query)
    if not results:
        await panel.finish(
            cards.simple_card(
                "❌ No results",
                f"Nothing found for <b>{escape(query)}</b>.<br/>Try a shorter name or another spelling.",
            ),
            kb([btn("🏠 Home", "home", style=PRIMARY)]),
        )
        return
    token = new_token()
    ANIME_CACHE[token] = {"query": query, "results": results, "ts": time.time(), "selected": None}
    prune(ANIME_CACHE)
    await panel.finish(
        cards.search_header(query, len(results), len(anime_search.available_anime_sources())),
        search_result_buttons(token, results, 1),
    )


async def anime_cmd(client, message) -> None:
    parts = (message.text or "").split(None, 1)
    query = parts[1] if len(parts) > 1 else ""
    await search_and_show(client, message, query)


# ---------------------------------------------------------------------------
# callbacks
# ---------------------------------------------------------------------------
async def cb_search_page(client, cb, token: str, page: str) -> None:
    entry = ANIME_CACHE.get(token)
    if not entry:
        await answer_cb(cb, "This search expired. Send the name again.", alert=True)
        return
    await edit_card(
        client, cb.message.chat.id, cb.message.id,
        cards.search_header(entry["query"], len(entry["results"]), len(anime_search.available_anime_sources())),
        search_result_buttons(token, entry["results"], int(page)),
    )
    await answer_cb(cb)


async def _show_episodes(client, chat_id: int, message_id: int, token: str,
                         entry: dict, page: int) -> None:
    sel = entry.get("selected")
    if not sel:
        return
    eps = sel["episodes"]
    r = sel["result"]
    title = (sel.get("meta") or {}).get("title") or r["title"]
    html = cards.series_header(
        title, anime_search.provider_display(r["provider"]), len(eps), sel.get("meta"),
    )
    buttons = episode_list_buttons(token, sel["idx"], eps, page)
    await edit_card(client, chat_id, message_id, html, buttons)


async def cb_pick(client, cb, token: str, idx: str) -> None:
    entry = ANIME_CACHE.get(token)
    if not entry:
        await answer_cb(cb, "This search expired. Send the name again.", alert=True)
        return
    results = entry["results"]
    i = int(idx)
    if not (0 <= i < len(results)):
        await answer_cb(cb, "Invalid result.", alert=True)
        return
    r = results[i]
    await answer_cb(cb, "Loading episodes…")
    chat_id, msg_id = cb.message.chat.id, cb.message.id
    await edit_card(client, chat_id, msg_id,
                    cards.simple_card("⏳ Loading episodes", f"Fetching episodes for <b>{escape(r['title'])}</b>…"))

    eps = await anime_search.get_episodes(r["provider"], r["id"])
    meta = None
    try:
        meta = await anilist.search_best_match(r["title"])
    except Exception:  # noqa: BLE001
        meta = None
    entry["selected"] = {"idx": i, "result": r, "episodes": eps, "meta": meta, "current_ep": None}

    if not eps:
        await edit_card(
            client, chat_id, msg_id,
            cards.simple_card(
                "❌ No episodes",
                f"Could not load episodes for <b>{escape(r['title'])}</b> from "
                f"{escape(anime_search.provider_display(r['provider']))}.<br/>Try another result.",
            ),
            kb([btn("◀ Results", f"as:{token}:1", style=DANGER),
                btn("🏠 Home", "home", style=PRIMARY)]),
        )
        return
    await _show_episodes(client, chat_id, msg_id, token, entry, 1)


async def cb_episodes_page(client, cb, token: str, idx: str, page: str) -> None:
    entry = ANIME_CACHE.get(token)
    if not entry or not entry.get("selected"):
        await answer_cb(cb, "Expired. Search again.", alert=True)
        return
    await _show_episodes(client, cb.message.chat.id, cb.message.id, token, entry, int(page))
    await answer_cb(cb)


async def cb_episode_pick(client, cb, token: str, idx: str, ep_num: str) -> None:
    entry = ANIME_CACHE.get(token)
    if not entry or not entry.get("selected"):
        await answer_cb(cb, "Expired. Search again.", alert=True)
        return
    sel = entry["selected"]
    ep = next((e for e in sel["episodes"] if str(e["number"]) == str(ep_num)), None)
    if ep is None:
        await answer_cb(cb, "Episode not found.", alert=True)
        return
    sel["current_ep"] = ep
    title = (sel.get("meta") or {}).get("title") or sel["result"]["title"]
    await edit_card(
        client, cb.message.chat.id, cb.message.id,
        cards.quality_header(title, ep_num, "1"),
        quality_picker_buttons(token, sel["idx"], ep_num),
    )
    await answer_cb(cb)


async def _enqueue(client, cb, token: str, ep_num: str, quality_indices: list[int]) -> None:
    entry = ANIME_CACHE.get(token)
    if not entry or not entry.get("selected") or not entry["selected"].get("current_ep"):
        await answer_cb(cb, "Expired. Search again.", alert=True)
        return
    sel = entry["selected"]
    ep = sel["current_ep"]
    r = sel["result"]
    meta = sel.get("meta") or {}
    chat_id = cb.message.chat.id
    user_id = cb.from_user.id
    deliver = chat_id if chat_id == user_id else user_id
    qualities = [get_profile(config.QUALITIES[i]).key for i in quality_indices if i < len(config.QUALITIES)]
    if not qualities:
        qualities = [p.key for p in active_qualities()]
    job = Job(
        kind="episode",
        user_id=user_id,
        chat_id=deliver,
        title=meta.get("title") or r["title"],
        season="1",
        episode=str(ep_num),
        url=ep["url"],
        source=r["provider"],
        qualities=qualities,
        synopsis=meta.get("synopsis", ""),
        genres=meta.get("genres", []),
        score=meta.get("score"),
        year=meta.get("year"),
        announce=True,
    )
    await manager.enqueue(job)
    await answer_cb(cb, f"✅ Queued: {len(qualities)} quality job(s)")
    if deliver != chat_id:
        await send_card(
            client, deliver,
            cards.simple_card("✅ Job queued",
                              f"<b>{escape(job.title)}</b> — Episode {escape(str(ep_num))}<br/>"
                              f"Qualities: {', '.join(escape(q) for q in qualities)}<br/>"
                              "Live progress will show here."),
        )


async def cb_download(client, cb, token: str, idx: str, ep_num: str, qi: str) -> None:
    await _enqueue(client, cb, token, ep_num, [int(qi)])


async def cb_download_all(client, cb, token: str, idx: str, ep_num: str) -> None:
    await _enqueue(client, cb, token, ep_num, list(range(len(config.QUALITIES))))


async def cb_back_episodes(client, cb, token: str, idx: str) -> None:
    entry = ANIME_CACHE.get(token)
    if not entry or not entry.get("selected"):
        await answer_cb(cb, "Expired. Search again.", alert=True)
        return
    await _show_episodes(client, cb.message.chat.id, cb.message.id, token, entry, 1)
    await answer_cb(cb)
