"""Ongoing anime tracker — RSS feeds (SubsPlease by default) → auto job.

Each new feed item matching TRACK_TITLES (or every item when TRACK_ALL=true
or titles are added with /track) becomes a torrent Job: download with aria2c,
encode in the enabled qualities, upload, and post the channel card.
"""

from __future__ import annotations

import asyncio
import logging

import feedparser

import config
from autoanime import db as db_module
from autoanime.services import anilist
from autoanime.services.jobs import Job, manager
from autoanime.ui.cards import tracker_card
from autoanime.ui.send import send_card
from autoanime.utils.formatting import escape, parse_episode_title, parse_quality_from_title

log = logging.getLogger("autoanime.tracker")
db = db_module.db


def _parse_feed(url: str, timeout: float = 25.0) -> list[dict]:
    import requests
    from autoanime.utils.retry import sync_retry

    def fetch():
        r = requests.get(url, timeout=timeout, headers={"User-Agent": "auto-anime-bot/1.0"})
        r.raise_for_status()
        return r.content

    feed = feedparser.parse(sync_retry(fetch, attempts=2, delay=0.6, label="tracker feed"))
    if getattr(feed, "bozo", 0) and not (feed.entries or []):
        log.warning("tracker feed %s is malformed: %s", url, getattr(feed, "bozo_exception", "?"))
    items = []
    for e in feed.entries or []:
        title = e.get("title") or ""
        link = e.get("link") or ""
        magnet = ""
        for enc in e.get("enclosures") or []:
            if "magnet" in str(enc.get("href", "")) or "bittorrent" in str(enc.get("type", "")):
                magnet = enc.get("href") or ""
                break
        if not magnet:
            for ln in e.get("links") or []:
                if str(ln.get("href", "")).startswith("magnet:"):
                    magnet = ln["href"]
                    break
        if not magnet and link.startswith("magnet:"):
            magnet = link
        items.append({
            "title": title,
            "guid": e.get("id") or e.get("guid") or link or title,
            "magnet": magnet,
            "link": link,
            "published": e.get("published") or "",
        })
    return items


def _matches(title: str, tracks: list[str], track_all: bool) -> bool:
    low = title.lower()
    if track_all:
        return True
    if not tracks:
        return False
    return any(t and t.lower() in low for t in tracks)


class OngoingTracker:
    def __init__(self):
        self.task: asyncio.Task | None = None
        self.running = False
        self.last_check: str = "—"
        self.seen_this_run: set[str] = set()

    def start(self) -> None:
        if self.task or not config.TRACKER_ENABLED:
            return
        self.task = asyncio.create_task(self._loop())
        log.info("ongoing tracker started (every %ss)", config.TRACKER_INTERVAL)

    async def stop(self) -> None:
        if self.task:
            self.task.cancel()
            self.task = None

    async def _loop(self) -> None:
        await asyncio.sleep(10)
        while True:
            try:
                await self.check_once()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                log.warning("tracker check failed: %s", exc)
            await asyncio.sleep(max(60, config.TRACKER_INTERVAL))

    async def check_once(self) -> int:
        """Poll every feed once. Returns how many new jobs were queued."""
        try:
            db_tracks = [t["title"] for t in await db.list_tracks()]
        except Exception:
            db_tracks = []
        titles = list({*(config.TRACK_TITLES or []), *db_tracks})
        auto_upload = (await db.get_setting("auto_upload", "1" if config.TRACKER_ENABLED else "0")) == "1"
        if not auto_upload:
            log.info("tracker: auto_upload is off — skipping poll")
            return 0
        track_all = config.TRACK_ALL or (await db.get_setting("track_all", "0")) == "1"
        if not titles and not track_all:
            log.info("tracker: no tracked titles and TRACK_ALL is off — nothing to do")
            return 0

        from datetime import datetime, timezone
        self.last_check = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        queued = 0
        feeds = list(config.RSS_FEEDS) + list(getattr(config, "RSS_FEEDS_EXTRA", []) or [])
        for feed_url in feeds:
            try:
                items = await asyncio.to_thread(_parse_feed, feed_url)
            except Exception as exc:  # noqa: BLE001
                log.warning("tracker: feed failed %s: %s", feed_url, exc)
                continue
            for item in items[:40]:
                if not item["magnet"]:
                    continue
                if not _matches(item["title"], titles, track_all):
                    continue
                key = f"rss:{item['guid']}"[:300]
                if key in self.seen_this_run:
                    continue
                self.seen_this_run.add(key)
                if await db.is_uploaded(key):
                    continue
                parsed = parse_episode_title(item["title"])
                show, season, episode = parsed["show"], parsed["season"], parsed["episode"]
                meta = None
                try:
                    meta = await anilist.search_best_match(show)
                except Exception:  # noqa: BLE001
                    meta = None
                job = Job(
                    kind="torrent",
                    user_id=config.OWNER_ID,
                    chat_id=config.MAIN_CHANNEL or config.OWNER_ID,
                    title=show,
                    season=str(config.TRACK_SEASON or season),
                    episode=episode,
                    url=item["magnet"],
                    source="rss",
                    qualities=list(config.TRACK_QUALITIES or config.QUALITIES),
                    audio="Japanese",
                    synopsis=(meta or {}).get("synopsis", ""),
                    genres=(meta or {}).get("genres", []),
                    score=(meta or {}).get("score"),
                    year=(meta or {}).get("year"),
                    announce=bool(config.MAIN_CHANNEL),
                    extra={"rss_key": key, "source_quality": parse_quality_from_title(item["title"])},
                )
                await db.mark_uploaded(key, show, job.season, episode, "queued")
                await manager.enqueue(job)
                queued += 1
                if config.LOG_CHANNEL:
                    await send_card(
                        self.client, config.LOG_CHANNEL,
                        f"<h3>📡 New episode found</h3><p><b>{escape(show)}</b> — Episode {escape(episode)}</p>"
                        f"<blockquote>{escape(item['title'][:160])}</blockquote>",
                    )
        if queued:
            log.info("tracker queued %d new episode(s)", queued)
        return queued

    client = None

    def attach(self, client) -> None:
        self.client = client


tracker = OngoingTracker()
