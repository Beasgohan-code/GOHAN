"""Manhua / manga handlers: search, chapter picker, direct /dl, PDF/CBZ jobs."""

from __future__ import annotations

import time

import richgram

import config
from autoanime import db as db_module
from autoanime.handlers.common import gate, gate_callback, upsert_user
from autoanime.handlers.state import MANGA_CACHE, PENDING, new_token, prune
from autoanime.services import anime_search, manga as manga_service, tube as tube_service
from autoanime.services.jobs import Job, manager
from autoanime.ui import cards
from autoanime.ui.keys import btn, kb, PRIMARY, SUCCESS, DANGER, DEFAULT
from autoanime.ui.send import LivePanel, answer_cb, edit_card, send_card
from autoanime.ui.templates import DIVIDER, pager_rows
from autoanime.utils.formatting import escape, truncate
from autoanime.utils.ranges import parse_range

db = db_module.db
PER_PAGE = 10
CHAPTERS_PER_PAGE = 10


def _results_buttons(token: str, results: list, page: int = 1):
    total_pages = max(1, (len(results) + PER_PAGE - 1) // PER_PAGE)
    page = max(1, min(page, total_pages))
    start = (page - 1) * PER_PAGE
    rows = []
    for i, r in enumerate(results[start:start + PER_PAGE], start):
        label = f"{r['title']} • {r['source_name']}"[:52]
        rows.append([btn(label, f"mres:{token}:{i}", style=PRIMARY, raw=True)])
    rows.extend(pager_rows(lambda p: f"msearch:{token}:{p}", page, total_pages))
    rows.append([btn("🏠 Home", "home", style=DANGER)])
    return kb(*rows)


def _chapter_buttons(token: str, idx: int, series: dict, page: int = 1):
    chapters = series.get("chapters") or []
    total_pages = max(1, (len(chapters) + CHAPTERS_PER_PAGE - 1) // CHAPTERS_PER_PAGE)
    page = max(1, min(page, total_pages))
    start = (page - 1) * CHAPTERS_PER_PAGE
    chunk = chapters[start:start + CHAPTERS_PER_PAGE]
    rows, current = [], []
    for off, ch in enumerate(chunk):
        gi = start + off
        label = (ch.get("title") or f"Chapter {ch.get('num', gi + 1)}")[:30]
        current.append(btn(label, f"mdl:{token}:{idx}:{gi}", style=SUCCESS, raw=True))
        if len(current) == 2:
            rows.append(current)
            current = []
    if current:
        rows.append(current)
    rows.extend(pager_rows(lambda p: f"mch:{token}:{idx}:{p}", page, total_pages))
    rows.append([
        btn("🔢 Range", f"mrng:{token}:{idx}", style=SUCCESS, raw=True),
        btn("◀ Results", f"msearch:{token}:1", style=DANGER),
        btn("🏠 Home", "home", style=PRIMARY),
    ])
    return kb(*rows)


# ---------------------------------------------------------------------------
# search
# ---------------------------------------------------------------------------
async def search_and_show(client, message, query: str) -> None:
    if not await gate(client, message):
        return
    query = (query or "").strip()
    sources = manga_service.list_manga_sources()
    if not query:
        await send_card(
            client, message.chat.id,
            cards.simple_card("📚 Manhua search",
                              "Send a title, e.g. <code>/manga Solo Leveling</code>."),
            kb([btn("🏠 Home", "home", style=PRIMARY)]), reply_to=message.id,
        )
        return
    chat_id = message.chat.id
    panel = LivePanel(
        client, chat_id,
        cards.simple_card("📚 Searching manhua",
                          f"Searching <b>{len(sources)}</b> sources for <b>{escape(query)}</b>…"),
    )
    await panel.start()
    results = await manga_service.search_manga(query)
    if not results:
        await panel.finish(
            cards.simple_card("❌ No results",
                              f"Nothing found for <b>{escape(query)}</b> on the loaded sources."),
            kb([btn("🏠 Home", "home", style=PRIMARY)]),
        )
        return
    token = new_token()
    MANGA_CACHE[token] = {"query": query, "results": results, "ts": time.time(), "selected": None}
    prune(MANGA_CACHE)
    await panel.finish(
        cards.manga_search_header(query, len(results)),
        _results_buttons(token, results, 1),
    )


async def manga_cmd(client, message) -> None:
    parts = (message.text or "").split(None, 1)
    await search_and_show(client, message, parts[1] if len(parts) > 1 else "")


async def search_cmd(client, message) -> None:
    await manga_cmd(client, message)


# ---------------------------------------------------------------------------
# callbacks
# ---------------------------------------------------------------------------
async def cb_manga_page(client, cb, token: str, page: str) -> None:
    entry = MANGA_CACHE.get(token)
    if not entry:
        await answer_cb(cb, "Search expired. Send the name again.", alert=True)
        return
    await edit_card(client, cb.message.chat.id, cb.message.id,
                    cards.manga_search_header(entry["query"], len(entry["results"])),
                    _results_buttons(token, entry["results"], int(page)))
    await answer_cb(cb)


async def cb_result(client, cb, token: str, idx: str) -> None:
    entry = MANGA_CACHE.get(token)
    if not entry:
        await answer_cb(cb, "Search expired. Send the name again.", alert=True)
        return
    i = int(idx)
    results = entry["results"]
    if not (0 <= i < len(results)):
        await answer_cb(cb, "Invalid result.", alert=True)
        return
    r = results[i]
    await answer_cb(cb, "Loading chapters…")
    chat_id, msg_id = cb.message.chat.id, cb.message.id
    await edit_card(client, chat_id, msg_id,
                    cards.simple_card("⏳ Loading chapters",
                                      f"<b>{escape(r['title'])}</b> — {escape(r['source_name'])}"))

    series = await manga_service.resolve_series(r["source"], seed=r["raw"], ident=r["url"])
    if not series or not series.get("chapters"):
        await edit_card(
            client, chat_id, msg_id,
            cards.simple_card("❌ No chapters", f"Could not load chapters from <b>{escape(r['source_name'])}</b>."),
            kb([btn("◀ Results", f"msearch:{token}:1", style=DANGER),
                btn("🏠 Home", "home", style=PRIMARY)]),
        )
        return
    entry["selected"] = {"idx": i, "result": r, "series": series}
    await edit_card(
        client, chat_id, msg_id,
        cards.manga_chapters_header(series["title"], r["source_name"], len(series["chapters"])),
        _chapter_buttons(token, i, series, 1),
    )


async def cb_chapters_page(client, cb, token: str, idx: str, page: str) -> None:
    entry = MANGA_CACHE.get(token)
    sel = (entry or {}).get("selected")
    if not sel:
        await answer_cb(cb, "Expired. Search again.", alert=True)
        return
    series = sel["series"]
    await edit_card(
        client, cb.message.chat.id, cb.message.id,
        cards.manga_chapters_header(series["title"], sel["result"]["source_name"], len(series["chapters"])),
        _chapter_buttons(token, sel["idx"], series, int(page)),
    )
    await answer_cb(cb)


def _chapter_job(source_id: str, series: dict, chapter: dict, fmt: str,
                 user_id: int, deliver: int) -> Job:
    return Job(
        kind="manga", user_id=user_id, chat_id=deliver,
        title=series.get("title") or "Manga",
        episode=str(chapter.get("num") or ""),
        source=source_id,
        extra={"source": source_id, "chapter": chapter, "series": series, "fmt": fmt},
        announce=False,
    )


async def _enqueue_chapter(client, cb, source_id: str, series: dict, chapter: dict) -> None:
    user_id = cb.from_user.id
    chat_id = cb.message.chat.id
    deliver = chat_id if chat_id == user_id else user_id
    fmt = await db.get_user_setting(user_id, "manga_fmt", "pdf") or "pdf"
    job = _chapter_job(source_id, series, chapter, fmt, user_id, deliver)
    await manager.enqueue(job)
    await answer_cb(cb, f"✅ Queued — {fmt.upper()} will be sent in private chat.")
    if deliver != chat_id:
        await send_card(client, deliver, cards.simple_card(
            "📚 Manhua queued",
            f"<b>{escape(series.get('title') or 'Manga')}</b> — {escape(chapter.get('title') or 'Chapter')}<br/>"
            f"Format: <code>{escape(fmt.upper())}</code>",
        ))


async def cb_download_chapter(client, cb, token: str, idx: str, ci: str) -> None:
    entry = MANGA_CACHE.get(token)
    sel = (entry or {}).get("selected")
    if not sel:
        await answer_cb(cb, "Expired. Search again.", alert=True)
        return
    chapters = sel["series"].get("chapters") or []
    j = int(ci)
    if not (0 <= j < len(chapters)):
        await answer_cb(cb, "Chapter not found.", alert=True)
        return
    await _enqueue_chapter(client, cb, sel["result"]["source"], sel["series"], chapters[j])


async def cb_chapter_range(client, cb, token: str, idx: str) -> None:
    entry = MANGA_CACHE.get(token)
    sel = (entry or {}).get("selected")
    if not sel or not sel["series"].get("chapters"):
        await answer_cb(cb, "Expired. Search again.", alert=True)
        return
    chapters = sel["series"]["chapters"]
    uid = cb.from_user.id
    PENDING[uid] = {"mode": "manga_range", "token": token, "idx": sel["idx"]}
    await edit_card(
        client, cb.message.chat.id, cb.message.id,
        cards.range_prompt_card(sel["series"].get("title") or "Manga", len(chapters),
                                max_count=config.MAX_RANGE_EPISODES, manga=True),
        kb([btn("◀ Chapters", f"mch:{token}:{idx}:1", style=DANGER)]),
    )
    await answer_cb(cb)


async def finish_manga_range(client, message, text: str, pending: dict) -> None:
    uid = message.from_user.id
    token = pending.get("token") or ""
    entry = MANGA_CACHE.get(token)
    sel = (entry or {}).get("selected")
    if not sel or not sel["series"].get("chapters"):
        await send_card(client, message.chat.id, cards.simple_card(
            "⌛ Range expired", "Search the manhua again and tap 🔢 Range."), reply_to=message.id)
        return
    chapters = sel["series"]["chapters"]
    positions, error = parse_range(text, len(chapters), config.MAX_RANGE_EPISODES)
    if error:
        PENDING[uid] = pending
        await send_card(client, message.chat.id, cards.simple_card("❌ Range", error), reply_to=message.id)
        return
    chat_id = message.chat.id
    deliver = chat_id if chat_id == uid else uid
    fmt = await db.get_user_setting(uid, "manga_fmt", "pdf") or "pdf"
    source_id = sel["result"]["source"]
    series = sel["series"]
    queued = 0
    for pos in positions:
        chapter = chapters[pos - 1]
        await manager.enqueue(_chapter_job(source_id, series, chapter, fmt, uid, deliver))
        queued += 1
    html = cards.simple_card(
        "✅ Range queued",
        f"<b>{escape(series.get('title') or 'Manga')}</b> — {queued} chapter(s)<br/>"
        f"Format: <code>{escape(fmt.upper())}</code><br/>"
        "Chapters go to your private chat one after another; progress shows there.",
    )
    await send_card(client, chat_id, html, kb([btn("🏠 Home", "home", style=DANGER)]), reply_to=message.id)
    if deliver != chat_id:
        await send_card(client, deliver, html)


# ---------------------------------------------------------------------------
# /dl and /format and /sources
# ---------------------------------------------------------------------------
def _pick_chapter(chapters: list[dict], selector: str | None) -> dict | None:
    if not chapters:
        return None
    if selector:
        sel = selector.strip().lower()
        for ch in chapters:
            if str(ch.get("num")) == sel or sel == (ch.get("title") or "").lower():
                return ch
        for ch in chapters:
            if sel in (ch.get("title") or "").lower():
                return ch
        if sel.isdigit() and 1 <= int(sel) <= len(chapters):
            return chapters[int(sel) - 1]
        return None
    for ch in chapters:
        if str(ch.get("num")) == "1":
            return ch
    return chapters[0]


async def dl_cmd(client, message) -> None:
    if not await gate(client, message):
        return
    parts = (message.text or "").split(None, 3)
    if len(parts) < 3:
        await send_card(
            client, message.chat.id,
            cards.simple_card(
                "⬇️ Direct manhua download",
                "Use: <code>/dl &lt;source&gt; &lt;url-or-slug&gt; [chapter]</code><br/>"
                "Example: <code>/dl comick solo-leveling 12</code><br/>"
                "Use /sources to see every source id.",
            ),
            kb([btn("🌐 Sources", "sources", style=PRIMARY), btn("🏠 Home", "home", style=PRIMARY)]),
            reply_to=message.id,
        )
        return
    source_id = parts[1].strip().lower()
    ident = parts[2].strip()
    selector = parts[3].strip() if len(parts) > 3 else None
    known = {s["id"] for s in manga_service.list_manga_sources(include_adult=config.MANGA_ADULT_SOURCES)}
    if source_id not in known:
        await send_card(client, message.chat.id, cards.simple_card(
            "❌ Unknown source", f"<code>{escape(source_id)}</code> is not a loaded source. Use /sources."),
            reply_to=message.id)
        return
    panel = LivePanel(client, message.chat.id,
                      cards.simple_card("⏳ Resolving", f"Loading <b>{escape(ident)}</b> from {escape(source_id)}…"))
    await panel.start()
    series = await manga_service.resolve_series(source_id, ident=ident)
    if not series or not series.get("chapters"):
        await panel.finish(cards.simple_card("❌ Not found", "Could not resolve that series or its chapters."),
                           kb([btn("🏠 Home", "home", style=PRIMARY)]))
        return
    chapter = _pick_chapter(series["chapters"], selector)
    if not chapter:
        await panel.finish(cards.simple_card("❌ Chapter not found", "That chapter selector did not match."),
                           kb([btn("🏠 Home", "home", style=PRIMARY)]))
        return
    fmt = await db.get_user_setting(message.from_user.id, "manga_fmt", "pdf") or "pdf"
    job = Job(kind="manga", user_id=message.from_user.id, chat_id=message.chat.id,
              title=series["title"], episode=str(chapter.get("num") or ""), source=source_id,
              extra={"source": source_id, "chapter": chapter, "series": series, "fmt": fmt})
    await manager.enqueue(job)
    await panel.finish(
        cards.simple_card("✅ Chapter queued",
                          f"<b>{escape(series['title'])}</b> — {escape(chapter.get('title') or 'Chapter')}<br/>"
                          f"Format: <code>{escape(fmt.upper())}</code> • watch the live progress next."),
        kb([btn("🏠 Home", "home", style=PRIMARY)]),
    )


async def format_cmd(client, message) -> None:
    if not await gate(client, message):
        return
    parts = (message.text or "").split(None, 1)
    fmt = (parts[1].strip().lower() if len(parts) > 1 else "")
    if fmt not in ("pdf", "cbz"):
        current = await db.get_user_setting(message.from_user.id, "manga_fmt", "pdf") or "pdf"
        await send_card(
            client, message.chat.id,
            cards.simple_card("🗂️ Manhua format", f"Current format: <code>{escape(current.upper())}</code>"),
            kb([btn("📄 PDF", "fmt:pdf", style=SUCCESS), btn("🗜️ CBZ", "fmt:cbz", style=SUCCESS)]),
            reply_to=message.id,
        )
        return
    await db.set_user_setting(message.from_user.id, "manga_fmt", fmt)
    await send_card(client, message.chat.id,
                    cards.simple_card("✅ Format saved", f"Manhua chapters will be sent as <code>{fmt.upper()}</code>."),
                    reply_to=message.id)


async def sources_cmd(client, message) -> None:
    if not await gate(client, message):
        return
    animes = [name for _, name in anime_search.available_anime_sources()]
    mangas = [f"{s['id']} — {s['name']}" + (" 🔞" if s["adult"] else "")
              for s in manga_service.list_manga_sources(include_adult=config.MANGA_ADULT_SOURCES)]
    tubes = [f"{s['id']} — {s['name']}" for s in tube_service.list_tube_sources()]
    await send_card(client, message.chat.id,
                    cards.sources_card(len(mangas), animes, mangas, tubes),
                    kb([btn("🏠 Home", "home", style=PRIMARY)]), reply_to=message.id)


async def sources_callback(client, cb) -> None:
    await gate_callback(client, cb)
    animes = [name for _, name in anime_search.available_anime_sources()]
    mangas = [f"{s['id']} — {s['name']}" + (" 🔞" if s["adult"] else "")
              for s in manga_service.list_manga_sources(include_adult=config.MANGA_ADULT_SOURCES)]
    tubes = [f"{s['id']} — {s['name']}" for s in tube_service.list_tube_sources()]
    await edit_card(client, cb.message.chat.id, cb.message.id,
                    cards.sources_card(len(mangas), animes, mangas, tubes),
                    kb([btn("🏠 Home", "home", style=PRIMARY)]))
    await answer_cb(cb)
