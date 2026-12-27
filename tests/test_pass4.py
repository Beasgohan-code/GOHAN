"""Pass 4: mapped channels, user session, favorites, ranges, force-sub UI, poster channels."""

from __future__ import annotations

import asyncio
import subprocess
from pathlib import Path

import pytest

import config
from autoanime import db as db_module
from autoanime.handlers import admin, anime, callbacks, channels, manga, posters
from autoanime.handlers.state import (
    ANIME_CACHE, MANGA_CACHE, PENDING, POST_FLOW, POSTER_CACHE, RANGE_STATE,
)
from autoanime.services import user_session
from autoanime.services.jobs import Job, manager
from autoanime.testing import (
    MockCallbackQuery, MockChat, MockClient, MockMessage, MockUser, MockUserSession,
)
from autoanime.ui import cards
from autoanime.ui.keys import DANGER, PRIMARY, SUCCESS, auto_style, btn
from autoanime.ui.templates import (
    episode_list_buttons, range_quality_buttons, search_result_buttons, tube_result_buttons,
)
from autoanime.utils import fsub
from autoanime.utils.ranges import parse_range
from autoanime.utils.retry import async_retry, sync_retry

db = db_module.db


def _buttons(markup):
    return [b for row in markup.inline_keyboard for b in row]


def _texts(markup):
    return [b.text for b in _buttons(markup)]


def _urls(markup):
    return [b.url for b in _buttons(markup) if getattr(b, "url", None)]


def _drain_queue():
    while not manager.queue.empty():
        manager.queue.get_nowait()


# --------------------------------------------------------------------------- pure helpers
def test_parse_range_variants():
    assert parse_range("1-12", 24) == (list(range(1, 13)), None)
    assert parse_range("20-", 24) == ([20, 21, 22, 23, 24], None)
    assert parse_range("all", 5) == ([1, 2, 3, 4, 5], None)
    assert parse_range("7", 24) == ([7], None)
    assert parse_range("1-99", 10) == (list(range(1, 11)), None)
    for bad in ("", "0-3", "5-2", "abc", "99-100", "x"):
        positions, err = parse_range(bad, 10)
        assert positions == [] and err
    positions, err = parse_range("all", 250, max_count=100)
    assert positions == [] and "100" in err
    assert parse_range("1-50", 0) == ([], "There is nothing to download here.")


def test_pager_has_100_jumps_everywhere():
    for markup, prefix in (
        (search_result_buttons("tok", [{"title": f"T{i}"} for i in range(250)], 15), "as:tok"),
        (tube_result_buttons("tok", [{"title": f"T{i}", "source_name": "S"} for i in range(250)], 15), "tsearch:tok"),
    ):
        labels = _texts(markup)
        assert "⏪ -100" in labels and "+100 ⏩" in labels
        datas = [b.callback_data for b in _buttons(markup)]
        assert f"{prefix}:5" in datas and f"{prefix}:25" in datas
    ep = episode_list_buttons("tok", 0, [{"number": str(i), "url": "u"} for i in range(1, 251)], 15)
    labels = _texts(ep)
    assert "⏪ -100" in labels and "+100 ⏩" in labels
    assert "ae:tok:0:5" in [b.callback_data for b in _buttons(ep)]
    assert "ae:tok:0:25" in [b.callback_data for b in _buttons(ep)]
    # first page has no backward jump, last page has no forward jump
    first = [b.callback_data for b in _buttons(search_result_buttons("tok", [{"title": "x"}] * 250, 1))]
    assert "as:tok:11" in first and "as:tok:-9" not in first


def test_episode_list_has_range_and_favorite_buttons():
    eps = [{"number": str(i), "url": "u"} for i in range(1, 26)]
    markup = episode_list_buttons("tok", 2, eps, 2, fav=False)
    datas = [b.callback_data for b in _buttons(markup)]
    assert "arng:tok:2" in datas
    assert "afav:tok:2:2" in datas
    fav = episode_list_buttons("tok", 2, eps, 2, fav=True)
    assert "rfav:tok:2:2" in [b.callback_data for b in _buttons(fav)]


def test_auto_button_style_and_explicit_override():
    assert auto_style("Cancel") == DANGER
    assert auto_style("🏠 Home") == DANGER
    assert auto_style("📥 Download") == SUCCESS
    assert auto_style("Next ▶") == SUCCESS
    assert auto_style("Something") == PRIMARY
    assert btn("Delete").style == DANGER
    assert btn("x", style=PRIMARY).style == PRIMARY


def test_channel_ref_and_post_button_parsing():
    from autoanime.services.channels import channel_link, parse_channel_ref, parse_post_buttons
    assert parse_channel_ref("@MyChan") == "MyChan"
    assert parse_channel_ref("https://t.me/MyChan") == "MyChan"
    assert parse_channel_ref("t.me/c/123456/7") == -100123456
    assert parse_channel_ref("-1001234567890") == -1001234567890
    assert parse_channel_ref("two words") is None
    rows, errors = parse_post_buttons("Watch - https://a.com | Join - @mychan\nBot - tg://user?id=1")
    assert not errors
    assert rows == [[("Watch", "https://a.com"), ("Join", "https://t.me/mychan")],
                    [("Bot", "tg://user?id=1")]]
    _rows, errors = parse_post_buttons("BadRowWithoutURL\nText - not a url")
    assert len(errors) == 2
    assert channel_link({"username": "u"}) == "https://t.me/u"
    assert channel_link({"invite_link": "https://t.me/+x"}) == "https://t.me/+x"


def test_retry_helpers():
    async def run():
        calls = {"n": 0}

        async def flaky():
            calls["n"] += 1
            if calls["n"] < 3:
                raise RuntimeError("boom")
            return "ok"

        assert await async_retry(flaky, attempts=3, delay=0) == "ok"
        assert calls["n"] == 3

        async def always_fail():
            raise RuntimeError("nope")

        with pytest.raises(RuntimeError):
            await async_retry(always_fail, attempts=2, delay=0)
    asyncio.run(run())
    n = {"v": 0}

    def sync_flaky():
        n["v"] += 1
        if n["v"] < 2:
            raise ValueError("no")
        return 5

    assert sync_retry(sync_flaky, attempts=2, delay=0) == 5


