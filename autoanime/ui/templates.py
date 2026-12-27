"""Episode caption templates + quality button layouts.

The caption is a classic HTML caption (it travels with the video/photo file).
`EPISODE_CAPTION_STYLE=variant` (default) is the upgraded layout; `classic`
keeps the short original format.
"""

from __future__ import annotations

import re

from config import BRAND_NAME, MAIN_CHANNEL_URL, SUPPORT_URL
from autoanime.utils.formatting import escape, strip_html, truncate
from autoanime.ui.keys import btn, kb, SUCCESS, PRIMARY, DANGER, DEFAULT

DIVIDER = "━━━━━━━━━━━━━━━━━━━━"
SMALL_DIVIDER = "──────────────────────"


def make_ep_key(title: str, season: str | int, episode: str | int) -> str:
    """Compact, callback-safe episode key: 'solo-leveling:1:5'."""
    slug = re.sub(r"[^a-z0-9]+", "-", str(title or "anime").lower()).strip("-")
    slug = (slug[:28] or "anime").strip("-")
    s = re.sub(r"[^0-9]", "", str(season or "1")) or "1"
    e = re.sub(r"[^0-9.]", "", str(episode or "1")) or "1"
    return f"{slug}:{s}:{e}"


def episode_caption(*, title: str, season: str | int, episode: str | int,
                    quality: str, audio: str = "Japanese", size: str = "—",
                    synopsis: str = "", genres: list[str] | None = None,
                    score: float | int | None = None, year: str | int | None = None,
                    status: str | None = None, brand: str | None = None,
                    style: str | None = None) -> str:
    """Build the episode caption (classic HTML, fits the 1024-char caption limit).

    Never cuts through an HTML tag: the synopsis is shortened until it fits.
    """
    title = escape(truncate(title or "Unknown", 140))
    brand = escape(brand or BRAND_NAME or "Auto Anime Bot")
    syn = strip_html(synopsis or "")
    genres_txt = ", ".join(genres[:4]) if genres else ""
    tag_line = " • ".join(x for x in (
        f"⭐ {float(score) / 10:.1f}" if score else None,
        str(year) if year else None,
        genres_txt or None,
    ) if x)
    LIMIT = 1024

    if style == "classic":
        head = (
            f"<b>{title}</b>\n"
            f"{SMALL_DIVIDER}\n"
            f"➥ Season: <code>{escape(season)}</code>\n"
            f"➤ Episode: <code>{escape(episode)}</code>\n"
            f"➥ Quality: <code>{escape(quality)}</code>\n"
            f"{SMALL_DIVIDER}\n"
        )
        if not syn or len(head) >= LIMIT - 4:
            return head[:LIMIT]
        room = max(10, LIMIT - len(head) - 2)
        cap = head + f"“{escape(truncate(syn, room))}”"
        while len(cap) > LIMIT and room > 10:
            room -= 10
            cap = head + f"“{escape(truncate(syn, room))}”"
        return cap if len(cap) <= LIMIT else head

    # ---- default "variant" layout -----------------------------------------
    head = (
        f"<b>✦ {title} ✦</b>\n"
        f"{DIVIDER}\n"
        f"➥ <b>Season</b>  : <code>{escape(season)}</code>\n"
        f"➤ <b>Episode</b> : <code>{escape(episode)}</code>\n"
        f"➥ <b>Quality</b> : <code>{escape(quality)}</code>\n"
        f"➤ <b>Audio</b>   : <code>{escape(audio)}</code>\n"
        f"➥ <b>Size</b>    : <code>{escape(size)}</code>\n"
        f"{DIVIDER}\n"
    )
    tail = f"\n<b>✦ {brand} ✦</b>"
    if tag_line:
        tail = f"\n<i>{escape(truncate(tag_line, 90))}</i>" + tail

    def build(limit: int) -> str:
        if syn and limit > 5:
            quote = f"<blockquote>“{escape(truncate(syn, limit))}”</blockquote>"
        else:
            quote = "<blockquote>“New episode is live. Enjoy watching!”</blockquote>"
        return head + quote + tail

    room = max(20, LIMIT - len(head) - len(tail) - 32)
    cap = build(room)
    while len(cap) > LIMIT and room > 15:
        room -= 15
        cap = build(room)
    if len(cap) > LIMIT:
        cap = head + tail
    return cap[:LIMIT] if len(cap) <= LIMIT else (head + tail)[:LIMIT]


