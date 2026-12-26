import config
from autoanime.utils.watermark import (
    default_key, embed_watermark, verify_watermark,
)


def test_watermark_embed_and_verify(tmp_path, monkeypatch):
    from PIL import Image
    img = Image.new("RGB", (160, 120), (120, 40, 200))
    src = tmp_path / "poster.png"
    img.save(src)

    assert verify_watermark(src) is None
    out = embed_watermark(src, "Auto Anime Bot 2026", tmp_path / "wm.png")
    assert verify_watermark(out) == "Auto Anime Bot 2026"
    # in-place embed
    embed_watermark(src, "second tag")
    assert verify_watermark(src) == "second tag"


def test_default_key_uses_config(monkeypatch):
    monkeypatch.setattr(config, "WATERMARK_KEY", "secret-key")
    assert default_key() == "secret-key"
    monkeypatch.setattr(config, "WATERMARK_KEY", "")
    monkeypatch.setattr(config, "BRAND_NAME", "Auto Anime")
    assert default_key() == "Auto Anime"