# --------------------------------------------------------------------------- DB + services
def test_db_favorites_mapping_fsub_requests():
    async def run():
        await db.init()
        uid = 5151
        await db.add_favorite(uid, "hianime", "abc", "My Show")
        assert await db.is_favorite(uid, "hianime", "abc")
        await db.add_favorite(uid, "hianime", "abc", "My Show v2")
        favs = await db.list_favorites(uid)
        assert len(favs) == 1 and favs[0]["title"] == "My Show v2"
        assert await db.remove_favorite(uid, "hianime", "abc")
        assert not await db.is_favorite(uid, "hianime", "abc")

        await db.set_mapped_channel("Solo Leveling", -100901, title="Solo Chan", username="soloch", added_by=1)
        await db.set_mapped_channel("Solo Leveling", -100902, title="Solo Chan 2", added_by=1)
        mapped = await db.get_mapped_channel("Solo Leveling: Arise")
        assert mapped and int(mapped["chat_id"]) == -100902
        assert await db.remove_mapping(chat_id=-100901) == 1
        assert await db.remove_mapping(anime_key="solo leveling") == 1
        assert await db.list_mappings() == []
        assert await db.get_mapped_channel("solo leveling") is None

        cid = -100903
        await db.add_fsub_channel(cid, title="Fsub", username="fsubch", invite_link="https://t.me/+a")
        assert (await db.get_fsub_channel(cid))["mode"] == "off"
        await db.set_fsub_mode(cid, "on")
        assert (await db.get_fsub_channel(cid))["mode"] == "on"
        await db.add_fsub_request(cid, 77)
        assert await db.has_fsub_request(cid, 77)
        assert await db.list_fsub_requests(cid) == [77]
        await db.remove_fsub_request(cid, 77)
        assert not await db.has_fsub_request(cid, 77)
        await db.remove_fsub_channel(cid)
        assert await db.get_fsub_channel(cid) is None

        await db.save_anime_channel("Test Anime", -100904, title="Test Anime", invite_link="https://t.me/+z")
        assert (await db.get_anime_channel("test anime"))["chat_id"] == -100904
        await db.add_user_channel(uid, -100905, title="Poster Chan", username="pchan")
        assert len(await db.list_user_channels(uid)) >= 1
        await db.remove_user_channel(uid, -100905)
        assert await db.get_user_channel(uid, -100905) is None

    asyncio.run(run())


def test_fsub_multi_channel_and_request_mode(mock_client):
    async def run():
        await db.init()
        mock = mock_client
        c1, c2 = -100911, -100912
        mock.add_channel(c1, "Fsub One", username="fsub1")
        mock.add_channel(c2, "Fsub Two", username="fsub2")
        await db.add_fsub_channel(c1, title="Fsub One", username="fsub1", mode="off")
        await db.add_fsub_channel(c2, title="Fsub Two", username="fsub2", mode="on")
        try:
            user = 4242
            mock.add_member(c1, user, "member")
            assert not await fsub.is_subscribed(mock, user)       # c2 missing
            mock.add_member(c2, user, "member")
            assert await fsub.is_subscribed(mock, user)
            # request-mode channel: a recorded request counts instead of membership
            mock.members.pop((c2, user), None)
            assert not await fsub.is_subscribed(mock, user)
            await db.add_fsub_request(c2, user)
            assert await fsub.is_subscribed(mock, user)
            # owner bypass
            assert await fsub.is_subscribed(mock, config.OWNER_ID)
            links = await fsub.links()
            assert ("Fsub One", "https://t.me/fsub1") in links and len(links) >= 2
            card = cards.fsub_card(links)
            markup = cards.fsub_buttons(links)
            assert "Join required" in card and len([b for b in _buttons(markup) if b.url]) == len(links)
            assert "fsub:check" in [b.callback_data for b in _buttons(markup)]
            # fsub:check records a request for request-mode channels
            mock.members.pop((c2, user), None)
            mock.members.pop((c1, user), None)
            await db.remove_fsub_request(c2, user)
            cb = MockCallbackQuery(data="fsub:check", from_user=MockUser(user, "U", "u"),
                                   message=MockMessage(1, MockChat(user), text="join"))
            await callbacks._fsub_check(mock, cb)
            assert await db.has_fsub_request(c2, user)
            mock.add_member(c1, user, "member")
            assert await fsub.is_subscribed(mock, user)
        finally:
            await db.remove_fsub_channel(c1)
            await db.remove_fsub_channel(c2)

    asyncio.run(run())


def test_user_session_missing_is_graceful(monkeypatch, tmp_path):
    async def run():
        await db.init()
        user_session.reset_client()
        monkeypatch.setattr(config, "SESSION", "")
        assert not user_session.configured()
        with pytest.raises(user_session.UserSessionError) as exc:
            await user_session.get_client()
        assert "SESSION" in str(exc.value)
        assert "SESSION" in user_session.missing_message()
        assert "not set" in user_session.status()

    asyncio.run(run())