def pager_rows(data_for, page: int, total_pages: int, *, jump: int = 10,
               jump_label: tuple[str, str] = ("⏪ -100", "+100 ⏩")) -> list[list]:
    """Navigation rows with ±100 jumps (AniwatchTvdl parity).

    ``data_for(page)`` returns the callback data for a page number.  Every list
    uses 10 items per page, so a 10-page jump is 100 items.
    """
    total_pages = max(1, int(total_pages))
    page = max(1, min(int(page), total_pages))
    nav = []
    if page > 1:
        nav.append(btn("◀ Prev", data_for(page - 1), style=PRIMARY))
    nav.append(btn(f"• {page}/{total_pages} •", "noop", style=DEFAULT))
    if page < total_pages:
        nav.append(btn("Next ▶", data_for(page + 1), style=PRIMARY))
    rows = [nav]
    if total_pages > jump:
        jump_row = []
        if page - jump >= 1:
            jump_row.append(btn(jump_label[0], data_for(page - jump), style=PRIMARY, raw=True))
        if page + jump <= total_pages:
            jump_row.append(btn(jump_label[1], data_for(page + jump), style=PRIMARY, raw=True))
        if jump_row:
            rows.append(jump_row)
    return rows


def encode_deeplink(ep_key: str, qkey: str | int) -> str:
    """Token for a t.me/<bot>?start=dl_<token> deep link (AniwatchTvdl style)."""
    import base64
    raw = f"{ep_key}|{qkey}".encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_deeplink(token: str) -> tuple[str, str] | None:
    """Inverse of encode_deeplink; returns (ep_key, qkey) or None."""
    import base64
    try:
        pad = "=" * (-len(token) % 4)
        raw = base64.urlsafe_b64decode(token + pad).decode("utf-8")
        ep_key, _, qkey = raw.rpartition("|")
        if not ep_key or not qkey:
            return None
        return ep_key, qkey
    except Exception:
        return None


def episode_card_buttons(ep_key: str, available: list[int],
                         channel_url: str | None = None,
                         support_url: str | None = None, *, bot_username: str | None = None,
                         for_channel: bool = False,
                         extra: list[tuple[str, str]] | None = None,
                         sample_url: str | None = None):
    """Buttons for the posted episode card.

    available = indices into config.QUALITIES that have a stored file.
    In private chat the buttons are callbacks (`get:<ep_key>:<idx>`).
    In the channel they become t.me deep links when BOT_USERNAME is set,
    so any user can pull the file without the bot storing their user id.
    extra = [(label, db_quality_key)] for non-quality files (e.g. "og").
    """
    from config import QUALITIES
    from autoanime.services.encoder import get_profile

    bot = (bot_username or "").lstrip("@")
    use_links = bool(for_channel and bot)

    def make_button(label: str, qkey: str | int):
        if use_links:
            token = encode_deeplink(ep_key, qkey)
            return btn(label, url=f"https://t.me/{bot}?start=dl_{token}", style=SUCCESS, raw=True)
        return btn(label, f"get:{ep_key}:{qkey}", style=SUCCESS, raw=True)

    rows, current = [], []
    for idx in available:
        if idx >= len(QUALITIES):
            continue
        key = QUALITIES[idx]
        prof = get_profile(key)
        current.append(make_button(f"📥 {prof.label}", idx))
        if len(current) == 2:
            rows.append(current)
            current = []
    for label, qkey in (extra or []):
        current.append(make_button(label, qkey))
        if len(current) == 2:
            rows.append(current)
            current = []
    if current:
        rows.append(current)

    if sample_url:
        rows.append([btn("📺 Sample & Screenshots", url=sample_url, raw=True)])

    links = []
    if channel_url:
        links.append(btn("📢 Channel", url=channel_url, raw=True))
    if support_url:
        links.append(btn("💬 Support", url=support_url, raw=True))
    if links:
        rows.append(links)
    return kb(*rows)


def quality_picker_buttons(token: str, idx: int, episode: str):
    """Quality menu shown before a download starts."""
    from config import QUALITIES
    from autoanime.services.encoder import get_profile

    rows, current = [], []
    for qi, key in enumerate(QUALITIES):
        prof = get_profile(key)
        current.append(btn(f"🎬 {prof.label}", f"adl:{token}:{idx}:{episode}:{qi}",
                           style=SUCCESS, raw=True))
        if len(current) == 2:
            rows.append(current)
            current = []
    if current:
        rows.append(current)
    rows.append([
        btn("📦 All 5 Qualities", f"ada:{token}:{idx}:{episode}", style=PRIMARY, raw=True),
    ])
    rows.append([
        btn("◀ Episodes", f"ae:{token}:{idx}:1", style=DANGER),
        btn("🏠 Home", "home", style=PRIMARY),
    ])
    return kb(*rows)


def _ep_number(ep) -> str:
    if isinstance(ep, dict):
        return str(ep.get("number", "1"))
    return str(getattr(ep, "number", ep))


