"""Channel helpers shared by mapped channels, force-sub and poster channels."""

from __future__ import annotations

import html
import logging
import re
from urllib.parse import urlparse

log = logging.getLogger("autoanime.channels")


class ChannelError(RuntimeError):
    """Channel check failed; the message is safe to show to the user."""


def parse_channel_ref(text: str):
    """'@name' / 't.me/name' / 't.me/c/123/4' / '-1001234567890' -> id or username.

    Returns None when the text is not a single channel reference.
    """
    parts = (text or "").strip().split()
    if len(parts) != 1:
        return None
    t = parts[0].strip()
    if re.fullmatch(r"-?\d{5,}", t):
        return int(t)
    m = re.match(r"^(?:https?://)?(?:t|telegram)\.me/c/(\d+)", t, re.I)
    if m:
        return int("-100" + m.group(1))
    m = re.match(r"^(?:https?://)?(?:t|telegram)\.me/([A-Za-z][\w]{3,})", t, re.I)
    if m and m.group(1).lower() not in ("joinchat", "addlist", "s"):
        return m.group(1)
    m = re.fullmatch(r"@?([A-Za-z][\w]{3,})", t)
    return m.group(1) if m else None


def _status_value(status) -> str:
    value = getattr(status, "value", status)
    text = str(value or "").lower()
    if "." in text:
        text = text.rsplit(".", 1)[-1]
    return text


def _is_channel(chat) -> bool:
    ctype = getattr(chat, "type", None)
    text = str(getattr(ctype, "value", ctype) or "").lower()
    return text.endswith("channel") or text == "channel"


def channel_link(info: dict | None) -> str:
    if not info:
        return ""
    username = (info.get("username") or "").lstrip("@")
    if username:
        return f"https://t.me/{username}"
    return info.get("invite_link") or info.get("link") or ""


async def bot_is_admin(client, chat_id: int) -> tuple[bool, str]:
    try:
        member = await client.get_chat_member(int(chat_id), "me")
    except Exception as exc:  # noqa: BLE001
        return False, ("I am not in that channel. Add me as an admin (with post rights), "
                       f"then try again. ({str(exc)[:100]})")
    status = _status_value(getattr(member, "status", None))
    if status in ("administrator", "creator", "owner"):
        return True, ""
    return False, "I am in that channel, but I am not an admin. Make me an admin with post rights."


async def user_can_post(client, chat_id: int, user_id: int) -> tuple[bool, str]:
    try:
        member = await client.get_chat_member(int(chat_id), int(user_id))
    except Exception:  # noqa: BLE001
        return False, "You are not an admin of that channel. Only its admins can use it here."
    status = _status_value(getattr(member, "status", None))
    if status in ("creator", "owner", "administrator"):
        return True, ""
    return False, "You must be the channel owner or an admin to use that channel."


async def resolve_channel(client, ref, *, user_id: int | None = None,
                          require_user_admin: bool = False) -> dict:
    """Look up a channel, check the bot is an admin (and optionally the user).

    Returns {"id", "title", "username", "invite_link", "link"} or raises ChannelError.
    """
    try:
        chat = await client.get_chat(ref)
    except Exception as exc:  # noqa: BLE001
        raise ChannelError("I can't find that channel. Add me as an admin first, then send its "
                           f"@username, its link or its numeric id. ({str(exc)[:80]})") from exc
    if not _is_channel(chat):
        raise ChannelError("That is not a channel. Only channels can be added.")
    chat_id = int(getattr(chat, "id", 0) or 0)
    title = getattr(chat, "title", None) or str(ref)
    ok, err = await bot_is_admin(client, chat_id)
    if not ok:
        raise ChannelError(f"{html.escape(title)}: {html.escape(err)}")
    if require_user_admin and user_id:
        ok_u, err_u = await user_can_post(client, chat_id, user_id)
        if not ok_u:
            raise ChannelError(f"{html.escape(title)}: {html.escape(err_u)}")
    username = getattr(chat, "username", None) or ""
    invite = getattr(chat, "invite_link", None) or ""
    if isinstance(invite, str) and invite:
        invite = invite
    else:
        invite = ""
    if not username and not invite:
        try:
            created = await client.create_chat_invite_link(chat_id)
            invite = getattr(created, "invite_link", None) or ""
        except Exception:  # noqa: BLE001
            invite = ""
    info = {"id": chat_id, "title": title, "username": username, "invite_link": invite}
    info["link"] = channel_link(info)
    return info


# ---------------------------------------------------------------- buttons ---
def _norm_url(u: str) -> str | None:
    u = (u or "").strip()
    if u.startswith("@") and len(u) > 4:
        u = "https://t.me/" + u[1:]
    elif re.match(r"^(t|telegram)\.me/", u, re.I):
        u = "https://" + u
    elif not re.match(r"^[a-z][a-z0-9+.\-]*://", u, re.I) and "." in u and " " not in u:
        u = "https://" + u
    p = urlparse(u)
    if p.scheme == "tg":
        return u if p.netloc else None
    if p.scheme not in ("http", "https") or "." not in p.netloc or " " in u:
        return None
    return u


MAX_ROWS, MAX_PER_ROW = 10, 4


def parse_post_buttons(text: str) -> tuple[list[list[tuple[str, str]]], list[str]]:
    """'Watch - https://a | Join - t.me/x' per line -> (rows of (label, url), problems)."""
    rows: list[list[tuple[str, str]]] = []
    errors: list[str] = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line:
            continue
        row = []
        for part in re.split(r"\s+\|\s+", line):
            m = re.match(r"^(.*\S)\s+[-–—]\s+(\S+)$", part.strip())
            url = _norm_url(m.group(2)) if m else None
            if not m or not url:
                errors.append(line if len(line) < 60 else line[:57] + "…")
                row = []
                break
            label = m.group(1).strip()
            if len(label) > 60:
                errors.append(label[:40] + "… (button text is too long)")
                row = []
                break
            row.append((label, url))
        if row:
            if len(row) > MAX_PER_ROW:
                errors.append(f"max {MAX_PER_ROW} buttons in one row")
            else:
                rows.append(row)
    if len(rows) > MAX_ROWS:
        errors.append(f"max {MAX_ROWS} rows of buttons")
    return rows, errors


def buttons_markup(rows: list[list[tuple[str, str]]]):
    if not rows:
        return None
    from autoanime.ui.keys import btn, kb
    return kb(*[[btn(label, url=url, raw=True) for label, url in row] for row in rows])