def test_user_session_create_and_upload_with_fake(monkeypatch):
    async def run():
        await db.init()
        fake = MockUserSession(first_channel_id=-100920)
        user_session.set_client(fake)
        monkeypatch.setattr(config, "SESSION", "fake-string-session")
        monkeypatch.setattr(config, "API_ID", 1)
        monkeypatch.setattr(config, "API_HASH", "hash")
        monkeypatch.setattr(config, "SEPARATE_CHANNEL_UPLOAD", False)
        mock = MockClient()
        try:
            info = await user_session.ensure_anime_channel(mock, "Session Anime Alpha")
            assert info["chat_id"] == -100920
            assert info["invite_link"].startswith("https://t.me/+anime")
            assert fake.promoted and fake.promoted[0][1] == "mock_bot"
            mapped = await db.get_mapped_channel("Session Anime Alpha")
            assert mapped and int(mapped["chat_id"]) == -100920
            saved = await db.get_anime_channel("Session Anime Alpha")
            assert saved and saved["invite_link"] == info["invite_link"]
            # second call reuses the channel
            again = await user_session.ensure_anime_channel(mock, "Session Anime Alpha")
            assert again["chat_id"] == -100920 and len(fake.created) == 1
            up = await user_session.upload_as_user(-100920, "/tmp/x.mp4", caption="hi", thumb=None)
            assert up.id and fake.uploads[-1]["chat_id"] == -100920
        finally:
            user_session.reset_client()
            for m in await db.list_mappings():
                if "session anime alpha" in m["anime_key"]:
                    await db.remove_mapping(anime_key=m["anime_key"])

    asyncio.run(run())


def test_makechannel_command_with_and_without_session(monkeypatch):
    async def run():
        await db.init()
        mock = MockClient()
        user = MockUser(config.OWNER_ID, "Owner", "owner")
        user_session.reset_client()
        monkeypatch.setattr(config, "SESSION", "")
        msg = MockMessage(1, MockChat(user.id), text="/makechannel Session Anime Beta", from_user=user)
        await channels.makechannel_cmd(mock, msg)
        last = mock.find(user.id)[-1]
        assert "SESSION" in last.text or "user session" in last.text.lower()

        fake = MockUserSession(first_channel_id=-100921)
        user_session.set_client(fake)
        monkeypatch.setattr(config, "SESSION", "fake")
        monkeypatch.setattr(config, "API_ID", 1)
        monkeypatch.setattr(config, "API_HASH", "h")
        try:
            msg2 = MockMessage(2, MockChat(user.id), text="/makechannel Session Anime Beta", from_user=user)
            await channels.makechannel_cmd(mock, msg2)
            mapped = await db.get_mapped_channel("session anime beta")
            assert mapped and int(mapped["chat_id"]) == -100921
            last = mock.find(user.id)[-1]
            assert "Session Anime Beta" in last.text
        finally:
            user_session.reset_client()
            for m in await db.list_mappings():
                if "session anime beta" in m["anime_key"]:
                    await db.remove_mapping(anime_key=m["anime_key"])

    asyncio.run(run())


def test_setmap_maplist_unmap_commands(mock_client):
    async def run():
        await db.init()
        mock = mock_client
        mock.add_channel(-100930, "Map Channel", username="mapchan")
        user = MockUser(config.OWNER_ID, "Owner", "owner")
        msg = MockMessage(1, MockChat(user.id), text="/setmap @mapchan Mapping Show", from_user=user)
        await channels.setmap_cmd(mock, msg)
        mapped = await db.get_mapped_channel("Mapping Show")
        assert mapped and int(mapped["chat_id"]) == -100930 and mapped["username"] == "mapchan"
        assert await db.get_mapped_channel("mapping show extra") is not None

        msg2 = MockMessage(2, MockChat(user.id), text="/maplist", from_user=user)
        await channels.maplist_cmd(mock, msg2)
        last = mock.find(user.id)[-1]
        assert "mapping show" in last.text.lower() and "Map Channel" in last.text

        msg3 = MockMessage(3, MockChat(user.id), text="/unmap @mapchan", from_user=user)
        await channels.unmap_cmd(mock, msg3)
        assert await db.get_mapped_channel("Mapping Show") is None

        # bad channel -> clear error, nothing saved
        msg4 = MockMessage(4, MockChat(user.id), text="/setmap -10099999 Bad Map", from_user=user)
        await channels.setmap_cmd(mock, msg4)
        last = mock.find(user.id)[-1]
        assert "Channel check failed" in last.text
        assert await db.get_mapped_channel("Bad Map") is None

    asyncio.run(run())


