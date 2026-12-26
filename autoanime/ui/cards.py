"""Rich UI cards built with richgram (Bot API 10.x rich messages).

Every function returns an HTML string. `richgram.rich_send` renders it as a
native rich message and falls back to classic HTML when the client cannot
render rich blocks.
"""

from __future__ import annotations

from richgram import (
    rich_heading, rich_kv_table, rich_table, rich_note, rich_details,
    rich_hr, rich_footer, rich_list, rich_pre,
)

from config import BOT_NAME, VERSION, MAIN_CHANNEL_URL, SUPPORT_URL, QUALITIES
from autoanime.utils.formatting import escape, progress_bar, truncate, human_size
from autoanime.ui.keys import btn, kb, PRIMARY, SUCCESS, DANGER, DEFAULT, LINK
from autoanime.ui.templates import DIVIDER, SMALL_DIVIDER


def _shell(title: str, body: str, footer: str | None = None) -> str:
    parts = [rich_heading(title, 2), body]
    if footer:
        parts += [rich_hr(), rich_footer(footer)]
    return "".join(parts)


shell = _shell


# ---------------------------------------------------------------- home / help
def home_card(name: str, user_name: str, stats: dict) -> str:
    body = (
        f"<p>Hey <b>{escape(user_name)}</b> 👋 — welcome to <b>{escape(name)}</b>.<br/>"
        "Search anime, download manhua, grab <b>5 qualities</b> of every episode, "
        "make posters, and auto-post new episodes.</p>"
        + rich_kv_table([
            ("🎬 Anime sources", str(stats.get("anime_sources", 0))),
            ("📚 Manga sources", str(stats.get("manga_sources", 0))),
            ("🔞 Tube sources", str(stats.get("tube_sources", 0))),
            ("👥 Users", str(stats.get("users", 0))),
            ("🎞️ Qualities", " · ".join(QUALITIES)),
            ("🤖 Version", VERSION),
        ], headers=["<b>Info</b>", "<b>Value</b>"])
        + rich_details("✨ What can I do?", rich_list([
            "<b>Anime</b> — send any anime name or use /anime",
            "<b>Manhua</b> — /manga &lt;name&gt; (PDF / CBZ)",
            "<b>Tube</b> — /tube &lt;name|url&gt; (yt-dlp + 5 qualities)",
            "<b>Posters</b> — /poster &lt;name&gt; (14 styles)",
            "<b>Schedule</b> — /ongoing (today's releases, IST)",
            "<b>Auto upload</b> — /track &lt;title&gt; or let the tracker work",
        ]))
    )
    return _shell(f"✦ {name} ✦", body, "Fast • Clean • Automated")


def home_buttons():
    return kb(
        [btn("🔍 Search Anime", "hint:anime", style=SUCCESS, raw=True),
         btn("📚 Search Manhua", "hint:manga", style=SUCCESS, raw=True)],
        [btn("🔞 Hentai Tube", "hint:tube", style=SUCCESS, raw=True),
         btn("🎨 Posters", "hint:poster", style=PRIMARY, raw=True)],
        [btn("📅 Ongoing", "ongoing:0", style=PRIMARY, raw=True),
         btn("🗓️ Schedule", "schedule:0", style=PRIMARY, raw=True)],
        [btn("⚙️ Settings", "settings", style=PRIMARY, raw=True)],
        [btn("📖 Help", "help", style=PRIMARY, raw=True),
         btn("📢 Channel", url=MAIN_CHANNEL_URL, style=PRIMARY, raw=True)],
    )


def help_card(commands: list[tuple[str, str]]) -> str:
    rows = [(f"<code>/{c}</code>", escape(d)) for c, d in commands]
    body = (
        "<p>Send an anime name in private chat to search. Commands below:</p>"
        + rich_table(["<b>Command</b>", "<b>What it does</b>"], rows)
        + rich_note("Tip: tap a quality button on any episode card to get that file in private chat.", expandable=True)
    )
    return _shell("📖 Help", body, f"{BOT_NAME} • {SUPPORT_URL}")


