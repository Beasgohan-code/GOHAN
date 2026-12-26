from autoanime.services.extras import channel_post_url, format_media_info, media_info


def test_channel_post_url():
    assert channel_post_url(-1001234567890, 42) == "https://t.me/c/1234567890/42"
    assert channel_post_url("@mychannel", 42) == "https://t.me/mychannel/42"


def test_format_media_info():
    text = format_media_info({
        "vcodec": "h264", "width": 1920, "height": 1080, "acodec": "aac",
        "duration": 95, "size": 1048576, "bit_rate": 1500000,
    })
    assert "h264 1920x1080" in text
    assert "1:35" in text
    assert "kbps" in text


def test_media_info_missing_file_is_safe(tmp_path):
    info = media_info(tmp_path / "missing.mp4")
    assert info["size"] == 0 and info["duration"] == 0.0
