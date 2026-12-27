"""Adult video-tube handlers: search → video pick → quality menu → yt-dlp job.

The tube path sits next to the anime provider flow and the manga page flow.
It uses its own source registry (``tube_sources``) and the same encode →
upload → caption-with-quality-buttons pipeline the anime side uses.
"""

from __future__ import annotations

import asyncio
import time

import config
from autoanime.handlers.common import gate, gate_callback
from autoanime.handlers.state import TUBE_CACHE, new_token, prune
from autoanime.services import tube as tube_service
from autoanime.services.encoder import active_qualities, get_profile
from autoanime.services.jobs import Job, manager
from autoanime.ui import cards
from autoanime.ui.keys import btn, kb, PRIMARY, SUCCESS, DANGER
from autoanime.ui.send import LivePanel, answer_cb, edit_card, send_card
from autoanime.ui.templates import tube_quality_buttons, tube_result_buttons
from autoanime.utils.formatting import escape


# ---------------------------------------------------------------------------
# search (text or /tube <query> | /tube <url>)
# ---------------------------------------------------------------------------
async def search_and_show(client, message, query: str) -> None:
    if not await gate(client, message):
        return
    if not config.TUBE_ENABLED:
        await send_card(client, message.chat.id,
                        cards.simple_card("🔞 Tube is off", "Set <code>TUBE_ENABLED=1</code> to use the tube path."),
                        kb([btn("🏠 Home", "home", style=PRIMARY)]), reply_to=message.id)
        return
    query = (query or "").strip()
    sources = tube_service.list_tube_sources()
    if not query:
        await send_card(
            client, message.chat.id,
            cards.simple_card(
                "🔞 Tube search",
                "Send a title or use <code>/tube Sakura</code>.<br/>"
                "You can also send any video-page URL: <code>/tube https://…</code>",
            ),
            kb([btn("🏠 Home", "home", style=PRIMARY)]), reply_to=message.id,
        )
        return
    chat_id = message.chat.id
    if query.lower().startswith(("http://", "https://")):
        await _open_url(client, chat_id, message.id, query, reply_to=message.id)
        return
    panel = LivePanel(
        client, chat_id,
        cards.simple_card("🔞 Searching tube sites",
                          f"Searching <b>{len(sources)}</b> tube sources for <b>{escape(query)}</b>…"),
    )
    await panel.start()
    results = await asyncio.to_thread(tube_service.search_tube, query)
    if not results:
        await panel.finish(
            cards.simple_card("❌ No results",
                              f"Nothing found for <b>{escape(query)}</b> on the tube sources.<br/>Try a shorter name."),
            kb([btn("🏠 Home", "home", style=PRIMARY)]),
        )
        return
    token = new_token()
    TUBE_CACHE[token] = {"query": query, "results": results[:60], "ts": time.time(), "selected": None}
    prune(TUBE_CACHE)
    await panel.finish(
        cards.tube_search_header(query, len(results[:60])),
        tube_result_buttons(token, results[:60], 1),
    )


async def tube_cmd(client, message) -> None:
    parts = (message.text or "").split(None, 1)
    await search_and_show(client, message, parts[1] if len(parts) > 1 else "")


async def _open_url(client, chat_id: int, message_id: int | None, url: str, *, reply_to: int | None = None) -> None:
    """Resolve any video-page URL (site scraper or generic yt-dlp fallback)."""
    panel = LivePanel(client, chat_id,
                      cards.simple_card("⏳ Resolving video", f"Resolving <code>{escape(url[:120])}</code>…"))
    await panel.start()
    try:
        res = await asyncio.to_thread(tube_service.resolve_tube, url)
    except Exception as exc:  # noqa: BLE001
        await panel.finish(
            cards.simple_card("❌ Could not resolve", f"{escape(str(exc)[:200])}"),
            kb([btn("🏠 Home", "home", style=PRIMARY)]),
        )
        return
    token = new_token()
    item = {
        "title": res.title or "Tube video", "url": url,
        "source": res.source or "", "source_name": tube_service.source_name(res.source) if res.source else "yt-dlp",
        "poster": "", "ext": res.ext,
    }
    TUBE_CACHE[token] = {"query": url, "results": [item], "ts": time.time(), "selected": None}
    prune(TUBE_CACHE)
    await panel.finish(
        cards.tube_header(item["title"], item["source_name"]),
        kb(
            [btn("🎚️ Choose Quality", f"tpick:{token}:0", style=SUCCESS, raw=True)],
            [btn("🏠 Home", "home", style=DANGER)],
        ),
    )