def help_buttons():
    return kb(
        [btn("🏠 Home", "home", style=PRIMARY),
         btn("📢 Channel", url=MAIN_CHANNEL_URL, style=PRIMARY)],
    )


# ------------------------------------------------------------------ searching
def search_header(query: str, count: int, providers: int) -> str:
    body = (
        f"<p>Results for <b>“{escape(query)}”</b></p>"
        + rich_kv_table([
            ("🔎 Matches", str(count)),
            ("🌐 Sources searched", str(providers)),
        ])
        + rich_note("Pick a title to see episodes.", expandable=False)
    )
    return _shell("🔍 Anime search", body)


def episode_header(title: str, episodes: int, source: str) -> str:
    body = (
        f"<p><b>{escape(title)}</b></p>"
        + rich_kv_table([
            ("🎞️ Episodes", str(episodes)),
            ("🌐 Source", escape(source)),
        ])
        + rich_note("Pick an episode, then choose a quality.", expandable=False)
    )
    return _shell("📺 Episode list", body)


def quality_header(title: str, episode: str, season: str = "1") -> str:
    rows = []
    for i, key in enumerate(QUALITIES):
        rows.append((f"<b>{escape(key)}</b>", _quality_note(key)))
    body = (
        f"<p><b>{escape(title)}</b> — <b>Season {escape(season)} · Episode {escape(episode)}</b></p>"
        + rich_table(["<b>Quality</b>", "<b>Details</b>"], rows)
        + rich_note("Choose one quality, or download all 5 in one job.", expandable=True)
    )
    return _shell("🎚️ Choose quality", body)


def _quality_note(key: str) -> str:
    from autoanime.services.encoder import get_profile
    p = get_profile(key)
    return f"{p.height}p · {p.vcodec} · CRF {p.crf} · {p.audio_bitrate} AAC"


# -------------------------------------------------------------- episode cards
def progress_card(*, title: str, episode: str, stage: str, percent: float,
                  rows: list[tuple[str, str]], extra_note: str | None = None) -> str:
    bar = progress_bar(percent, 16)
    body = (
        f"<p><b>{escape(title)}</b> — Episode <b>{escape(episode)}</b></p>"
        + rich_pre(f"{bar} {percent:5.1f}%   {escape(stage)}")
        + rich_kv_table(rows)
    )
    if extra_note:
        body += rich_note(escape(extra_note), expandable=True)
    return _shell("⚙️ Processing", body)


def done_card(*, title: str, season: str, episode: str, files: list[dict],
              synopsis: str = "", ep_key: str = "", channel_url: str = MAIN_CHANNEL_URL,
              support_url: str = SUPPORT_URL) -> str:
    rows = []
    for f in files:
        ok = "✅" if f.get("ok") else "❌"
        rows.append((
            f"{ok} <b>{escape(f.get('label', '?'))}</b>",
            escape(human_size(f.get("size"))) if f.get("ok") else escape(str(f.get("error", "failed"))[:60]),
        ))
    body = (
        f"<p><b>✦ {escape(title)} ✦</b><br/>Season <b>{escape(season)}</b> · Episode <b>{escape(episode)}</b></p>"
        + rich_table(["<b>Quality</b>", "<b>File</b>"], rows)
    )
    if synopsis:
        body += rich_note(f"“{escape(truncate(synopsis, 360))}”", expandable=True)
    body += rich_kv_table([("🎁 How to get", "Tap a quality button on this card — the file arrives in your private chat.")])
    return _shell("✅ Upload complete", body, f"{BOT_NAME} • {channel_url}")


def done_buttons(ep_key: str, available: list[int], channel_url: str = MAIN_CHANNEL_URL,
                 support_url: str = SUPPORT_URL):
    from autoanime.ui.templates import episode_card_buttons
    return episode_card_buttons(ep_key, available, channel_url, support_url)


