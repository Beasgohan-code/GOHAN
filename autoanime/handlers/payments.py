"""Telegram Stars premium payment handlers."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from autoanime import db as db_module
import config

log = logging.getLogger("autoanime.handlers.payments")


async def premium_cmd(client, message) -> None:
    try:
        await client.send_invoice(
            chat_id=message.chat.id,
            title="Premium",
            description="Premium subscription",
            payload="premium:30",
            currency="XTR",
            prices=[{"label": "Premium", "amount": int(config.PREMIUM_PRICE_STARS)}],
        )
    except Exception as exc:  # noqa: BLE001
        log.exception("send invoice failed: %s", exc)
        await message.reply_text("Could not create invoice.")


async def pre_checkout_handler(client, query) -> None:
    try:
        await query.answer(ok=True)
    except Exception as exc:  # noqa: BLE001
        log.exception("pre-checkout failed: %s", exc)


async def successful_payment_handler(client, message) -> None:
    try:
        sp = getattr(message, "successful_payment", None)
        user_id = message.from_user.id if message.from_user else None
        if not user_id:
            return
        days = 30
        until = (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()
        await db_module.db.set_user_setting(user_id, "premium_until", until)
        await db_module.db.set_user_setting(user_id, "premium", "1")
        await message.reply_text("Premium activated. Thank you!")
    except Exception as exc:  # noqa: BLE001
        log.exception("successful payment handling failed: %s", exc)


async def refunded_payment_handler(client, message) -> None:
    try:
        user_id = message.from_user.id if message.from_user else None
        if not user_id:
            return
        await db_module.db.set_user_setting(user_id, "premium", "0")
        await db_module.db.set_user_setting(user_id, "premium_until", "")
        await message.reply_text("Refund processed.")
    except Exception as exc:  # noqa: BLE001
        log.exception("refund handling failed: %s", exc)
