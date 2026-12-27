#!/usr/bin/env python3
"""
Auto-Anime-Bot — entry point

Rich Telegram UI (wzgram + richgram), anime + manhua scrapers, 5-quality
FFmpeg encoding, live progress, posters, and an automatic new-episode tracker.

Run:   python bot.py
Check: python scripts/selfcheck.py
"""

from __future__ import annotations

import asyncio
import logging
import sys
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer

import config

logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL, logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logging.getLogger("pyrogram").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("autoanime")


def _setup_log_file() -> None:
    """Rotating log file for /getlog (AutoAnimeBot names it AutoAnimeBot.log)."""
    try:
        from logging.handlers import RotatingFileHandler
        from pathlib import Path
        path = Path(config.LOG_FILE) if config.LOG_FILE else Path(config.DATA_DIR) / "AutoAnimeBot.log"
        path.parent.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(path, maxBytes=8 * 1024 * 1024, backupCount=2, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s",
                                               "%Y-%m-%d %H:%M:%S"))
        handler.setLevel(getattr(logging, config.LOG_LEVEL, logging.INFO))
        logging.getLogger().addHandler(handler)
    except Exception as exc:  # noqa: BLE001
        log.warning("log file handler not started: %s", exc)


_setup_log_file()

STARTED_AT = datetime.now(timezone.utc)


def _start_health_server(port: int) -> None:
    class Health(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            import json
            try:
                from autoanime.services.jobs import manager
                from autoanime.services.tracker import tracker
                queue_size = manager.queue_size()
                done = manager.stats["done"]
                failed = manager.stats["failed"]
            except Exception:  # noqa: BLE001
                queue_size = done = failed = 0
                tracker = None
            body = json.dumps({
                "status": "ok",
                "version": config.VERSION,
                "uptime_s": int((datetime.now(timezone.utc) - STARTED_AT).total_seconds()),
                "queue": queue_size,
                "jobs_done": done,
                "jobs_failed": failed,
                "last_tracker_poll": getattr(tracker, "last_check", "—") if tracker else "—",
            }).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    srv = HTTPServer(("0.0.0.0", port), Health)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    log.info("health server on :%s", port)


async def amain() -> None:
    if config.TEST_MODE:
        # TEST_MODE=1: run the mock end-to-end test instead of polling Telegram
        import subprocess
        print("TEST_MODE=1 → running scripts/e2e_test.py with the mock Telegram client")
        raise SystemExit(subprocess.run(
            [sys.executable, str(config.BASE_DIR / "scripts" / "e2e_test.py")]
        ).returncode)

    missing = config.missing_required()
    if missing:
        print("=" * 64)
        print("  Auto-Anime-Bot cannot start — missing configuration:")
        for name in missing:
            print(f"   ✗ {name}")
        print("-" * 64)
        print("  Set them in .env (see .env.example):")
        print("    API_ID / API_HASH  → https://my.telegram.org")
        print("    BOT_TOKEN          → https://t.me/BotFather")
        print("    OWNER_ID           → your numeric Telegram user id")
        print("=" * 64)
        sys.exit(1)

    from wzgram import Client, enums, idle

    from autoanime import db as db_module
    from autoanime.handlers import register
    from autoanime.services.jobs import manager
    from autoanime.services.scheduler import scheduler
    from autoanime.services.tracker import tracker
    import dataset

    await db_module.db.init()

    try:
        missing_fonts = await asyncio.to_thread(dataset.ensure_fonts)
        if missing_fonts:
            log.warning("poster fonts missing (posters will fall back to DejaVu): %s", ", ".join(missing_fonts))
    except Exception as exc:  # noqa: BLE001
        log.warning("font check failed: %s", exc)

    if config.PORT or config.KEEP_ALIVE:
        try:
            from Keep_alive import start as _start_keep_alive
            _start_keep_alive(url=config.KEEP_ALIVE, port=config.PORT)
        except Exception as exc:  # noqa: BLE001
            log.warning("keep-alive not started: %s", exc)
            if config.PORT:
                _start_health_server(config.PORT)

    if config.WEBAPP or config.PORT:
        try:
            import threading
            import uvicorn
            def _run_web():
                uvicorn.run("webapp.main:app", host="0.0.0.0", port=config.PORT or 8080, log_level="info")
            threading.Thread(target=_run_web, daemon=True).start()
            log.info("web app started on :%s", config.PORT or 8080)
        except Exception as exc:  # noqa: BLE001
            log.warning("web app not started: %s", exc)

    app = Client(
        "autoanime",
        api_id=config.API_ID,
        api_hash=config.API_HASH,
        bot_token=config.BOT_TOKEN,
        in_memory=True,
        workers=16,
        parse_mode=enums.ParseMode.HTML,
    )
    register(app)
    manager.attach(app)
    tracker.attach(app)
    scheduler.attach(app)

    await app.start()
    me = await app.get_me()
    log.info("started as @%s — %s v%s", me.username, config.BOT_NAME, config.VERSION)
    log.info("qualities: %s | workers: %s | tracker: %s",
             ", ".join(config.QUALITIES), config.MAX_CONCURRENT_JOBS,
             "on" if config.TRACKER_ENABLED else "off")

    if config.FORCESUB_CHANNEL:
        try:
            await app.resolve_peer(config.FORCESUB_CHANNEL)
        except Exception as exc:  # noqa: BLE001
            log.warning("force-sub channel peer not resolved: %s", exc)

    manager.start()
    tracker.start()
    scheduler.start()
    try:
        await idle()
    finally:
        await scheduler.stop()
        await tracker.stop()
        await manager.stop()
        try:
            await app.stop()
        except Exception:  # noqa: BLE001
            pass


if __name__ == "__main__":
    try:
        asyncio.run(amain())
    except KeyboardInterrupt:
        pass