# ------------------------------------------------------------- info / settings
def sources_card(manga_count: int, anime_names: list[str], manga_names: list[str],
                 tube_names: list[str] | None = None) -> str:
    tube_names = tube_names or []
    pairs = [
        ("🎬 Anime sources", f"<b>{len(anime_names)}</b>"),
        ("📚 Manga sources", f"<b>{manga_count}</b>"),
    ]
    if tube_names:
        pairs.append(("🔞 Tube sources", f"<b>{len(tube_names)}</b>"))
    body = (
        rich_kv_table(pairs)
        + rich_details(f"🎬 Anime sources ({len(anime_names)})",
                       rich_list([escape(n) for n in anime_names]))
        + rich_details(f"📚 Manga sources ({manga_count})",
                       rich_list([escape(n) for n in manga_names[:60]]))
    )
    if tube_names:
        body += rich_details(f"🔞 Tube sources ({len(tube_names)})",
                             rich_list([escape(n) for n in tube_names]))
    return _shell("🌐 Sources", body)


def settings_card(title: str, pairs: list[tuple[str, str]], note: str | None = None) -> str:
    body = rich_kv_table(pairs)
    if note:
        body += rich_note(escape(note), expandable=True)
    return _shell(title, body)


def stats_card(pairs: list[tuple[str, str]]) -> str:
    return _shell("📊 Stats", rich_kv_table(pairs))


def schedule_card(day_label: str, items: list[tuple[str, str, str]]) -> str:
    if not items:
        body = rich_note("No releases found for this day.")
    else:
        rows = [[escape(t), escape(title), f"EP {escape(ep)}"] for t, title, ep in items]
        body = rich_table(["<b>IST</b>", "<b>Title</b>", "<b>Episode</b>"], rows)
    return _shell(f"🗓️ Schedule — {escape(day_label)}", body)


def tracker_card(tracks: list[dict], track_all: bool) -> str:
    if tracks:
        body = rich_list([f"<b>{escape(t['title'])}</b>" for t in tracks])
    else:
        body = rich_note("No titles tracked yet. Use /track &lt;title&gt;.")
    body += rich_kv_table([("📡 Track all feed items", "Yes" if track_all else "No")])
    return _shell("📡 Ongoing tracker", body)


def fsub_card(channel_url: str, channel_title: str = "our channel") -> str:
    return _shell(
        "🔒 Join required",
        f"<p>Please join <b>{escape(channel_title)}</b> to use this bot.</p>"
        + rich_note("Tap the button below, join, then press “✅ I Joined”."),
    )


def fsub_buttons(channel_url: str):
    return kb(
        [btn("📢 Join Channel", url=channel_url, style=SUCCESS, raw=True)],
        [btn("✅ I Joined", "fsub:check", style=PRIMARY, raw=True)],
    )


def banned_card() -> str:
    return _shell("🚫 Access blocked", "<p>You are banned from using this bot.</p>")


def poster_card(title: str, style_label: str, art_label: str, style_id: int) -> str:
    body = (
        f"<p><b>{escape(title)}</b></p>"
        + rich_kv_table([
            ("🎨 Style", escape(style_label)),
            ("🖼️ Art", escape(art_label)),
            ("🔢 Style id", f"{style_id} / 14"),
        ])
        + rich_note("Use ◀ ▶ to change style, or 🖼 to cycle posters / banners.")
    )
    return _shell("🎨 Anime poster", body)


def poster_buttons(token: str, style_id: int):
    return kb(
        [btn("◀ Style", f"pstyle:{token}:{(style_id - 2) % 14 + 1}", style=PRIMARY),
         btn(f"🎨 {style_id}/14", "noop", style=DEFAULT),
         btn("Style ▶", f"pstyle:{token}:{style_id % 14 + 1}", style=PRIMARY)],
        [btn("🖼 Next Art", f"part:{token}", style=SUCCESS, raw=True),
         btn("📁 PNG File", f"ppng:{token}", style=SUCCESS, raw=True)],
        [btn("🏠 Home", "home", style=DANGER)],
    )