def episode_list_buttons(token: str, idx: int, episodes: list, page: int = 1,
                         per_page: int = 10, *, fav: bool | None = None,
                         has_range: bool = True):
    """Paginated episode buttons: aq:{token}:{idx}:{episode}, ±100 jumps, range + favorites."""
    total_pages = max(1, (len(episodes) + per_page - 1) // per_page)
    page = max(1, min(page, total_pages))
    start = (page - 1) * per_page
    chunk = episodes[start:start + per_page]
    rows, current = [], []
    for ep in chunk:
        num = _ep_number(ep)
        current.append(btn(f"E{num}", f"aq:{token}:{idx}:{num}", style=PRIMARY, raw=True))
        if len(current) == 5:
            rows.append(current)
            current = []
    if current:
        rows.append(current)

    rows.extend(pager_rows(lambda p: f"ae:{token}:{idx}:{p}", page, total_pages))
    tools = [btn("🔢 Range", f"arng:{token}:{idx}", style=SUCCESS, raw=True)] if has_range else []
    if fav is True:
        tools.append(btn("❤ Remove fav", f"rfav:{token}:{idx}:{page}", style=DANGER, raw=True))
    elif fav is False:
        tools.append(btn("🤍 Add fav", f"afav:{token}:{idx}:{page}", style=SUCCESS, raw=True))
    if tools:
        rows.append(tools)
    rows.append([
        btn("🎬 Latest", f"aq:{token}:{idx}:{_ep_number(chunk[-1]) if chunk else '1'}",
            style=SUCCESS),
        btn("◀ Results", f"as:{token}:1", style=DANGER),
    ])
    return kb(*rows)


def search_result_buttons(token: str, results: list, page: int = 1, per_page: int = 10):
    """Anime search results. Callback: ap:{token}:{idx}, ±100 jumps."""
    total_pages = max(1, (len(results) + per_page - 1) // per_page)
    page = max(1, min(page, total_pages))
    start = (page - 1) * per_page
    rows = []
    for i, r in enumerate(results[start:start + per_page], start + 1):
        title = r.title if hasattr(r, "title") else r.get("title", "?")
        rows.append([btn(f"{i}. {title}"[:54], f"ap:{token}:{i - 1}", style=PRIMARY, raw=True)])
    rows.extend(pager_rows(lambda p: f"as:{token}:{p}", page, total_pages))
    rows.append([btn("🏠 Home", "home", style=DANGER)])
    return kb(*rows)


# ---------------------------------------------------------------------------
# Tube (video-tube source kind) buttons
# ---------------------------------------------------------------------------
def tube_result_buttons(token: str, results: list, page: int = 1, per_page: int = 10):
    """Tube search results. Callbacks: tpick:{token}:{idx}, tsearch:{token}:{page}, ±100 jumps."""
    total_pages = max(1, (len(results) + per_page - 1) // per_page)
    page = max(1, min(page, total_pages))
    start = (page - 1) * per_page
    rows = []
    for i, r in enumerate(results[start:start + per_page], start):
        title = r.title if hasattr(r, "title") else r.get("title", "?")
        src = r.source_name if hasattr(r, "source_name") else r.get("source_name", "")
        label = f"{title} • {src}" if src else str(title)
        rows.append([btn(label[:54], f"tpick:{token}:{i}", style=PRIMARY, raw=True)])
    rows.extend(pager_rows(lambda p: f"tsearch:{token}:{p}", page, total_pages))
    rows.append([btn("🏠 Home", "home", style=DANGER)])
    return kb(*rows)


def tube_quality_buttons(token: str, idx: int):
    """Quality picker for one tube video (5 qualities, all-5, back, home)."""
    from config import QUALITIES
    from autoanime.services.encoder import get_profile

    rows, current = [], []
    for qi, key in enumerate(QUALITIES):
        prof = get_profile(key)
        current.append(btn(f"🎬 {prof.label}", f"tq:{token}:{idx}:{qi}", style=SUCCESS, raw=True))
        if len(current) == 2:
            rows.append(current)
            current = []
    if current:
        rows.append(current)
    rows.append([btn("📦 All 5 Qualities", f"tqa:{token}:{idx}", style=PRIMARY, raw=True)])
    rows.append([
        btn("◀ Results", f"tb:{token}", style=DANGER),
        btn("🏠 Home", "home", style=PRIMARY),
    ])
    return kb(*rows)


def range_quality_buttons(token: str, idx: int, start_ep: str, end_ep: str,
                          selected: list[int] | None = None):
    """Toggle qualities for a range download ('1-12' / 'all')."""
    from config import QUALITIES
    from autoanime.services.encoder import get_profile

    chosen = set(selected or [])
    rows, current = [], []
    for qi, key in enumerate(QUALITIES):
        prof = get_profile(key)
        mark = "✅ " if qi in chosen else ""
        current.append(btn(f"{mark}{prof.label}",
                           f"arq:{token}:{idx}:{start_ep}:{end_ep}:{qi}",
                           style=SUCCESS if qi in chosen else PRIMARY, raw=True))
        if len(current) == 2:
            rows.append(current)
            current = []
    if current:
        rows.append(current)
    rows.append([
        btn("📥 Start Download", f"arr:{token}:{idx}:{start_ep}:{end_ep}", style=SUCCESS, raw=True),
        btn("◀ Episodes", f"ae:{token}:{idx}:1", style=DANGER),
    ])
    return kb(*rows)
