"""Small retry helpers for flaky network calls (tracker, scrapers, downloads)."""

from __future__ import annotations

import asyncio
import logging
import time

log = logging.getLogger("autoanime.retry")


async def async_retry(fn, *args, attempts: int = 3, delay: float = 0.7,
                      backoff: float = 2.0, retry_on: tuple[type[BaseException], ...] = (Exception,),
                      label: str = "", **kwargs):
    """Call ``fn(*args, **kwargs)`` (sync or async) up to ``attempts`` times.

    Re-raises the last error when every attempt fails.
    """
    wait = max(0.0, float(delay))
    last_exc: BaseException | None = None
    for n in range(1, max(1, int(attempts)) + 1):
        try:
            res = fn(*args, **kwargs)
            if asyncio.iscoroutine(res):
                res = await res
            return res
        except retry_on as exc:  # type: ignore[misc]
            last_exc = exc
            if n >= attempts:
                break
            log.info("retry %s/%s %s after error: %s", n, attempts, label or getattr(fn, "__name__", "call"), exc)
            if wait:
                await asyncio.sleep(wait)
            wait *= max(1.0, float(backoff))
    assert last_exc is not None
    raise last_exc


def sync_retry(fn, *args, attempts: int = 3, delay: float = 0.7, backoff: float = 2.0,
               retry_on: tuple[type[BaseException], ...] = (Exception,), label: str = "", **kwargs):
    """Blocking variant used inside ``asyncio.to_thread`` workers."""
    wait = max(0.0, float(delay))
    last_exc: BaseException | None = None
    for n in range(1, max(1, int(attempts)) + 1):
        try:
            return fn(*args, **kwargs)
        except retry_on as exc:  # type: ignore[misc]
            last_exc = exc
            if n >= attempts:
                break
            log.info("retry %s/%s %s after error: %s", n, attempts, label or getattr(fn, "__name__", "call"), exc)
            if wait:
                time.sleep(wait)
            wait *= max(1.0, float(backoff))
    assert last_exc is not None
    raise last_exc
