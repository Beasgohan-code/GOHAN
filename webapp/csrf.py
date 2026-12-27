"""Simple CSRF token helpers for forms."""

from __future__ import annotations

import hmac
import secrets


def issue() -> str:
    return secrets.token_urlsafe(32)


def check(token: str | None, expected: str | None) -> bool:
    if not token or not expected:
        return False
    return hmac.compare_digest(token, expected)