# ----------------------------------------------------------------------- manga
def manga_card() -> str:
    return ""


def manga_search_header(query: str, count: int) -> str:
    body = (
        f"<p>Manhua / manga results for <b>“{escape(query)}”</b></p>"
        + rich_kv_table([("📚 Matches", str(count))])
        + rich_note("Pick a title to open its chapter list.")
    )
    return _shell("📚 Manhua search", body)


def manga_chapters_header(title: str, source: str, count: int) -> str:
    body = (
        f"<p><b>{escape(title)}</b></p>"
        + rich_kv_table([("🌐 Source", escape(source)), ("📖 Chapters", str(count))])
        + rich_note("Pick a chapter. The bot builds a PDF or CBZ for you.")
    )
    return _shell("📖 Chapters", body)


# ------------------------------------------------------------------ tube cards
def tube_search_header(query: str, count: int) -> str:
    body = (
        f"<p>Tube results for <b>“{escape(query)}”</b></p>"
        + rich_kv_table([("🔎 Matches", str(count))])
        + rich_note("Pick a video, then choose a quality. Download runs through yt-dlp.")
    )
    return _shell("🔞 Tube search", body)


def tube_header(title: str, source: str, ext: str = "") -> str:
    pairs = [("🌐 Source", escape(source or "yt-dlp"))]
    if ext:
        pairs.append(("🎞️ Stream", escape(ext)))
    body = f"<p><b>{escape(title)}</b></p>" + rich_kv_table(pairs)
    return _shell("🔞 Tube video", body)


def tube_quality_header(title: str, source: str) -> str:
    rows = [(f"<b>{escape(key)}</b>", _quality_note(key)) for key in QUALITIES]
    body = (
        f"<p><b>{escape(title)}</b> — <b>{escape(source or 'yt-dlp')}</b></p>"
        + rich_table(["<b>Quality</b>", "<b>Details</b>"], rows)
        + rich_note("Choose one quality, or download all 5 in one job.")
    )
    return _shell("🎚️ Choose quality", body)


def parse_progress_line(stage_i: int = 0, total: int = 5) -> str:
    return progress_bar(stage_i / max(1, total) * 100)


def series_header(title: str, source: str, ep_count: int, meta: dict | None = None) -> str:
    """Anime detail header shown above the episode buttons."""
    pairs = [("🌐 Source", escape(source)), ("🎞️ Episodes", str(ep_count))]
    if meta:
        if meta.get("score"):
            pairs.append(("⭐ Score", f"{float(meta['score']) / 10:.1f} / 10"))
        if meta.get("year"):
            pairs.append(("📅 Year", escape(meta["year"])))
        if meta.get("format"):
            pairs.append(("📼 Format", escape(meta["format"])))
        if meta.get("status"):
            pairs.append(("📶 Status", escape(meta["status"])))
        if meta.get("genres"):
            pairs.append(("🏷️ Genres", escape(", ".join(meta["genres"][:4]))))
    body = f"<p><b>{escape(title)}</b></p>" + rich_kv_table(pairs)
    if meta and meta.get("synopsis"):
        body += rich_note(f"“{escape(truncate(meta['synopsis'], 320))}”", expandable=True)
    body += rich_note("Pick an episode, then choose a quality.", expandable=False)
    return _shell("🎬 Anime details", body)


def prompt_card(title: str, body: str) -> str:
    return _shell(title, f"<p>{body}</p>" + rich_note("Send the text in this chat.", expandable=False))


def simple_card(title: str, body: str, footer: str | None = None) -> str:
    return _shell(title, f"<p>{body}</p>", footer)
