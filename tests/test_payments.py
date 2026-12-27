import asyncio
from types import SimpleNamespace

from autoanime.handlers import payments


def test_successful_payment_handler_stores_premium(monkeypatch):
    db_calls = {}

    class FakeDB:
        async def set_user_setting(self, uid, key, value):
            db_calls.setdefault(uid, {})[key] = value

    monkeypatch.setattr("autoanime.handlers.payments.db_module", SimpleNamespace(db=FakeDB()))
    async def reply_text(*a, **k):
        return None
    msg = SimpleNamespace(
        from_user=SimpleNamespace(id=42),
        successful_payment=SimpleNamespace(total_amount=250, currency="XTR"),
        reply_text=reply_text,
    )
    client = SimpleNamespace()
    asyncio.run(payments.successful_payment_handler(client, msg))
    assert db_calls[42]["premium"] == "1"
    assert db_calls[42]["premium_until"]


def test_pre_checkout_handler():
    called = {}

    class Q:
        async def answer(self, ok=True):
            called["ok"] = ok

    client = SimpleNamespace()
    asyncio.run(payments.pre_checkout_handler(client, Q()))
    assert called["ok"] is True
