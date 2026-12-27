"""Anime search → episodes (favorites, ranges, ±100 paging) → quality menu → job."""

from __future__ import annotations

import time

import config
from autoanime import db as db_module
from autoanime.handlers.common import gate, gate_callback
from autoanime.handlers.state import ANIME_CACHE, FAV_CACHE, PENDING, RANGE_STATE, new_token, prune
from autoanime.services import anilist, anime_search
from autoanime.services.encoder import active_qualities, get_profile
from autoanime.services.jobs import Job, manager
from autoanime.ui import cards
from autoanime.ui.keys import btn, kb, PRIMARY, SUCCESS, DANGER
from autoanime.ui.send import LivePanel, answer_cb, edit_card, send_card
from autoanime.ui.templates import (
    episode_list_buttons, pager_rows, quality_picker_buttons, range_quality_buttons,
    search_result_buttons,
)
from autoanime.utils.formatting import escape
from autoanime.utils.ranges import parse_range

db = db_module.db
FAV_PER_PAGE = 10


def _default_qi() -> int:
    key = get_profile(config.DEFAULT_QUALITY).key
    for i, q in enumerate(config.QUALITIES):
        if get_profile(q).key == key:
            return i
    return 0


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
                         entry: dict, page: int, user_id: int | None = None) -> None:
    sel = entry.get("selected")
    if not sel:
        return
    eps = sel["episodes"]
    r = sel["result"]
    title = (sel.get("meta") or {}).get("title") or r["title"]
    html = cards.series_header(
        title, anime_search.provider_display(r["provider"]), len(eps), sel.get("meta"),
    )
    fav = None
    if user_id is not None:
        try:
            fav = await db.is_favorite(user_id, r["provider"], r["id"])
        except Exception:  # noqa: BLE001
            fav = None
    buttons = episode_list_buttons(token, sel["idx"], eps, page, fav=fav)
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
    await _show_episodes(client, chat_id, msg_id, token, entry, 1, cb.from_user.id)


async def cb_episodes_page(client, cb, token: str, idx: str, page: str) -> None:
    entry = ANIME_CACHE.get(token)
    if not entry or not entry.get("selected"):
        await answer_cb(cb, "Expired. Search again.", alert=True)
        return
    await _show_episodes(client, cb.message.chat.id, cb.message.id, token, entry, int(page), cb.from_user.id)
    await answer_cb(cb)


async def cb_back_episodes(client, cb, token: str, idx: str) -> None:
    entry = ANIME_CACHE.get(token)
    if not entry or not entry.get("selected"):
        await answer_cb(cb, "Expired. Search again.", alert=True)
        return
    await _show_episodes(client, cb.message.chat.id, cb.message.id, token, entry, 1, cb.from_user.id)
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


