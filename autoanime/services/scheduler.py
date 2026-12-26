"""Daily scheduler: 00:30 IST schedule post + 02:01 IST everyday restart.

Ported from kaif-00z/AutoAnimeBot (functions/schedule.py): SEND_SCHEDULE and
RESTART_EVERDAY env switches.  Times are IST (SCHEDULE_IST_OFFSET, default
+5:30).  The pure helpers (ist_now / next_run / due_actions) are unit-tested
without sleeping or restarting anything.
"""

from __future__ import annotations

import asyncio
import logging
import os
import sys
from datetime import datetime, timedelta, timezone

import config

log = logging.getLogger("autoanime.scheduler")

SCHEDULE_HHMM = (0, 30)   # daily schedule post
RESTART_HHMM = (2, 1)     # everyday restart


def _tz():
    return timezone(timedelta(hours=float(config.SCHEDULE_IST_OFFSET or 5.5)))


def ist_now(now_utc: datetime | None = None) -> datetime:
    base = now_utc or datetime.now(timezone.utc)
    if base.tzinfo is None:
        base = base.replace(tzinfo=timezone.utc)
    return base.astimezone(_tz())


def next_run(now_utc: datetime, hour: int, minute: int) -> datetime:
    """Next UTC datetime when local (IST) wall clock reaches hour:minute."""
    local = ist_now(now_utc)
    target = local.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if target <= local:
        target += timedelta(days=1)
    return target.astimezone(timezone.utc)


def due_actions(now_utc: datetime, state: dict, *, send_schedule: bool | None = None,
                restart: bool | None = None) -> list[str]:
    """Return the actions due at now_utc and update `state` (once per day).

    state = {"date": "YYYY-MM-DD", "done": ["schedule", "restart"]}
    The action is due from its wall-clock time until local midnight, once a day.
    """
    do_sched = config.SEND_SCHEDULE if send_schedule is None else send_schedule
    do_restart = config.RESTART_EVERDAY if restart is None else restart
    local = ist_now(now_utc)
    day = local.strftime("%Y-%m-%d")
    if state.get("date") != day:
        state.clear()
        state.update({"date": day, "done": []})
    actions: list[str] = []
    hm = (local.hour, local.minute)
    if do_sched and "schedule" not in state["done"] and hm >= SCHEDULE_HHMM:
        actions.append("schedule")
        state["done"].append("schedule")
    if do_restart and "restart" not in state["done"] and hm >= RESTART_HHMM:
        actions.append("restart")
        state["done"].append("restart")
    return actions


class DailyScheduler:
    def __init__(self):
        self.client = None
        self.task: asyncio.Task | None = None
        self.state: dict = {}
        self.last_actions: list[str] = []

    def attach(self, client) -> None:
        self.client = client

    def enabled(self) -> bool:
        return bool(config.SEND_SCHEDULE or config.RESTART_EVERDAY)

    def start(self) -> None:
        if self.task or not self.enabled():
            return
        self.task = asyncio.create_task(self._loop())
        log.info("daily scheduler started (schedule=%s restart=%s)",
                 config.SEND_SCHEDULE, config.RESTART_EVERDAY)

    async def stop(self) -> None:
        if self.task:
            self.task.cancel()
            self.task = None

    async def _loop(self) -> None:
        while True:
            try:
                await self.run_due()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                log.warning("scheduler tick failed: %s", exc)
            await asyncio.sleep(30)

    async def run_due(self, now_utc: datetime | None = None) -> list[str]:
        actions = due_actions(now_utc or datetime.now(timezone.utc), self.state)
        for action in actions:
            if action == "schedule":
                await self._post_schedule()
            elif action == "restart":
                self._restart()
        self.last_actions = actions
        return actions

    async def _post_schedule(self) -> None:
        if not self.client or not config.MAIN_CHANNEL:
            return
        try:
            from autoanime.services import anilist
            from autoanime.ui import cards
            from autoanime.ui.send import send_card
            data = await anilist.airing_schedule(0)
            items = [(it["time"], it["title"], it["episode"]) for it in data["items"]]
            html = cards.schedule_card(data["label"], items)
            msg = await send_card(self.client, config.MAIN_CHANNEL, html)
            if msg is not None:
                try:
                    await self.client.pin_chat_message(config.MAIN_CHANNEL, msg.id, disable_notification=True)
                except Exception:  # noqa: BLE001
                    pass
        except Exception as exc:  # noqa: BLE001
            log.warning("schedule post failed: %s", exc)

    def _restart(self) -> None:
        if config.TEST_MODE:
            log.info("RESTART_EVERDAY due — skipped in TEST_MODE")
            return
        log.info("RESTART_EVERDAY due — restarting now")
        try:
            os.execv(sys.executable, [sys.executable] + sys.argv)
        except Exception as exc:  # noqa: BLE001
            log.error("daily restart failed: %s", exc)


scheduler = DailyScheduler()