# --------------------------------------------------------------------------- publishing
def _make_clip(path: Path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        config.FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=20:duration=0.6",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=0.6",
        "-shortest", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "34",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "48k", str(path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0 or not path.exists():
        pytest.skip("ffmpeg sample clip could not be generated in this environment")
    return str(path)


def test_mapped_channel_publish_and_main_download_button(tmp_path, monkeypatch, mock_client):
    async def run():
        await db.init()
        mock = mock_client
        main_ch, mapped_ch = -1001111111111, -100940
        monkeypatch.setattr(config, "MAIN_CHANNEL", main_ch)
        monkeypatch.setattr(config, "LOG_CHANNEL", 0)
        monkeypatch.setattr(config, "BACKUP_CHANNEL", 0)
        monkeypatch.setattr(config, "CLOUD_CHANNEL", 0)
        monkeypatch.setattr(config, "BOT_USERNAME", "mock_bot")
        monkeypatch.setattr(config, "OG_UPLOAD", False)
        monkeypatch.setattr(config, "SS_UPLOAD", False)
        monkeypatch.setattr(config, "ENCODE_ENABLED", False)
        monkeypatch.setattr(config, "LOG_ON_MAIN", False)
        monkeypatch.setattr(config, "SEPARATE_CHANNEL_UPLOAD", False)
        mock.add_channel(mapped_ch, "Mapped Channel", username="mappedchan")
        await db.set_mapped_channel("Mapped Publish Show", mapped_ch, title="Mapped Channel",
                                    username="mappedchan")
        workdir = tmp_path / "job"
        source = _make_clip(workdir / "source.mp4")
        job = Job(kind="episode", user_id=999, chat_id=999, title="Mapped Publish Show",
                  season="1", episode="3", source="hianime",
                  qualities=[config.DEFAULT_QUALITY], announce=True)
        manager.attach(mock)
        from autoanime.ui.send import LivePanel
        panel = LivePanel(mock, 999, "<b>start</b>")
        await panel.start()
        try:
            await manager._encode_and_publish(job, source, workdir, panel)
        finally:
            await db.remove_mapping(anime_key="mapped publish show")
        from autoanime.ui.templates import make_ep_key
        rows = await db.get_files(make_ep_key("Mapped Publish Show", "1", "3"))
        assert rows and all(int(r["chat_id"]) == mapped_ch for r in rows)

        def body(m):
            return (m.caption or "") + (m.text or "")

        mapped_posts = [m for m in mock.find(mapped_ch)
                        if m.reply_markup and "Mapped Publish Show" in body(m) and "Quality" in body(m)]
        assert mapped_posts, "mapped channel card missing"
        mapped_urls = _urls(mapped_posts[-1].reply_markup)
        assert any("t.me/mock_bot?start=dl_" in u for u in mapped_urls)

        main_posts = [m for m in mock.find(main_ch)
                      if m.reply_markup and "Mapped Publish Show" in body(m) and "Quality" in body(m)]
        assert main_posts, "main channel post missing"
        main_btns = _buttons(main_posts[-1].reply_markup)
        dl = [b for b in main_btns if b.text == "📥 Download"]
        assert dl and dl[0].url == "https://t.me/mappedchan"
        assert not any("start=dl_" in (u or "") for u in _urls(main_posts[-1].reply_markup))

        # single mode (MAPPING_BATCH_MODE off): main channel keeps the quality deep links
        await db.set_mapped_channel("Mapped Publish Show", mapped_ch, title="Mapped Channel",
                                    username="mappedchan")
        monkeypatch.setattr(config, "MAPPING_BATCH_MODE", False)
        job2 = Job(kind="episode", user_id=999, chat_id=999, title="Mapped Publish Show",
                   season="1", episode="4", source="hianime",
                   qualities=[config.DEFAULT_QUALITY], announce=True)
        panel2 = LivePanel(mock, 999, "<b>start</b>")
        await panel2.start()
        try:
            await manager._encode_and_publish(job2, source, workdir, panel2)
        finally:
            await db.remove_mapping(anime_key="mapped publish show")
        main_single = [m for m in mock.find(main_ch)
                       if m.reply_markup and "Mapped Publish Show" in ((m.caption or "") + (m.text or ""))
                       and "Quality" in ((m.caption or "") + (m.text or ""))]
        single_urls = _urls(main_single[-1].reply_markup)
        assert any("start=dl_" in (u or "") for u in single_urls)
        assert not any(b.text == "📥 Download" for b in _buttons(main_single[-1].reply_markup))

    asyncio.run(run())


def test_separate_channel_without_session_falls_back(monkeypatch, mock_client):
    async def run():
        await db.init()
        mock = mock_client
        await db.remove_mapping(anime_key="separate fallback show")
        monkeypatch.setattr(config, "SEPARATE_CHANNEL_UPLOAD", True)
        monkeypatch.setattr(config, "SESSION", "")
        monkeypatch.setattr(config, "LOG_CHANNEL", 0)
        user_session.reset_client()
        manager.attach(mock)
        job = Job(kind="episode", user_id=999, chat_id=999, title="Separate Fallback Show", episode="1")
        target = await manager._resolve_target_channel(job)
        assert target is None
        notice = mock.find(999)[-1]
        assert "User session needed" in notice.text and "SESSION" in notice.text

    asyncio.run(run())


def test_separate_channel_with_session_uses_user_session_upload(tmp_path, monkeypatch, mock_client):
    async def run():
        await db.init()
        mock = mock_client
        main_ch = -1001111111111
        monkeypatch.setattr(config, "MAIN_CHANNEL", main_ch)
        monkeypatch.setattr(config, "LOG_CHANNEL", 0)
        monkeypatch.setattr(config, "BACKUP_CHANNEL", 0)
        monkeypatch.setattr(config, "BOT_USERNAME", "mock_bot")
        monkeypatch.setattr(config, "OG_UPLOAD", False)
        monkeypatch.setattr(config, "SS_UPLOAD", False)
        monkeypatch.setattr(config, "ENCODE_ENABLED", False)
        monkeypatch.setattr(config, "LOG_ON_MAIN", False)
        monkeypatch.setattr(config, "SEPARATE_CHANNEL_UPLOAD", True)
        monkeypatch.setattr(config, "SESSION", "fake")
        monkeypatch.setattr(config, "API_ID", 1)
        monkeypatch.setattr(config, "API_HASH", "h")
        fake = MockUserSession(first_channel_id=-100950)
        user_session.set_client(fake)
        await db.remove_mapping(anime_key="separate upload show")
        workdir = tmp_path / "job"
        source = _make_clip(workdir / "source.mp4")
        job = Job(kind="episode", user_id=999, chat_id=999, title="Separate Upload Show",
                  season="1", episode="1", source="hianime",
                  qualities=[config.DEFAULT_QUALITY], announce=True)
        manager.attach(mock)
        from autoanime.ui.send import LivePanel
        panel = LivePanel(mock, 999, "<b>start</b>")
        await panel.start()
        try:
            await manager._encode_and_publish(job, source, workdir, panel)
            assert fake.created and fake.created[0]["id"] == -100950
            assert fake.uploads and fake.uploads[0]["chat_id"] == -100950
            from autoanime.ui.templates import make_ep_key
            rows = await db.get_files(make_ep_key("Separate Upload Show", "1", "1"))
            assert rows and int(rows[0]["chat_id"]) == -100950
            assert rows[0]["message_id"] == fake.uploads[0]["id"]
            main_posts = [m for m in mock.find(main_ch)
                          if m.reply_markup and "Separate Upload Show" in ((m.caption or "") + (m.text or ""))
                          and "Quality" in ((m.caption or "") + (m.text or ""))]
            assert main_posts and any(b.text == "📥 Download" for b in _buttons(main_posts[-1].reply_markup))
        finally:
            user_session.reset_client()
            await db.remove_mapping(anime_key="separate upload show")

    asyncio.run(run())


# --------------------------------------------------------------------------- favorites + ranges
def test_favorites_toggle_list_and_open(monkeypatch, mock_client):
    async def run():
        await db.init()
        mock = mock_client
        uid = 6100
        user = MockUser(uid, "Fav User", "favuser")
        token = "favtok01"
        result = {"title": "Fav Show", "provider": "hianime", "id": "fav-1"}
        ANIME_CACHE[token] = {
            "query": "Fav Show", "results": [result], "ts": 0.0,
            "selected": {"idx": 0, "result": result, "current_ep": None, "meta": None,
                         "episodes": [{"number": "1", "url": "u1"}, {"number": "2", "url": "u2"}]},
        }
        cb = MockCallbackQuery(data=f"afav:{token}:0:1", from_user=user,
                               message=MockMessage(1, MockChat(uid), text="eps"))
        await anime.cb_favorite(mock, cb, token, "0", True, "1")
        assert await db.is_favorite(uid, "hianime", "fav-1")
        ev = mock.edits[-1]["reply_markup"]
        assert any((b.callback_data or "").startswith(f"rfav:{token}:0:1") for b in _buttons(ev))
        assert any((b.callback_data or "").startswith(f"arng:{token}:0") for b in _buttons(ev))
        assert "❤ Remove fav" in _texts(ev)

        msg = MockMessage(2, MockChat(uid), text="/favorites", from_user=user)
        await anime.favorites_cmd(mock, msg)
        fav_card = mock.find(uid)[-1]
        assert "Fav Show" in fav_card.text
        fav_token = [b.callback_data.split(":")[1] for b in _buttons(fav_card.reply_markup)
                     if (b.callback_data or "").startswith("favopen:")][0]
        assert any((b.callback_data or "") == "home" for b in _buttons(fav_card.reply_markup))

        async def fake_eps(provider, anime_id):
            assert (provider, anime_id) == ("hianime", "fav-1")
            return [{"number": "1", "url": "u1"}, {"number": "2", "url": "u2"}]

        monkeypatch.setattr(anime.anime_search, "get_episodes", fake_eps)
        monkeypatch.setattr(anime.anilist, "search_best_match", lambda t: asyncio.sleep(0, result=None))
        cb2 = MockCallbackQuery(data=f"favopen:{fav_token}:0", from_user=user,
                                message=MockMessage(3, MockChat(uid), text="favs"))
        await anime.cb_fav_open(mock, cb2, fav_token, "0")
        opened = mock.edits[-1]
        assert "aq:" in " ".join(getattr(b, "callback_data", "") or "" for b in _buttons(opened["reply_markup"]))
        await db.remove_favorite(uid, "hianime", "fav-1")

    asyncio.run(run())


def test_anime_range_prompt_toggle_and_queue(monkeypatch, mock_client):
    async def run():
        await db.init()
        mock = mock_client
        _drain_queue()
        uid = 6200
        user = MockUser(uid, "Range User", "rangeuser")
        token = "rngtok01"
        result = {"title": "Range Show", "provider": "hianime", "id": "range-1"}
        eps = [{"number": str(i), "url": f"https://x/{i}"} for i in range(1, 25)]
        ANIME_CACHE[token] = {
            "query": "Range Show", "results": [result], "ts": 0.0,
            "selected": {"idx": 0, "result": result, "episodes": eps, "meta": None, "current_ep": None},
        }
        RANGE_STATE.pop(uid, None)
        cb = MockCallbackQuery(data=f"arng:{token}:0", from_user=user,
                               message=MockMessage(1, MockChat(uid), text="eps"))
        await anime.cb_range_prompt(mock, cb, token, "0")
        assert PENDING[uid]["mode"] == "range"
        pending = PENDING.pop(uid)
        msg = MockMessage(2, MockChat(uid), text="1-3", from_user=user)
        await anime.finish_range(mock, msg, "1-3", pending)
        state = RANGE_STATE[uid]
        assert state["positions"] == [1, 2, 3]
        picker = mock.find(uid)[-1]
        assert "Range selected" in picker.text
        assert any((b.callback_data or "").startswith(f"arr:{token}:0:1:3") for b in _buttons(picker.reply_markup))

        # toggle 720p on (default quality is selected already)
        qi = next(i for i, q in enumerate(config.QUALITIES) if q != config.DEFAULT_QUALITY)
        cb_t = MockCallbackQuery(data=f"arq:{token}:0:1:3:{qi}", from_user=user,
                                 message=MockMessage(3, MockChat(uid), text="range"))
        await anime.cb_range_toggle(mock, cb_t, token, "0", "1", "3", str(qi))
        assert qi in RANGE_STATE[uid]["selected"]
        assert "✅" in " ".join(_texts(mock.edits[-1]["reply_markup"]))

        cb_s = MockCallbackQuery(data=f"arr:{token}:0:1:3", from_user=user,
                                 message=MockMessage(4, MockChat(uid), text="range"))
        await anime.cb_range_start(mock, cb_s, token, "0", "1", "3")
        assert "Queued 3" in (cb_s.answers[-1][0] or "")
        queued = []
        while not manager.queue.empty():
            queued.append(manager.queue.get_nowait())
        assert [j.episode for j in queued] == ["1", "2", "3"]
        assert all(j.kind == "episode" and j.title == "Range Show" for j in queued)
        assert all(len(j.qualities) == len(RANGE_STATE.get(uid, {}).get("selected") or [0, 1]) for j in queued)

        # error + limit keep the prompt alive
        PENDING[uid] = {"mode": "range", "token": token, "idx": 0}
        monkeypatch.setattr(config, "MAX_RANGE_EPISODES", 5)
        msg2 = MockMessage(5, MockChat(uid), text="all", from_user=user)
        await anime.finish_range(mock, msg2, "all", PENDING[uid])
        err = mock.find(uid)[-1]
        assert "limit is 5" in err.text
        assert PENDING[uid]["mode"] == "range"
        PENDING.pop(uid, None)

    asyncio.run(run())


def test_manga_range_queue_and_limit(monkeypatch, mock_client):
    async def run():
        await db.init()
        mock = mock_client
        _drain_queue()
        uid = 6300
        user = MockUser(uid, "Manga User", "muser")
        token = "mngtok01"
        chapters = [{"num": i, "title": f"Chapter {i}", "url": f"https://m/{i}"} for i in range(1, 13)]
        series = {"title": "Manga Range Show", "chapters": chapters}
        MANGA_CACHE[token] = {
            "query": "Manga Range Show", "results": [], "ts": 0.0,
            "selected": {"idx": 0, "result": {"source": "manhuaplus", "source_name": "ManhuaPlus"},
                         "series": series},
        }
        cb = MockCallbackQuery(data=f"mrng:{token}:0", from_user=user,
                               message=MockMessage(1, MockChat(uid), text="chapters"))
        await manga.cb_chapter_range(mock, cb, token, "0")
        assert PENDING[uid]["mode"] == "manga_range"
        pending = PENDING.pop(uid)
        msg = MockMessage(2, MockChat(uid), text="2-4", from_user=user)
        await manga.finish_manga_range(mock, msg, "2-4", pending)
        queued = []
        while not manager.queue.empty():
            queued.append(manager.queue.get_nowait())
        assert [j.episode for j in queued] == ["2", "3", "4"]
        assert all(j.kind == "manga" for j in queued)
        assert "3 chapter" in mock.find(uid)[-1].text

        monkeypatch.setattr(config, "MAX_RANGE_EPISODES", 2)
        PENDING[uid] = {"mode": "manga_range", "token": token, "idx": 0}
        msg2 = MockMessage(3, MockChat(uid), text="all", from_user=user)
        await manga.finish_manga_range(mock, msg2, "all", PENDING[uid])
        assert "limit is 2" in mock.find(uid)[-1].text
        PENDING.pop(uid, None)

    asyncio.run(run())


def test_manga_sources_respects_adult_flag(monkeypatch, mock_client):
    async def run():
        mock = mock_client
        uid = 6301
        user = MockUser(uid, "Src User", "suser")
        monkeypatch.setattr(config, "MANGA_ADULT_SOURCES", False)
        msg = MockMessage(1, MockChat(uid), text="/sources", from_user=user)
        await manga.sources_cmd(mock, msg)
        html_off = mock.find(uid)[-1].text
        monkeypatch.setattr(config, "MANGA_ADULT_SOURCES", True)
        msg2 = MockMessage(2, MockChat(uid), text="/sources", from_user=user)
        await manga.sources_cmd(mock, msg2)
        html_on = mock.find(uid)[-1].text
        assert "hentaifox" not in html_off.lower()
        assert "hentaifox" in html_on.lower()

    asyncio.run(run())


# --------------------------------------------------------------------------- force-sub admin UI
def test_fsub_admin_panel_add_toggle_link_delete(mock_client):
    async def run():
        await db.init()
        mock = mock_client
        uid = config.OWNER_ID
        owner = MockUser(uid, "Owner", "owner")
        cid = -100960
        await db.remove_fsub_channel(cid)
        mock.add_channel(cid, "Fsub Admin Chan", username="fsubadmin")

        cb = MockCallbackQuery(data="fsub:add", from_user=owner,
                               message=MockMessage(10, MockChat(uid), text="fsub"))
        await channels.fsub_callback(mock, cb, "add", "")
        assert PENDING[uid]["mode"] == "fsub_add"
        pending = PENDING.pop(uid)
        msg = MockMessage(11, MockChat(uid), text="@fsubadmin", from_user=owner)
        await channels.finish_fsub_add(mock, msg, "@fsubadmin", pending)
        ch = await db.get_fsub_channel(cid)
        assert ch and ch["mode"] == "off" and ch["username"] == "fsubadmin"

        cb_t = MockCallbackQuery(data=f"fsub:toggle:{cid}", from_user=owner,
                                 message=MockMessage(12, MockChat(uid), text="fsub"))
        await channels.fsub_callback(mock, cb_t, "toggle", str(cid))
        assert (await db.get_fsub_channel(cid))["mode"] == "on"
        assert "join-request" in mock.edits[-1]["text"].lower()

        cb_l = MockCallbackQuery(data=f"fsub:link:{cid}", from_user=owner,
                                 message=MockMessage(13, MockChat(uid), text="fsub"))
        await channels.fsub_callback(mock, cb_l, "link", str(cid))
        assert PENDING[uid]["mode"] == "fsub_link"
        pending = PENDING.pop(uid)
        msg2 = MockMessage(14, MockChat(uid), text="https://t.me/+fsublink", from_user=owner)
        await channels.finish_fsub_link(mock, msg2, "https://t.me/+fsublink", pending)
        assert (await db.get_fsub_channel(cid))["invite_link"] == "https://t.me/+fsublink"

        cb_d = MockCallbackQuery(data=f"fsub:del:{cid}", from_user=owner,
                                 message=MockMessage(15, MockChat(uid), text="fsub"))
        await channels.fsub_callback(mock, cb_d, "del", str(cid))
        assert await db.get_fsub_channel(cid) is None

        # non-admin cannot open the panel actions
        other = MockUser(7777, "Other", "other")
        cb_x = MockCallbackQuery(data="fsub:add", from_user=other,
                                 message=MockMessage(16, MockChat(7777), text="fsub"))
        await channels.fsub_callback(mock, cb_x, "add", "")
        assert cb_x.answers[-1][1] is True and "Admins only" in (cb_x.answers[-1][0] or "")
        assert PENDING.get(7777) is None

    asyncio.run(run())


def test_join_request_handler_records_and_approves(mock_client):
    async def run():
        await db.init()
        mock = mock_client
        cid, uid = -100961, 8123
        await db.remove_fsub_channel(cid)
        await db.add_fsub_channel(cid, title="Join Req", mode="on")
        try:
            req = type("Req", (), {"chat": MockChat(cid, "channel"), "from_user": MockUser(uid)})()
            await channels.on_join_request(mock, req)
            assert (cid, uid) in mock.approved_requests
            assert await db.has_fsub_request(cid, uid)
        finally:
            await db.remove_fsub_channel(cid)

    asyncio.run(run())


# --------------------------------------------------------------------------- poster channels + brand
def test_poster_channel_add_post_and_brand(mock_client):
    async def run():
        await db.init()
        mock = mock_client
        uid = 6400
        user = MockUser(uid, "Poster User", "puser")
        cid = -100970
        mock.add_channel(cid, "Poster Channel", username="posterch")
        mock.add_member(cid, uid, "creator")
        await db.remove_user_channel(uid, cid)
        try:
            msg = MockMessage(1, MockChat(uid), text="/addchnl @posterch", from_user=user)
            await channels.addchnl_cmd(mock, msg)
            saved = await db.get_user_channel(uid, cid)
            assert saved and saved["title"] == "Poster Channel"

            msg_b = MockMessage(2, MockChat(uid), text="/brand My Anime Brand", from_user=user)
            await channels.brand_cmd(mock, msg_b)
            assert await db.get_user_setting(uid, "brand", "") == "My Anime Brand"
            opts = await posters._opts_for(1, uid)
            assert opts["chname"] == "My Anime Brand"

            # post flow: pick channel -> text -> buttons -> preview -> post
            POSTER_CACHE["ptok1"] = {"anime": object(), "style": 1, "opts": {}, "ts": 0.0}
            cb = MockCallbackQuery(data="pch:pick", from_user=user,
                                   message=MockMessage(3, MockChat(uid), text="channels"))
            await channels.cb_post(mock, cb, "pick", f"{cid}:-")
            assert PENDING[uid]["mode"] == "post_text"
            pending = PENDING.pop(uid)
            msg_t = MockMessage(4, MockChat(uid), text="Hello poster channel", from_user=user)
            await channels.finish_post_text(mock, msg_t, "Hello poster channel", pending)
            assert PENDING[uid]["mode"] == "post_buttons"
            pending = PENDING.pop(uid)
            msg_bt = MockMessage(5, MockChat(uid), text="Watch - https://example.com | Join - t.me/posterch",
                                 from_user=user)
            await channels.finish_post_buttons(mock, msg_bt,
                                               "Watch - https://example.com | Join - t.me/posterch", pending)
            preview = mock.edits[-1]
            assert "Preview" in preview["text"]
            assert any(b.callback_data == "pch:go" for b in _buttons(preview["reply_markup"]))

            cb_go = MockCallbackQuery(data="pch:go", from_user=user,
                                      message=MockMessage(6, MockChat(uid), text="preview"))
            await channels.cb_post(mock, cb_go, "go", "")
            posted = [m for m in mock.find(cid) if "Hello poster channel" in (m.text or "") + (m.caption or "")]
            assert posted, "channel post missing"
            urls = _urls(posted[-1].reply_markup)
            assert "https://example.com" in urls and "https://t.me/posterch" in urls
            assert "Posted" in (cb_go.answers[-1][0] or "")

            # bad button text keeps the prompt and sends a clear error
            PENDING[uid] = {"mode": "post_buttons", "chat_id": cid, "token": "", "text": "x"}
            bad = MockMessage(7, MockChat(uid), text="not a button row", from_user=user)
            await channels.finish_post_buttons(mock, bad, "not a button row", PENDING[uid])
            assert "Button format" in mock.find(uid)[-1].text
            PENDING.pop(uid, None)

            msg_rm = MockMessage(8, MockChat(uid), text="/mychnls", from_user=user)
            await channels.mychnls_cmd(mock, msg_rm)
            last = mock.find(uid)[-1]
            assert "Poster Channel" in last.text and "My Anime Brand" in last.text

            msg_x = MockMessage(9, MockChat(uid), text="/removechnl @posterch", from_user=user)
            await channels.removechnl_cmd(mock, msg_x)
            assert await db.get_user_channel(uid, cid) is None
        finally:
            POSTER_CACHE.pop("ptok1", None)
            POST_FLOW.pop(uid, None)
            await db.remove_user_channel(uid, cid)

    asyncio.run(run())


def test_addchnl_requires_user_admin(mock_client):
    async def run():
        await db.init()
        mock = mock_client
        uid = 6401
        user = MockUser(uid, "Not Admin", "nadmin")
        cid = -100971
        mock.add_channel(cid, "Other Channel", username="otherch")
        mock.add_member(cid, uid, "member")    # bot admin, user not admin
        msg = MockMessage(1, MockChat(uid), text="/addchnl @otherch", from_user=user)
        await channels.addchnl_cmd(mock, msg)
        assert await db.get_user_channel(uid, cid) is None
        assert "admin" in mock.find(uid)[-1].text.lower()

    asyncio.run(run())


# --------------------------------------------------------------------------- admin + misc
def test_admin_toggles_and_session_guard(monkeypatch, mock_client):
    async def run():
        await db.init()
        mock = mock_client
        uid = config.OWNER_ID
        owner = MockUser(uid, "Owner", "owner")
        monkeypatch.setattr(config, "SESSION", "")
        monkeypatch.setattr(config, "SEPARATE_CHANNEL_UPLOAD", False)
        monkeypatch.setattr(config, "MAPPING_BATCH_MODE", True)
        await db.set_setting("separate_upload", "0")
        await db.set_setting("mapping_mode", "1")
        user_session.reset_client()
        cb = MockCallbackQuery(data="adm:toggle:separate_upload", from_user=owner,
                               message=MockMessage(1, MockChat(uid), text="manage"))
        await admin.cb_admin(mock, cb, "toggle", "separate_upload")
        assert config.SEPARATE_CHANNEL_UPLOAD is False
        assert cb.answers[-1][1] is True and "SESSION" in (cb.answers[-1][0] or "")

        monkeypatch.setattr(config, "SESSION", "fake")
        monkeypatch.setattr(config, "API_ID", 1)
        monkeypatch.setattr(config, "API_HASH", "h")
        cb2 = MockCallbackQuery(data="adm:toggle:separate_upload", from_user=owner,
                                message=MockMessage(2, MockChat(uid), text="manage"))
        await admin.cb_admin(mock, cb2, "toggle", "separate_upload")
        assert config.SEPARATE_CHANNEL_UPLOAD is True
        assert await db.get_setting("separate_upload", "0") == "1"
        # restore
        await db.set_setting("separate_upload", "0")
        monkeypatch.setattr(config, "SEPARATE_CHANNEL_UPLOAD", False)

        cb3 = MockCallbackQuery(data="adm:toggle:mapping_mode", from_user=owner,
                                message=MockMessage(3, MockChat(uid), text="manage"))
        await admin.cb_admin(mock, cb3, "toggle", "mapping_mode")
        assert config.MAPPING_BATCH_MODE is False
        await db.set_setting("mapping_mode", "1")
        monkeypatch.setattr(config, "MAPPING_BATCH_MODE", True)

        # fsub / maps panels open from the manage card
        cb4 = MockCallbackQuery(data="adm:fsub", from_user=owner,
                                message=MockMessage(4, MockChat(uid), text="manage"))
        await admin.cb_admin(mock, cb4, "fsub", "")
        assert "Force-sub" in mock.edits[-1]["text"]
        cb5 = MockCallbackQuery(data="adm:maps", from_user=owner,
                                message=MockMessage(5, MockChat(uid), text="manage"))
        await admin.cb_admin(mock, cb5, "maps", "")
        assert "Mapped" in mock.edits[-1]["text"]

    asyncio.run(run())


def test_getlog_sends_log_file(monkeypatch, tmp_path, mock_client):
    async def run():
        await db.init()
        mock = mock_client
        log_file = tmp_path / "AutoAnimeBot.log"
        log_file.write_text("2026-01-01 INFO test log line\n")
        monkeypatch.setattr(config, "LOG_FILE", str(log_file))
        owner = MockUser(config.OWNER_ID, "Owner", "owner")
        msg = MockMessage(1, MockChat(owner.id), text="/getlog", from_user=owner)
        await admin.getlog_cmd(mock, msg)
        docs = [m for m in mock.find(owner.id) if m.kind == "document"]
        assert docs and docs[-1].caption and "AutoAnimeBot.log" in docs[-1].caption
        assert "Log file" in mock.find(owner.id)[-1].text

    asyncio.run(run())


def test_allowlist_blocks_other_users(monkeypatch, mock_client):
    async def run():
        await db.init()
        monkeypatch.setattr(config, "ALLOWED_USERS", [555])
        from autoanime.handlers.common import gate
        user = MockUser(7788, "Nope", "nope")
        msg = MockMessage(1, MockChat(7788), text="/start", from_user=user)
        assert await gate(mock_client, msg) is False
        assert "Private bot" in mock_client.find(7788)[-1].text
        allowed = MockMessage(2, MockChat(555), text="/start", from_user=MockUser(555, "Yes", "yes"))
        assert await gate(mock_client, allowed) is True

    asyncio.run(run())


def test_cancel_clears_pending_and_stops_broadcast(mock_client):
    async def run():
        await db.init()
        uid = config.OWNER_ID
        owner = MockUser(uid, "Owner", "owner")
        PENDING[uid] = {"mode": "range", "token": "x", "idx": 0}
        msg = MockMessage(1, MockChat(uid), text="/cancel", from_user=owner)
        await admin.cancel_cmd(mock_client, msg)
        assert uid not in PENDING
        assert uid in admin._BROADCAST_STOP
        admin._BROADCAST_STOP.discard(uid)
        assert "Cancelled" in mock_client.find(uid)[-1].text

    asyncio.run(run())


def test_range_quality_buttons_callback_bytes():
    markup = range_quality_buttons("abcd1234", 0, "1", "100", [0, 2])
    for b in _buttons(markup):
        if b.callback_data:
            assert len(str(b.callback_data).encode()) <= 64
    assert any("📥 Start Download" == b.text for b in _buttons(markup))
    assert sum(1 for b in _buttons(markup) if (b.text or "").startswith("✅ ")) == 2


def test_home_card_lists_new_features():
    html = cards.home_card("Auto Anime Bot", "Tester", {"users": 1})
    assert "Favorites" in html and "ranges" in html
    labels = _texts(cards.home_buttons())
    assert "❤ Favorites" in labels and "⚙️ Settings" in labels



def test_new_cards_are_balanced_html():
    from html.parser import HTMLParser

    class Balance(HTMLParser):
        VOID = {"br", "hr", "img", "input"}

        def __init__(self):
            super().__init__()
            self.stack, self.errors = [], []

        def handle_starttag(self, tag, attrs):
            if tag not in self.VOID:
                self.stack.append(tag)

        def handle_endtag(self, tag):
            if tag in self.VOID:
                return
            if not self.stack or self.stack[-1] != tag:
                self.errors.append(tag)
            else:
                self.stack.pop()

    htmls = [
        cards.favorites_card([]),
        cards.favorites_card([{"title": "A", "provider": "hianime"}]),
        cards.fsub_admin_card([{"chat_id": -1, "title": "T", "mode": "on"}], [("Active", "1")]),
        cards.fsub_admin_card([], [("Active", "0")]),
        cards.user_channels_card([{"chat_id": -1, "title": "T"}], "Brand"),
        cards.user_channels_card([], ""),
        cards.mapped_card([]),
        cards.mapped_card([{"anime_key": "solo", "chat_id": -1, "title": "T", "username": "u"}]),
        cards.range_prompt_card("Show", 12, max_count=100),
        cards.range_prompt_card("Manga", 12, manga=True),
        cards.brand_card("Brand"),
        cards.channel_pick_card([], False),
        cards.channel_pick_card([{"chat_id": -1, "title": "T"}], True),
    ]
    for html in htmls:
        parser = Balance()
        parser.feed(html)
        parser.close()
        assert not parser.errors and not parser.stack, (parser.errors, parser.stack, html[:80])
