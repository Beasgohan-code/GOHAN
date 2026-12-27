"""Signed cookie sessions for the web app."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time

import config

COOKIE_NAME = "aab_session"


def _secret() -> bytes:
    return (config.WEB_SECRET or "change-me").encode("utf-8")


def sign(payload: dict, max_age: int = 60 * 60 * 24 * 30) -> str:
    data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    ts = str(int(time.time())).encode("ascii")
    body = base64.urlsafe_b64encode(data).decode("ascii").rstrip("=") + "." + ts.decode("ascii")
    sig = hmac.new(_secret(), body.encode("ascii"), hashlib.sha256).hexdigest()
    return body + "." + sig


def verify(token: str | None, max_age: int = 60 * 60 * 24 * 30) -> dict | None:
    if not token:
        return None
    try:
        body, sig = token.rsplit(".", 1)
        expected = hmac.new(_secret(), body.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, sig):
            return None
        data_b64, ts_str = body.split(".", 1)
        ts = int(ts_str)
        if time.time() - ts > max_age:
            return None
        pad = "=" * (-len(data_b64) % 4)
        data = base64.urlsafe_b64decode(data_b64 + pad)
        return json.loads(data.decode("utf-8"))
    except Exception:  # noqa: BLE001
        return None
