"""Mock Telegram client + encode/upload/callback flow (no bot token needed)."""

import shutil
import subprocess
from pathlib import Path

import pytest

import config
from autoanime import db as db_module
from autoanime.handlers import callbacks
from autoanime.services.jobs import Job, manager
from autoanime.services.encoder import active_qualities
from autoanime.testing import MockCallbackQuery, MockChat, MockClient, MockMessage, MockUser
from autoanime.ui.send import LivePanel
from autoanime.ui.templates import make_ep_key


def _buttons(markup):
    return [b for row in markup.inline_keyboard for b in row]


def test_mock_client_basics():
    import asyncio

    async def run():
        c = MockClient()
        me = await c.get_me()
        assert me.username == "mock_bot"
        m = await c.send_message(123, "hello")
        assert m.text == "hello"
        await c.edit_message_text(chat_id=123, message_id=m.id, text="edited")
        assert m.text == "edited"
        copied = await c.copy_message(chat_id=5, from_chat_id=123, message_id=m.id)
        assert copied.chat.id == 5 and c.copied[0]["to"] == 5
        await c.delete_messages(123, [m.id])
        assert c.deleted

    asyncio.run(run())


def _make_clip(path: Path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        config.FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=24:duration=1.2",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=1.2",
        "-shortest", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "30",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "64k", str(path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0 or not path.exists():
        pytest.skip("ffmpeg sample clip could not be generated in this environment")
    return str(path)


def test_encode_upload_and_quality_callback(tmp_path, monkeypatch, mock_client):
    import asyncio

    main_ch = -100999888777
    monkeypatch.setattr(config, "MAIN_CHANNEL", main_ch)
    monkeypatch.setattr(config, "LOG_CHANNEL", 0)
    monkeypatch.setattr(config, "BACKUP_CHANNEL", 0)
    monkeypatch.setattr(config, "CLOUD_CHANNEL", 0)
    monkeypatch.setattr(config, "BOT_USERNAME", "mock_bot")
    monkeypatch.setattr(config, "OG_UPLOAD", False)
    monkeypatch.setattr(config, "SS_UPLOAD", False)
    monkeypatch.setattr(config, "ENCODE_ENABLED", True)
    monkeypatch.setattr(config, "LOG_ON_MAIN", False)

    workdir = tmp_path / "job"
    source = _make_clip(workdir / "source.mp4")
    mock = mock_client
    user = MockUser(999, "Tester", "tester")

    async def run():
        await db_module.db.init()
        job = Job(
            kind="episode", user_id=999, chat_id=999, title="Pytest Show",
            season="1", episode="1", source="hianime",
            qualities=["480p", "720p"], announce=True,
        )
        manager.attach(mock)
        panel = LivePanel(mock, 999, "<b>start</b>")
        await panel.start()
        await manager._encode_and_publish(job, source, workdir, panel)

        ep_key = make_ep_key("Pytest Show", "1", "1")
        rows = await db_module.db.get_files(ep_key)
        assert sorted(r["quality"] for r in rows) == ["0", "1"]

        posts = mock.find(main_ch)
        assert posts, "no channel post"
        post = posts[-1]
        assert "Pytest Show" in (post.caption or "")
        assert "Quality" in (post.caption or "")
        texts = [b.text for b in _buttons(post.reply_markup)]
        assert any("480p" in t for t in texts) and any("720p" in t for t in texts)
        urls = [b.url for b in _buttons(post.reply_markup) if getattr(b, "url", None)]
        assert len([u for u in urls if "t.me/mock_bot?start=dl_" in u]) == 2

        # PM card carries callback quality buttons
        pm_get = []
        for m in mock.find(999):
            if m.reply_markup:
                pm_get += [b.callback_data for b in _buttons(m.reply_markup)
                           if (b.callback_data or "").startswith(f"get:{ep_key}:")]
        assert sorted(pm_get) == [f"get:{ep_key}:0", f"get:{ep_key}:1"]

        # pressing the 480p callback copies the stored file to the user
        cb = MockCallbackQuery(data=f"get:{ep_key}:0", from_user=user,
                               message=MockMessage(1, MockChat(999), text="card"))
        await callbacks._get_file(mock, cb, cb.data)
        assert mock.copied and mock.copied[-1]["to"] == 999
        assert mock.copied[-1]["from"] == main_ch
        assert cb.answers and "Sent" in (cb.answers[-1][0] or "")

    try:
        asyncio.run(run())
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def test_active_qualities_count():
    assert len(active_qualities()) == 5
