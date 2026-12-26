from autoanime.ui.templates import (
    decode_deeplink, encode_deeplink, episode_card_buttons,
)


def _buttons(markup):
    return [b for row in markup.inline_keyboard for b in row]


def test_deeplink_roundtrip():
    token = encode_deeplink("solo-leveling:1:5", 2)
    assert "=" not in token
    assert decode_deeplink(token) == ("solo-leveling:1:5", "2")
    assert decode_deeplink("not-valid-$$$") is None


def test_deeplink_accepts_string_quality_key():
    token = encode_deeplink("show:1:1", "og")
    assert decode_deeplink(token) == ("show:1:1", "og")


def test_pm_buttons_use_callbacks():
    markup = episode_card_buttons("show:1:1", [0, 1], extra=[("Original", "og")])
    datas = [b.callback_data for b in _buttons(markup) if b.callback_data]
    assert datas == ["get:show:1:1:0", "get:show:1:1:1", "get:show:1:1:og"]
    assert not [b for b in _buttons(markup) if b.url]


def test_channel_buttons_use_deep_links_and_sample():
    markup = episode_card_buttons(
        "show:1:1", [0], for_channel=True, bot_username="@mybot",
        extra=[("Original", "og")], sample_url="https://t.me/c/123/9",
    )
    urls = [b.url for b in _buttons(markup) if b.url]
    dl = [u for u in urls if "t.me/mybot?start=dl_" in u]
    assert len(dl) == 2
    token = dl[0].split("start=dl_", 1)[1]
    assert decode_deeplink(token) == ("show:1:1", "0")
    assert "https://t.me/c/123/9" in urls
    assert any("Sample & Screenshots" in b.text for b in _buttons(markup))


def test_channel_without_username_falls_back_to_callbacks():
    markup = episode_card_buttons("show:1:1", [0], for_channel=True, bot_username="")
    assert [b.callback_data for b in _buttons(markup) if b.callback_data] == ["get:show:1:1:0"]