# ---------------------------------------------------------------------------
# callbacks
# ---------------------------------------------------------------------------
async def cb_search_page(client, cb, token: str, page: str) -> None:
    entry = TUBE_CACHE.get(token)
    if not entry:
        await answer_cb(cb, "This search expired. Send the name again.", alert=True)
        return
    entry["page"] = int(page)
    await edit_card(
        client, cb.message.chat.id, cb.message.id,
        cards.tube_search_header(entry["query"], len(entry["results"])),
        tube_result_buttons(token, entry["results"], int(page)),
    )
    await answer_cb(cb)


async def cb_pick(client, cb, token: str, idx: str) -> None:
    entry = TUBE_CACHE.get(token)
    if not entry:
        await answer_cb(cb, "This search expired. Send the name again.", alert=True)
        return
    i = int(idx)
    results = entry["results"]
    if not (0 <= i < len(results)):
        await answer_cb(cb, "Invalid result.", alert=True)
        return
    r = results[i]
    entry["selected"] = {"idx": i, "result": r}
    pages = max(1, (len(results) + 9) // 10)
    entry["page"] = min(pages, i // 10 + 1)
    await edit_card(
        client, cb.message.chat.id, cb.message.id,
        cards.tube_quality_header(r["title"], r.get("source_name") or "yt-dlp"),
        tube_quality_buttons(token, i),
    )
    await answer_cb(cb)


async def cb_back(client, cb, token: str) -> None:
    entry = TUBE_CACHE.get(token)
    if not entry:
        await answer_cb(cb, "Expired. Search again.", alert=True)
        return
    await edit_card(
        client, cb.message.chat.id, cb.message.id,
        cards.tube_search_header(entry["query"], len(entry["results"])),
        tube_result_buttons(token, entry["results"], int(entry.get("page", 1))),
    )
    await answer_cb(cb)


async def _enqueue(client, cb, token: str, idx: int, quality_indices: list[int]) -> None:
    entry = TUBE_CACHE.get(token)
    if not entry:
        await answer_cb(cb, "Expired. Search again.", alert=True)
        return
    results = entry["results"]
    if not (0 <= idx < len(results)):
        await answer_cb(cb, "Video not found.", alert=True)
        return
    r = results[idx]
    user_id = cb.from_user.id
    chat_id = cb.message.chat.id
    deliver = chat_id if chat_id == user_id else user_id
    qualities = [get_profile(config.QUALITIES[i]).key for i in quality_indices if i < len(config.QUALITIES)]
    if not qualities:
        qualities = [p.key for p in active_qualities()]
    job = Job(
        kind="tube",
        user_id=user_id,
        chat_id=deliver,
        title=r["title"] or "Tube video",
        season="1",
        episode="1",
        url=r["url"],
        source=r.get("source") or "",
        qualities=qualities,
        synopsis="",
        genres=[],
        score=None,
        year=None,
        audio="Japanese",
        announce=True,
    )
    await manager.enqueue(job)
    await answer_cb(cb, f"✅ Queued: {len(qualities)} quality job(s)")
    if deliver != chat_id:
        await send_card(
            client, deliver,
            cards.simple_card("✅ Tube job queued",
                              f"<b>{escape(job.title)}</b><br/>"
                              f"Qualities: {', '.join(escape(q) for q in qualities)}<br/>"
                              "Live progress will show here."),
        )


async def cb_download(client, cb, token: str, idx: str, qi: str) -> None:
    await _enqueue(client, cb, token, int(idx), [int(qi)])


async def cb_download_all(client, cb, token: str, idx: str) -> None:
    await _enqueue(client, cb, token, int(idx), list(range(len(config.QUALITIES))))


async def cb_quality_pick(client, cb, token: str, idx: str) -> None:
    """Direct 'Choose Quality' button from a single resolved URL."""
    await cb_pick(client, cb, token, idx)