def _make_episode_job(sel: dict, ep_num: str, ep: dict, quality_indices: list[int],
                      user_id: int, deliver: int) -> Job:
    r = sel["result"]
    meta = sel.get("meta") or {}
    qualities = [get_profile(config.QUALITIES[i]).key for i in quality_indices
                 if isinstance(i, int) and 0 <= i < len(config.QUALITIES)]
    if not qualities:
        qualities = [p.key for p in active_qualities()]
    return Job(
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


async def _enqueue(client, cb, token: str, ep_num: str, quality_indices: list[int]) -> None:
    entry = ANIME_CACHE.get(token)
    if not entry or not entry.get("selected") or not entry["selected"].get("current_ep"):
        await answer_cb(cb, "Expired. Search again.", alert=True)
        return
    sel = entry["selected"]
    chat_id = cb.message.chat.id
    user_id = cb.from_user.id
    deliver = chat_id if chat_id == user_id else user_id
    job = _make_episode_job(sel, ep_num, sel["current_ep"], quality_indices, user_id, deliver)
    await manager.enqueue(job)
    await answer_cb(cb, f"✅ Queued: {len(job.qualities)} quality job(s)")
    if deliver != chat_id:
        await send_card(
            client, deliver,
            cards.simple_card("✅ Job queued",
                              f"<b>{escape(job.title)}</b> — Episode {escape(str(ep_num))}<br/>"
                              f"Qualities: {', '.join(escape(q) for q in job.qualities)}<br/>"
                              "Live progress will show here."),
        )


async def cb_download(client, cb, token: str, idx: str, ep_num: str, qi: str) -> None:
    await _enqueue(client, cb, token, ep_num, [int(qi)])


async def cb_download_all(client, cb, token: str, idx: str, ep_num: str) -> None:
    await _enqueue(client, cb, token, ep_num, list(range(len(config.QUALITIES))))


# ---------------------------------------------------------------------------
# favorites
# ---------------------------------------------------------------------------
async def _render_favs(client, chat_id: int, message_id: int | None, user_id: int,
                       page: int = 1, *, reply_to: int | None = None) -> None:
    items = await db.list_favorites(user_id)
    total_pages = max(1, (len(items) + FAV_PER_PAGE - 1) // FAV_PER_PAGE)
    page = max(1, min(int(page), total_pages))
    token = new_token()
    FAV_CACHE[token] = {"items": items, "ts": time.time()}
    prune(FAV_CACHE)
    rows, start = [], (page - 1) * FAV_PER_PAGE
    for i, it in enumerate(items[start:start + FAV_PER_PAGE]):
        rows.append([btn(f"{start + i + 1}. {it['title']}"[:52], f"favopen:{token}:{start + i}",
                         style=PRIMARY, raw=True)])
    rows.extend(pager_rows(lambda p: f"favs:{p}", page, total_pages))
    rows.append([btn("🏠 Home", "home", style=DANGER)])
    html = cards.favorites_card(items, page, FAV_PER_PAGE)
    if message_id:
        await edit_card(client, chat_id, message_id, html, kb(*rows))
    else:
        await send_card(client, chat_id, html, kb(*rows), reply_to=reply_to)


async def favorites_cmd(client, message) -> None:
    if not await gate(client, message):
        return
    await _render_favs(client, message.chat.id, None, message.from_user.id, 1, reply_to=message.id)


async def cb_fav_page(client, cb, page: str) -> None:
    await _render_favs(client, cb.message.chat.id, cb.message.id, cb.from_user.id, int(page))
    await answer_cb(cb)


async def cb_fav_open(client, cb, token: str, idx: str) -> None:
    cache = FAV_CACHE.get(token)
    if not cache:
        await answer_cb(cb, "Favorites list expired. Open /favorites again.", alert=True)
        return
    items = cache["items"]
    i = int(idx)
    if not (0 <= i < len(items)):
        await answer_cb(cb, "Invalid favorite.", alert=True)
        return
    fav = items[i]
    await answer_cb(cb, "Loading episodes…")
    chat_id, msg_id = cb.message.chat.id, cb.message.id
    await edit_card(client, chat_id, msg_id,
                    cards.simple_card("⏳ Loading episodes", f"Fetching episodes for <b>{escape(fav['title'])}</b>…"))
    eps = await anime_search.get_episodes(fav["provider"], fav["anime_id"])
    meta = None
    try:
        meta = await anilist.search_best_match(fav["title"])
    except Exception:  # noqa: BLE001
        meta = None
    new_tok = new_token()
    result = {"title": fav["title"], "provider": fav["provider"], "id": fav["anime_id"]}
    ANIME_CACHE[new_tok] = {
        "query": fav["title"], "results": [result], "ts": time.time(),
        "selected": {"idx": 0, "result": result, "episodes": eps, "meta": meta, "current_ep": None},
    }
    prune(ANIME_CACHE)
    if not eps:
        await edit_card(client, chat_id, msg_id, cards.simple_card(
            "❌ No episodes", f"Could not load episodes for <b>{escape(fav['title'])}</b> from "
                              f"{escape(anime_search.provider_display(fav['provider']))}."),
            kb([btn("◀ Favorites", "favs:1", style=DANGER), btn("🏠 Home", "home", style=PRIMARY)]))
        return
    await _show_episodes(client, chat_id, msg_id, new_tok, ANIME_CACHE[new_tok], 1, cb.from_user.id)


async def cb_favorite(client, cb, token: str, idx: str, add: bool, page: str = "1") -> None:
    entry = ANIME_CACHE.get(token)
    sel = (entry or {}).get("selected")
    if not sel:
        await answer_cb(cb, "Expired. Search again.", alert=True)
        return
    r = sel["result"]
    uid = cb.from_user.id
    title = (sel.get("meta") or {}).get("title") or r["title"]
    if add:
        await db.add_favorite(uid, r["provider"], r["id"], title)
        await answer_cb(cb, "❤ Added to favorites")
    else:
        await db.remove_favorite(uid, r["provider"], r["id"])
        await answer_cb(cb, "🤍 Removed from favorites")
    await _show_episodes(client, cb.message.chat.id, cb.message.id, token, entry, int(page or 1), uid)


# ---------------------------------------------------------------------------
# batch ranges ("1-12", "5-", "all")
# ---------------------------------------------------------------------------
async def cb_range_prompt(client, cb, token: str, idx: str) -> None:
    entry = ANIME_CACHE.get(token)
    sel = (entry or {}).get("selected")
    if not sel or not sel.get("episodes"):
        await answer_cb(cb, "Expired. Search again.", alert=True)
        return
    title = (sel.get("meta") or {}).get("title") or sel["result"]["title"]
    uid = cb.from_user.id
    PENDING[uid] = {"mode": "range", "token": token, "idx": sel["idx"]}
    await edit_card(
        client, cb.message.chat.id, cb.message.id,
        cards.range_prompt_card(title, len(sel["episodes"]), max_count=config.MAX_RANGE_EPISODES),
        kb([btn("◀ Episodes", f"ae:{token}:{idx}:1", style=DANGER)]),
    )
    await answer_cb(cb)


async def finish_range(client, message, text: str, pending: dict) -> None:
    uid = message.from_user.id
    token = pending.get("token") or ""
    entry = ANIME_CACHE.get(token)
    sel = (entry or {}).get("selected")
    if not sel or not sel.get("episodes"):
        await send_card(client, message.chat.id, cards.simple_card(
            "⌛ Range expired", "Search the anime again and tap 🔢 Range."), reply_to=message.id)
        return
    eps = sel["episodes"]
    positions, error = parse_range(text, len(eps), config.MAX_RANGE_EPISODES)
    if error:
        PENDING[uid] = pending
        await send_card(client, message.chat.id, cards.simple_card("❌ Range", error), reply_to=message.id)
        return
    title = (sel.get("meta") or {}).get("title") or sel["result"]["title"]
    start_pos, end_pos = positions[0], positions[-1]
    RANGE_STATE[uid] = {
        "token": token, "idx": sel["idx"], "start": start_pos, "end": end_pos,
        "positions": positions, "selected": [_default_qi()], "title": title,
    }
    html = cards.simple_card(
        "🔢 Range selected",
        f"<b>{escape(title)}</b><br/>Episodes <b>{start_pos}–{end_pos}</b> "
        f"({len(positions)} episode(s), position in the list).<br/>"
        "Toggle qualities, then tap 📥 Start Download.",
    )
    await send_card(
        client, message.chat.id, html,
        range_quality_buttons(token, sel["idx"], str(start_pos), str(end_pos), [_default_qi()]),
        reply_to=message.id,
    )


def _range_guard(cb, token: str, idx: str, start: str, end: str) -> dict | None:
    state = RANGE_STATE.get(cb.from_user.id)
    if not state or state["token"] != token or str(state["idx"]) != str(idx) \
            or str(state["start"]) != str(start) or str(state["end"]) != str(end):
        return None
    return state


async def cb_range_toggle(client, cb, token: str, idx: str, start: str, end: str, qi: str) -> None:
    state = _range_guard(cb, token, idx, start, end)
    if not state:
        await answer_cb(cb, "This range expired. Tap 🔢 Range again.", alert=True)
        return
    q = int(qi)
    selected = set(state.get("selected") or [])
    if q in selected:
        selected.discard(q)
    elif 0 <= q < len(config.QUALITIES):
        selected.add(q)
    state["selected"] = sorted(selected)
    await edit_card(
        client, cb.message.chat.id, cb.message.id,
        cards.simple_card("🔢 Range selected",
                          f"<b>{escape(state['title'])}</b><br/>Episodes <b>{state['start']}–{state['end']}</b> "
                          f"({len(state['positions'])} episode(s)).<br/>"
                          "Toggle qualities, then tap 📥 Start Download."),
        range_quality_buttons(token, state["idx"], start, end, state["selected"]),
    )
    label = get_profile(config.QUALITIES[q]).label if 0 <= q < len(config.QUALITIES) else str(q)
    await answer_cb(cb, f"{'✅' if q in selected else '▫️'} {label}")


async def cb_range_start(client, cb, token: str, idx: str, start: str, end: str) -> None:
    state = _range_guard(cb, token, idx, start, end)
    if not state:
        await answer_cb(cb, "This range expired. Tap 🔢 Range again.", alert=True)
        return
    selected = state.get("selected") or []
    if not selected:
        await answer_cb(cb, "Pick at least one quality first.", alert=True)
        return
    entry = ANIME_CACHE.get(token)
    sel = (entry or {}).get("selected")
    if not sel:
        await answer_cb(cb, "Search expired. Search again.", alert=True)
        return
    uid = cb.from_user.id
    chat_id = cb.message.chat.id
    deliver = chat_id if chat_id == uid else uid
    eps = sel["episodes"]
    queued = 0
    for pos in state["positions"]:
        if not (1 <= pos <= len(eps)):
            continue
        ep = eps[pos - 1]
        job = _make_episode_job(sel, str(ep["number"]), ep, selected, uid, deliver)
        await manager.enqueue(job)
        queued += 1
    RANGE_STATE.pop(uid, None)
    label = ", ".join(get_profile(config.QUALITIES[q]).label for q in selected
                      if 0 <= q < len(config.QUALITIES))
    await answer_cb(cb, f"✅ Queued {queued} episode(s)")
    html = cards.simple_card(
        "✅ Range queued",
        f"<b>{escape(state['title'])}</b> — {queued} episode(s)<br/>"
        f"Qualities: {escape(label or 'HD')}<br/>Jobs run one after another; progress shows here.",
    )
    if deliver != chat_id:
        await send_card(client, deliver, html)
    else:
        await send_card(client, chat_id, html,
                        kb([btn("🏠 Home", "home", style=DANGER)]))
