"""Optional Telegram user session (Telethon) — AutoAnimeBot / AniwatchTvdl parity.

Used for things a bot account cannot do:
  * create a channel per anime and promote the bot there (separate anime channel)
  * export invite links for private channels
  * upload files as the user (up to 4 GB instead of the 2 GB bot limit)

Everything here needs ``SESSION`` (a Telethon string session).  When it is not
set, every entry point raises ``UserSessionError`` with a clear message so the
handlers can show it to the admin instead of failing silently.
"""

from __future__ import annotations

import asyncio
import logging

import config
from autoanime import db as db_module

log = logging.getLogger("autoanime.session")

_client = None          # adapter or fake in tests
_lock = asyncio.Lock()


class UserSessionError(RuntimeError):
    """Raised when the optional user session is missing or unusable."""


def configured() -> bool:
    return bool(config.SESSION and config.API_ID and config.API_HASH)


def missing_message() -> str:
    if not config.SESSION:
        return ("This needs a Telegram user session. Set <code>SESSION</code> to a Telethon "
                "string session (and API_ID / API_HASH), then restart the bot.")
    if not (config.API_ID and config.API_HASH):
        return "SESSION is set, but <code>API_ID</code> or <code>API_HASH</code> is missing."
    return "The user session is not available."


def set_client(client) -> None:
    """Inject a client adapter (used by tests and by the mock e2e run)."""
    global _client
    _client = client


def reset_client() -> None:
    global _client
    _client = None


def status() -> str:
    if _client is not None:
        return "✅ ready"
    if configured():
        return "✅ SESSION set"
    return "❌ not set (SESSION empty)"


class _TelethonAdapter:
    """Thin wrapper over Telethon so the service is easy to fake in tests."""

    def __init__(self, client):
        self._client = client

    async def create_channel(self, title: str, about: str = "") -> dict:
        from telethon.tl.functions.channels import CreateChannelRequest
        result = await self._client(CreateChannelRequest(title=title[:120], about=about[:250], megagroup=False))
        chat_id = int(f"-100{result.chats[0].id}")
        return {"id": chat_id, "title": title[:120], "username": None}

    async def promote_bot(self, chat_id: int, bot_username: str) -> None:
        from telethon.tl.functions.channels import EditAdminRequest
        from telethon.tl.types import ChatAdminRights
        rights = ChatAdminRights(
            change_info=True, post_messages=True, edit_messages=True, delete_messages=True,
            ban_users=True, invite_users=True, pin_messages=True, add_admins=True,
        )
        await self._client(EditAdminRequest(channel=int(chat_id), user_id=bot_username.lstrip("@"),
                                            admin_rights=rights, rank="Anime Bot"))

    async def export_invite(self, chat_id: int) -> str:
        from telethon.tl.functions.messages import ExportChatInviteRequest
        res = await self._client(ExportChatInviteRequest(peer=int(chat_id)))
        return getattr(res, "link", "") or ""

    async def upload_video(self, chat_id: int, path: str, caption: str = "", thumb: str | None = None):
        kwargs = {"caption": caption or "", "supports_streaming": True}
        if thumb:
            kwargs["thumb"] = thumb
        return await self._client.send_file(int(chat_id), str(path), **kwargs)

    async def close(self) -> None:
        try:
            await self._client.disconnect()
        except Exception:  # noqa: BLE001
            pass


async def get_client():
    """Return the started user-session adapter, or raise a clear error."""
    global _client
    if _client is not None:
        return _client
    if not config.SESSION:
        raise UserSessionError(missing_message())
    if not (config.API_ID and config.API_HASH):
        raise UserSessionError(missing_message())
    async with _lock:
        if _client is not None:
            return _client
        try:
            from telethon import TelegramClient
            from telethon.sessions import StringSession
        except Exception as exc:  # noqa: BLE001
            raise UserSessionError("telethon is not installed (pip install telethon) — needed for SESSION.") from exc
        client = TelegramClient(StringSession(config.SESSION), config.API_ID, config.API_HASH)
        try:
            await client.connect()
            if not await client.is_user_authorized():
                await client.disconnect()
                raise UserSessionError("SESSION is expired or not authorized. Create a new Telethon string session.")
        except UserSessionError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise UserSessionError(f"Could not start the user session: {str(exc)[:160]}") from exc
        _client = _TelethonAdapter(client)
        log.info("user session connected")
        return _client


async def create_anime_channel(client, anime_title: str, *, added_by: int = 0) -> dict:
    """Create a channel for one anime, promote the bot, export an invite link."""
    uc = await get_client()
    title = (anime_title or "Anime").strip()[:120]
    bot_username = config.BOT_USERNAME
    if not bot_username and client is not None:
        try:
            me = await client.get_me()
            bot_username = getattr(me, "username", "") or ""
        except Exception:  # noqa: BLE001
            bot_username = ""
    info = await uc.create_channel(title, about="Anime uploads — powered by " + config.BOT_NAME)
    chat_id = int(info["id"])
    if bot_username:
        try:
            await uc.promote_bot(chat_id, bot_username)
        except Exception as exc:  # noqa: BLE001
            log.warning("promote bot in new channel failed: %s", exc)
    link = ""
    try:
        link = await uc.export_invite(chat_id)
    except Exception as exc:  # noqa: BLE001
        log.warning("invite link export failed: %s", exc)
    await db_module.db.save_anime_channel(title, chat_id, title=title, invite_link=link)
    await db_module.db.set_mapped_channel(title, chat_id, title=title, invite_link=link,
                                           added_by=added_by or config.OWNER_ID)
    return {"chat_id": chat_id, "title": title, "invite_link": link, "username": info.get("username")}


async def ensure_anime_channel(client, anime_title: str, *, added_by: int = 0) -> dict | None:
    """Reuse the anime channel (mapped or auto-created), or create it now."""
    mapped = await db_module.db.get_mapped_channel(anime_title)
    if mapped:
        saved = await db_module.db.get_anime_channel(mapped["anime_key"])
        return {
            "chat_id": int(mapped["chat_id"]),
            "title": mapped.get("title") or anime_title,
            "invite_link": mapped.get("invite_link") or (saved or {}).get("invite_link", ""),
            "username": mapped.get("username") or (saved or {}).get("username"),
        }
    return await create_anime_channel(client, anime_title, added_by=added_by)


async def upload_as_user(chat_id: int, path: str, caption: str = "", thumb: str | None = None):
    """Upload a video/document with the user session (4 GB limit)."""
    uc = await get_client()
    return await uc.upload_video(chat_id, path, caption=caption, thumb=thumb)
