"""Basic webapp auth tests (no real Telegram token)."""

from __future__ import annotations

import hashlib
import hmac
import time

from fastapi.testclient import TestClient

import config
from webapp.main import app
from webapp.auth import verify_telegram_login


def _make_login(bot_token: str, user_id: int = 123) -> dict:
    data = {
        "id": str(user_id),
        "first_name": "Test",
        "username": "testuser",
        "auth_date": str(int(time.time())),
    }
    check = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
    secret = hashlib.sha256(bot_token.encode()).digest()
    data["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return data


def test_verify_login_hash_ok():
    token = "123:ABC"
    data = _make_login(token, 42)
    res = verify_telegram_login(data, bot_token=token)
    assert res is not None
    assert res["id"] == 42


def test_verify_login_hash_bad():
    token = "123:ABC"
    data = _make_login(token, 42)
    data["hash"] = "bad"
    assert verify_telegram_login(data, bot_token=token) is None


def test_login_page():
    client = TestClient(app)
    r = client.get("/login")
    assert r.status_code == 200


def test_owner_guard():
    client = TestClient(app)
    r = client.get("/owner/users")
    assert r.status_code in (401, 403)


def test_search_endpoint_mocked(monkeypatch):
    import autoanime.services.anime_search as m

    async def fake_search(q, source="all", limit=None):
        return [{"id": "1", "title": "Naruto", "provider": "hianime"}]

    monkeypatch.setattr(m, "search_anime", fake_search)
    client = TestClient(app)
    # login first
    token = "123:ABC"
    import time
    import hashlib
    import hmac
    data = {"id": "1", "first_name": "T", "username": "u", "auth_date": str(int(time.time()))}
    check = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
    secret = hashlib.sha256(token.encode()).digest()
    data["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    # set session cookie manually
    from webapp.session import sign
    cookie = sign({"id": 1, "username": "u", "first_name": "T"})
    client.cookies.set("aab_session", cookie)
    # patch bot token for verify not needed since cookie set
    r = client.get("/api/search?q=naruto&kind=anime")
    assert r.status_code == 200
    assert r.json()["results"][0]["title"] == "Naruto"


def test_job_creation():
    from webapp.session import sign
    client = TestClient(app)
    cookie = sign({"id": 1, "username": "u", "first_name": "T"})
    client.cookies.set("aab_session", cookie)
    r = client.post("/api/jobs", json={"kind": "episode", "title": "Test", "url": "http://x"})
    assert r.status_code == 200
    assert r.json()["ok"] is True


def test_stars_payment_handler_mocked():
    # smoke: premium checkout endpoint
    from webapp.session import sign
    client = TestClient(app)
    cookie = sign({"id": 1, "username": "u", "first_name": "T"})
    client.cookies.set("aab_session", cookie)
    r = client.post("/api/premium/checkout")
    assert r.status_code == 200
    assert r.json()["ok"] is True
