"""Telegram login verification and web auth helpers."""

from __future__ import annotations

import hashlib
import hmac
import time

from fastapi import HTTPException, Request

import config
from webapp.session import COOKIE_NAME, verify


def verify_telegram_login(data: dict, bot_token: str | None = None) -> dict | None:
    """Verify Telegram Login Widget data. Returns safe user dict or None."""
    bot_token = bot_token or config.BOT_TOKEN
    if not bot_token or not data:
        return None
    try:
        check_hash = str(data.get("hash") or "")
        if not check_hash:
            return None
        pairs = []
        for k, v in data.items():
            if k == "hash":
                continue
            pairs.append(f"{k}={v}")
        data_check = "\n".join(sorted(pairs))
        secret = hashlib.sha256(bot_token.encode("utf-8")).digest()
        expected = hmac.new(secret, data_check.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, check_hash):
            return None
        auth_date = int(data.get("auth_date") or 0)
        if abs(time.time() - auth_date) > 86400:
            return None
        return {
            "id": int(data["id"]),
            "username": str(data.get("username") or ""),
            "first_name": str(data.get("first_name") or ""),
            "photo_url": str(data.get("photo_url") or ""),
            "auth_date": auth_date,
        }
    except Exception:  # noqa: BLE001
        return None


def current_user(request: Request) -> dict | None:
    return verify(request.cookies.get(COOKIE_NAME))


def require_login(request: Request) -> dict:
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Login required")
    return user


def require_owner_login(request: Request) -> dict:
    user = require_login(request)
    if int(user.get("id") or 0) != int(config.OWNER_ID or 0):
        raise HTTPException(status_code=403, detail="Owner only")
    return user
