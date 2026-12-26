"""SQLite storage (no external database needed).

Tables: users, admins, settings, user_settings, files (button file store),
uploads (tracker de-duplication), tracks (followed anime titles).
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
