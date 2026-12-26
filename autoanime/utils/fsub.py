"""Force-subscription check."""

from __future__ import annotations

import config


async def is_subscribed(client, user_id: int) -> bool:
    channel = config.FORCESUB_CHANNEL
    if not channel:
        return True
    try:
        member = await client.get_chat_member(channel, int(user_id))
        status = getattr(member, "status", None)
        value = getattr(status, "value", status)
        return str(value).lower() not in ("left", "kicked", "banned")
    except Exception:  # noqa: BLE001 — never lock users out on a check error
        return True


def channel_link() -> str:
    return config.FORCESUB_CHANNEL_LINK or config.MAIN_CHANNEL_URL
