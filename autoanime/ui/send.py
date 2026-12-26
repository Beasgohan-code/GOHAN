"""Send / edit rich messages and live progress panels."""

from __future__ import annotations

import logging
import time

from richgram import rich_send, rich_edit

log = logging.getLogger("autoanime.ui")


async def send_card(client, chat_id: int, html: str, reply_markup=None,
                    *, reply_to: int | None = None):
    """Send a rich (or classic HTML fallback) message. Never raises."""
    try:
        return await rich_send(
            client, chat_id, html,
            reply_markup=reply_markup,
            reply_to_message_id=reply_to,
        )
    except Exception as exc:  # noqa: BLE001
        log.warning("send_card failed on %s: %s", chat_id, exc)
        try:
            return await client.send_message(chat_id, "⚠️ Could not render this card.", reply_markup=reply_markup)
        except Exception:
            return None


async def edit_card(client, chat_id: int, message_id: int, html: str, reply_markup=None) -> None:
    """Edit a rich/HTML card in place. Never raises."""
    try:
        await rich_edit(client, chat_id=chat_id, message_id=message_id,
                        html_text=html, reply_markup=reply_markup)
    except Exception as exc:  # noqa: BLE001
        log.debug("edit_card failed: %s", exc)


async def answer_cb(callback, text: str | None = None, alert: bool = False) -> None:
    try:
        await callback.answer(text, show_alert=alert)
    except Exception:
        pass


class LivePanel:
    """A message edited in place while a long job runs (throttled)."""

    def __init__(self, client, chat_id: int, html: str, reply_markup=None,
                 min_interval: float = 3.0):
        self.client = client
        self.chat_id = chat_id
        self.html = html
        self.reply_markup = reply_markup
        self.message = None
        self.message_id: int | None = None
        self.min_interval = min_interval
        self._last_at = 0.0
        self._last_html = ""

    async def start(self, html: str | None = None, reply_markup=None):
        if html:
            self.html = html
        if reply_markup is not None:
            self.reply_markup = reply_markup
        self.message = await send_card(self.client, self.chat_id, self.html, self.reply_markup)
        if self.message is not None:
            self.message_id = getattr(self.message, "id", None)
        self._last_html = self.html
        self._last_at = time.monotonic()
        return self.message

    async def update(self, html: str, *, force: bool = False, reply_markup=None) -> None:
        if html == self._last_html and not force:
            return
        now = time.monotonic()
        if not force and now - self._last_at < self.min_interval:
            return
        self._last_at = now
        self._last_html = html
        self.html = html
        if reply_markup is not None:
            self.reply_markup = reply_markup
        if self.message_id is None:
            await self.start(html, reply_markup)
            return
        await edit_card(self.client, self.chat_id, self.message_id, html, self.reply_markup)

    async def finish(self, html: str | None = None, reply_markup=None) -> None:
        await self.update(html or self.html, force=True, reply_markup=reply_markup)
