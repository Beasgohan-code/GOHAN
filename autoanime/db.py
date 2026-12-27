"""SQLite storage (no external database needed).

Tables: users, admins, settings, user_settings, files (button file store),
uploads (tracker de-duplication), tracks (followed anime titles),
favorites, mapped_channels, fsub_channels, fsub_requests, anime_channels,
user_channels (poster channels).
"""

from __future__ import annotations

import asyncio
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT,
    first_name TEXT,
    joined_at TEXT,
    last_seen TEXT,
    banned INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS admins (user_id INTEGER PRIMARY KEY);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS user_settings (
    user_id INTEGER, key TEXT, value TEXT, PRIMARY KEY (user_id, key)
);
CREATE TABLE IF NOT EXISTS files (
    ep_key TEXT, quality TEXT, chat_id INTEGER, message_id INTEGER,
    file_id TEXT, size INTEGER, created_at TEXT, PRIMARY KEY (ep_key, quality)
);
CREATE TABLE IF NOT EXISTS uploads (
    key TEXT PRIMARY KEY, title TEXT, season TEXT, episode TEXT,
    quality TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS tracks (
    id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT UNIQUE,
    chat_id INTEGER, added_by INTEGER, created_at TEXT
);
CREATE TABLE IF NOT EXISTS favorites (
    id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
    provider TEXT, anime_id TEXT, title TEXT, created_at TEXT,
    UNIQUE(user_id, provider, anime_id)
);
CREATE TABLE IF NOT EXISTS mapped_channels (
    chat_id INTEGER PRIMARY KEY, title TEXT, username TEXT,
    invite_link TEXT, added_by INTEGER, created_at TEXT
);
CREATE TABLE IF NOT EXISTS mapped_anime (
    anime_key TEXT, chat_id INTEGER, created_at TEXT,
    PRIMARY KEY (anime_key, chat_id)
);
CREATE TABLE IF NOT EXISTS fsub_channels (
    chat_id INTEGER PRIMARY KEY, title TEXT, username TEXT,
    invite_link TEXT, mode TEXT DEFAULT 'off', added_at TEXT
);
CREATE TABLE IF NOT EXISTS fsub_requests (
    chat_id INTEGER, user_id INTEGER, requested_at TEXT,
    PRIMARY KEY (chat_id, user_id)
);
CREATE TABLE IF NOT EXISTS anime_channels (
    anime_key TEXT PRIMARY KEY, chat_id INTEGER, title TEXT,
    username TEXT, invite_link TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS user_channels (
    user_id INTEGER, chat_id INTEGER, title TEXT, username TEXT,
    invite_link TEXT, created_at TEXT, PRIMARY KEY (user_id, chat_id)
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    def __init__(self, path: str | Path):
        self.path = str(path)
        self._write_lock = threading.Lock()
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------- internals
    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def _run(self, fn, *args):
        def work():
            conn = self._connect()
            try:
                with conn:
                    return fn(conn, *args)
            finally:
                conn.close()
        return asyncio.to_thread(work)

    # ---------------------------------------------------------------- setup
    async def init(self) -> None:
        def work(conn):
            conn.executescript(_SCHEMA)
        await self._run(work)

    # ---------------------------------------------------------------- users
    async def add_user(self, user_id: int, username: str | None = None,
                       first_name: str | None = None) -> None:
        def work(conn):
            conn.execute(
                """INSERT INTO users (id, username, first_name, joined_at, last_seen)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET
                       username = excluded.username,
                       first_name = excluded.first_name,
                       last_seen = excluded.last_seen""",
                (int(user_id), username, first_name, _now(), _now()),
            )
        await self._run(work)

    async def get_user(self, user_id: int) -> dict | None:
        def work(conn):
            row = conn.execute("SELECT * FROM users WHERE id = ?", (int(user_id),)).fetchone()
            return dict(row) if row else None
        return await self._run(work)

    async def count_users(self) -> int:
        def work(conn):
            return conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        return await self._run(work)

    async def all_user_ids(self) -> list[int]:
        def work(conn):
            return [r[0] for r in conn.execute("SELECT id FROM users").fetchall()]
        return await self._run(work)

    async def set_banned(self, user_id: int, banned: bool = True) -> None:
        def work(conn):
            conn.execute("UPDATE users SET banned = ? WHERE id = ?",
                         (1 if banned else 0, int(user_id)))
            if not banned:
                pass
        await self._run(work)

    async def ensure_user_row(self, user_id: int) -> None:
        def work(conn):
            conn.execute("INSERT OR IGNORE INTO users (id, joined_at, last_seen) VALUES (?, ?, ?)",
                         (int(user_id), _now(), _now()))
        await self._run(work)

    async def is_banned(self, user_id: int) -> bool:
        def work(conn):
            row = conn.execute("SELECT banned FROM users WHERE id = ?", (int(user_id),)).fetchone()
            return bool(row and row[0])
        return await self._run(work)

    # --------------------------------------------------------------- admins
    async def add_admin(self, user_id: int) -> None:
        await self._run(lambda c, u: c.execute("INSERT OR IGNORE INTO admins (user_id) VALUES (?)", (u,)), int(user_id))

    async def remove_admin(self, user_id: int) -> None:
        await self._run(lambda c, u: c.execute("DELETE FROM admins WHERE user_id = ?", (u,)), int(user_id))

    async def list_admins(self) -> list[int]:
        def work(conn):
            return [r[0] for r in conn.execute("SELECT user_id FROM admins").fetchall()]
        return await self._run(work)

    # ------------------------------------------------------------- settings
    async def get_setting(self, key: str, default: str | None = None) -> str | None:
        def work(conn):
            row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
            return row[0] if row else default
        return await self._run(work)

    async def set_setting(self, key: str, value: str) -> None:
        def work(conn):
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, str(value)),
            )
        await self._run(work)

    async def all_settings(self) -> dict:
        def work(conn):
            return {r[0]: r[1] for r in conn.execute("SELECT key, value FROM settings").fetchall()}
        return await self._run(work)

    async def get_user_setting(self, user_id: int, key: str, default: str | None = None) -> str | None:
        def work(conn):
            row = conn.execute(
                "SELECT value FROM user_settings WHERE user_id = ? AND key = ?",
                (int(user_id), key),
            ).fetchone()
            return row[0] if row else default
        return await self._run(work)

    async def set_user_setting(self, user_id: int, key: str, value: str) -> None:
        def work(conn):
            conn.execute(
                "INSERT INTO user_settings (user_id, key, value) VALUES (?, ?, ?) "
                "ON CONFLICT(user_id, key) DO UPDATE SET value = excluded.value",
                (int(user_id), key, str(value)),
            )
        await self._run(work)

    # ------------------------------------------------------- file store
    async def save_file(self, ep_key: str, quality: str, chat_id: int,
                        message_id: int, file_id: str | None, size: int) -> None:
        def work(conn):
            conn.execute(
                """INSERT INTO files (ep_key, quality, chat_id, message_id, file_id, size, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(ep_key, quality) DO UPDATE SET
                       chat_id = excluded.chat_id, message_id = excluded.message_id,
                       file_id = excluded.file_id, size = excluded.size,
                       created_at = excluded.created_at""",
                (ep_key, quality, int(chat_id), int(message_id), file_id, int(size), _now()),
            )
        await self._run(work)

    async def get_file(self, ep_key: str, quality: str) -> dict | None:
        def work(conn):
            row = conn.execute(
                "SELECT * FROM files WHERE ep_key = ? AND quality = ?", (ep_key, quality)
            ).fetchone()
            return dict(row) if row else None
        return await self._run(work)

    async def get_files(self, ep_key: str) -> list[dict]:
        def work(conn):
            rows = conn.execute("SELECT * FROM files WHERE ep_key = ?", (ep_key,)).fetchall()
            return [dict(r) for r in rows]
        return await self._run(work)


    # ----------------------------------------------------------- favorites
    async def add_favorite(self, user_id: int, provider: str, anime_id: str,
                           title: str) -> None:
        def work(conn):
            conn.execute(
                """INSERT INTO favorites (user_id, provider, anime_id, title, created_at)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(user_id, provider, anime_id) DO UPDATE SET title = excluded.title""",
                (int(user_id), provider, str(anime_id), title or "Unknown", _now()),
            )
        await self._run(work)

    async def remove_favorite(self, user_id: int, provider: str, anime_id: str) -> bool:
        def work(conn):
            cur = conn.execute(
                "DELETE FROM favorites WHERE user_id = ? AND provider = ? AND anime_id = ?",
                (int(user_id), provider, str(anime_id)),
            )
            return cur.rowcount > 0
        return await self._run(work)

    async def is_favorite(self, user_id: int, provider: str, anime_id: str) -> bool:
        def work(conn):
            row = conn.execute(
                "SELECT 1 FROM favorites WHERE user_id = ? AND provider = ? AND anime_id = ?",
                (int(user_id), provider, str(anime_id)),
            ).fetchone()
            return row is not None
        return await self._run(work)

    async def list_favorites(self, user_id: int) -> list[dict]:
        def work(conn):
            rows = conn.execute(
                "SELECT id, provider, anime_id, title, created_at FROM favorites "
                "WHERE user_id = ? ORDER BY id DESC",
                (int(user_id),),
            ).fetchall()
            return [dict(r) for r in rows]
        return await self._run(work)

    # ------------------------------------------------------ mapped channels
    async def set_mapped_channel(self, anime_key: str, chat_id: int, *,
                                 title: str = "", username: str = "",
                                 invite_link: str = "", added_by: int = 0) -> None:
        key = " ".join(str(anime_key or "").lower().split())
        if not key:
            return

        def work(conn):
            conn.execute(
                """INSERT INTO mapped_channels (chat_id, title, username, invite_link, added_by, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)
                   ON CONFLICT(chat_id) DO UPDATE SET
                       title = COALESCE(NULLIF(excluded.title, ''), mapped_channels.title),
                       username = COALESCE(NULLIF(excluded.username, ''), mapped_channels.username),
                       invite_link = COALESCE(NULLIF(excluded.invite_link, ''), mapped_channels.invite_link)""",
                (int(chat_id), title or "", username or "", invite_link or "", int(added_by or 0), _now()),
            )
            conn.execute(
                """INSERT INTO mapped_anime (anime_key, chat_id, created_at) VALUES (?, ?, ?)
                   ON CONFLICT(anime_key, chat_id) DO UPDATE SET created_at = excluded.created_at""",
                (key, int(chat_id), _now()),
            )
        await self._run(work)

    async def remove_mapping(self, *, anime_key: str | None = None,
                             chat_id: int | None = None) -> int:
        def work(conn):
            n = 0
            if anime_key:
                key = " ".join(str(anime_key).lower().split())
                cur = conn.execute("DELETE FROM mapped_anime WHERE anime_key = ?", (key,))
                n += cur.rowcount
            if chat_id is not None:
                cur = conn.execute("DELETE FROM mapped_anime WHERE chat_id = ?", (int(chat_id),))
                n += cur.rowcount
                conn.execute("DELETE FROM mapped_channels WHERE chat_id = ?", (int(chat_id),))
            # drop channel rows that no longer map any anime
            conn.execute("DELETE FROM mapped_channels WHERE chat_id NOT IN (SELECT DISTINCT chat_id FROM mapped_anime)")
            return n
        return await self._run(work)

    async def list_mappings(self) -> list[dict]:
        def work(conn):
            rows = conn.execute(
                """SELECT m.anime_key, m.chat_id, c.title, c.username, c.invite_link, m.created_at
                   FROM mapped_anime m LEFT JOIN mapped_channels c ON c.chat_id = m.chat_id
                   ORDER BY m.anime_key"""
            ).fetchall()
            return [dict(r) for r in rows]
        return await self._run(work)

    async def get_mapped_channel(self, title: str) -> dict | None:
        """Find the mapped channel for an anime title.

        An entry matches when the stored key equals the title or is a long
        enough part of it (the same rule AniwatchTvdl uses).
        """
        low = " ".join(str(title or "").lower().split())
        if not low:
            return None
        rows = await self.list_mappings()
        best = None
        for row in rows:
            key = row.get("anime_key") or ""
            if not key:
                continue
            if key == low or (len(key) > 3 and key in low) or (len(low) > 3 and low in key):
                if best is None or len(key) > len(best.get("anime_key") or ""):
                    best = row
        return best

    # -------------------------------------------------- force-sub channels
    async def add_fsub_channel(self, chat_id: int, *, title: str = "", username: str = "",
                               invite_link: str = "", mode: str = "off") -> None:
        def work(conn):
            conn.execute(
                """INSERT INTO fsub_channels (chat_id, title, username, invite_link, mode, added_at)
                   VALUES (?, ?, ?, ?, ?, ?)
                   ON CONFLICT(chat_id) DO UPDATE SET
                       title = COALESCE(NULLIF(excluded.title, ''), fsub_channels.title),
                       username = COALESCE(NULLIF(excluded.username, ''), fsub_channels.username),
                       invite_link = COALESCE(NULLIF(excluded.invite_link, ''), fsub_channels.invite_link)""",
                (int(chat_id), title or "", username or "", invite_link or "",
                 "on" if str(mode).lower() == "on" else "off", _now()),
            )
        await self._run(work)

    async def remove_fsub_channel(self, chat_id: int) -> bool:
        def work(conn):
            cur = conn.execute("DELETE FROM fsub_channels WHERE chat_id = ?", (int(chat_id),))
            conn.execute("DELETE FROM fsub_requests WHERE chat_id = ?", (int(chat_id),))
            return cur.rowcount > 0
        return await self._run(work)

    async def list_fsub_channels(self) -> list[dict]:
        def work(conn):
            rows = conn.execute("SELECT * FROM fsub_channels ORDER BY added_at").fetchall()
            return [dict(r) for r in rows]
        return await self._run(work)

    async def get_fsub_channel(self, chat_id: int) -> dict | None:
        def work(conn):
            row = conn.execute("SELECT * FROM fsub_channels WHERE chat_id = ?", (int(chat_id),)).fetchone()
            return dict(row) if row else None
        return await self._run(work)

    async def set_fsub_mode(self, chat_id: int, mode: str) -> None:
        def work(conn):
            conn.execute(
                "UPDATE fsub_channels SET mode = ? WHERE chat_id = ?",
                ("on" if str(mode).lower() == "on" else "off", int(chat_id)),
            )
        await self._run(work)

    async def add_fsub_request(self, chat_id: int, user_id: int) -> None:
        def work(conn):
            conn.execute(
                """INSERT INTO fsub_requests (chat_id, user_id, requested_at) VALUES (?, ?, ?)
                   ON CONFLICT(chat_id, user_id) DO UPDATE SET requested_at = excluded.requested_at""",
                (int(chat_id), int(user_id), _now()),
            )
        await self._run(work)

    async def has_fsub_request(self, chat_id: int, user_id: int) -> bool:
        def work(conn):
            row = conn.execute(
                "SELECT 1 FROM fsub_requests WHERE chat_id = ? AND user_id = ?",
                (int(chat_id), int(user_id)),
            ).fetchone()
            return row is not None
        return await self._run(work)

    async def remove_fsub_request(self, chat_id: int, user_id: int) -> None:
        def work(conn):
            conn.execute("DELETE FROM fsub_requests WHERE chat_id = ? AND user_id = ?",
                         (int(chat_id), int(user_id)))
        await self._run(work)

    async def list_fsub_requests(self, chat_id: int) -> list[int]:
        def work(conn):
            rows = conn.execute("SELECT user_id FROM fsub_requests WHERE chat_id = ? ORDER BY requested_at",
                                (int(chat_id),)).fetchall()
            return [int(r[0]) for r in rows]
        return await self._run(work)

    # ------------------------------------------------- separate anime rooms
    async def get_anime_channel(self, anime_key: str) -> dict | None:
        key = " ".join(str(anime_key or "").lower().split())
        def work(conn):
            row = conn.execute("SELECT * FROM anime_channels WHERE anime_key = ?", (key,)).fetchone()
            return dict(row) if row else None
        return await self._run(work)

    async def save_anime_channel(self, anime_key: str, chat_id: int, *, title: str = "",
                                 username: str = "", invite_link: str = "") -> None:
        key = " ".join(str(anime_key or "").lower().split())
        def work(conn):
            conn.execute(
                """INSERT INTO anime_channels (anime_key, chat_id, title, username, invite_link, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)
                   ON CONFLICT(anime_key) DO UPDATE SET
                       chat_id = excluded.chat_id, title = excluded.title,
                       username = excluded.username, invite_link = excluded.invite_link""",
                (key, int(chat_id), title or "", username or "", invite_link or "", _now()),
            )
        await self._run(work)

    # ---------------------------------------------- poster user channels
    async def add_user_channel(self, user_id: int, chat_id: int, *, title: str = "",
                               username: str = "", invite_link: str = "") -> None:
        def work(conn):
            conn.execute(
                """INSERT INTO user_channels (user_id, chat_id, title, username, invite_link, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)
                   ON CONFLICT(user_id, chat_id) DO UPDATE SET
                       title = excluded.title, username = excluded.username,
                       invite_link = excluded.invite_link""",
                (int(user_id), int(chat_id), title or "", username or "", invite_link or "", _now()),
            )
        await self._run(work)

    async def remove_user_channel(self, user_id: int, chat_id: int) -> bool:
        def work(conn):
            cur = conn.execute("DELETE FROM user_channels WHERE user_id = ? AND chat_id = ?",
                               (int(user_id), int(chat_id)))
            return cur.rowcount > 0
        return await self._run(work)

    async def list_user_channels(self, user_id: int) -> list[dict]:
        def work(conn):
            rows = conn.execute("SELECT * FROM user_channels WHERE user_id = ? ORDER BY created_at",
                                (int(user_id),)).fetchall()
            return [dict(r) for r in rows]
        return await self._run(work)

    async def get_user_channel(self, user_id: int, chat_id: int) -> dict | None:
        def work(conn):
            row = conn.execute("SELECT * FROM user_channels WHERE user_id = ? AND chat_id = ?",
                               (int(user_id), int(chat_id))).fetchone()
            return dict(row) if row else None
        return await self._run(work)

    # ------------------------------------------------------- dedup / tracks
    async def mark_uploaded(self, key: str, title: str = "", season: str = "",
                            episode: str = "", quality: str = "") -> None:
        def work(conn):
            conn.execute(
                "INSERT OR IGNORE INTO uploads (key, title, season, episode, quality, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (key, title, season, episode, quality, _now()),
            )
        await self._run(work)

    async def is_uploaded(self, key: str) -> bool:
        def work(conn):
            return conn.execute("SELECT 1 FROM uploads WHERE key = ?", (key,)).fetchone() is not None
        return await self._run(work)

    async def add_track(self, title: str, chat_id: int, added_by: int) -> None:
        def work(conn):
            conn.execute(
                "INSERT OR IGNORE INTO tracks (title, chat_id, added_by, created_at) VALUES (?, ?, ?, ?)",
                (title.strip(), int(chat_id), int(added_by), _now()),
            )
        await self._run(work)

    async def remove_track(self, title: str) -> None:
        def work(conn):
            conn.execute("DELETE FROM tracks WHERE lower(title) = lower(?)", (title.strip(),))
        await self._run(work)

    async def list_tracks(self) -> list[dict]:
        def work(conn):
            return [dict(r) for r in conn.execute("SELECT * FROM tracks ORDER BY title").fetchall()]
        return await self._run(work)


from config import DB_PATH  # noqa: E402

db = Database(DB_PATH)
