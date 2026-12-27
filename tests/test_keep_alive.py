"""Keep-alive web server + self-ping tests (HTTP call mocked)."""

from __future__ import annotations

import urllib.request
from unittest import mock

import Keep_alive


def test_health_page_contains_status():
    page = Keep_alive.health_page()
    assert "OK" in page or "ok" in page.lower()
    payload = Keep_alive.health_payload()
    assert payload.get("status") == "ok"


def test_ping_returns_status_code():
    class _Resp:
        status = 204

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    with mock.patch.object(urllib.request, "urlopen", return_value=_Resp()):
        assert Keep_alive.ping("http://example.com/") == 204


def test_ping_returns_none_on_error():
    with mock.patch.object(urllib.request, "urlopen", side_effect=Exception("boom")):
        assert Keep_alive.ping("http://example.com/") is None


def test_start_health_server_none_without_port():
    assert Keep_alive.start_health_server(0) is None
