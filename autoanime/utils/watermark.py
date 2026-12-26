"""Invisible LSB watermark for posters / images.

Adapted from abhinai2244/Anime-Poster-Bot watermark.py (GPL-3.0): embeds a
short text tag into the least-significant bits of the image pixels so the bot
can prove a poster came from it.  Works on lossless images (PNG/BMP).

CLI:
    python -m autoanime.utils.watermark embed poster.png "MyBrand"
    python -m autoanime.utils.watermark verify poster.png
"""

from __future__ import annotations

import sys
from pathlib import Path

_MAGIC = b"AABWM1|"


def _text_to_bits(text: str) -> list[int]:
    data = _MAGIC + text.encode("utf-8") + b"\x00"
    bits: list[int] = []
    for byte in data:
        for shift in range(7, -1, -1):
            bits.append((byte >> shift) & 1)
    return bits


def _bits_to_text(bits: list[int]) -> str | None:
    raw = bytearray()
    for i in range(0, len(bits) - 7, 8):
        byte = 0
        for b in bits[i:i + 8]:
            byte = (byte << 1) | b
        raw.append(byte)
    data = bytes(raw)
    if not data.startswith(_MAGIC):
        return None
    body = data[len(_MAGIC):].split(b"\x00", 1)[0]
    try:
        return body.decode("utf-8")
    except UnicodeDecodeError:
        return None


def embed_watermark(image_path: str | Path, text: str, out_path: str | Path | None = None) -> Path:
    """Write `text` into the LSBs of the image pixels; returns the output path."""
    from PIL import Image
    src = Path(image_path)
    dest = Path(out_path) if out_path else src
    img = Image.open(src).convert("RGB")
    raw = bytearray(img.tobytes())
    bits = _text_to_bits(text)
    if len(bits) > len(raw):
        raise ValueError("image is too small for this watermark text")
    for i, bit in enumerate(bits):
        raw[i] = (raw[i] & 0xFE) | bit
    out = Image.frombytes("RGB", img.size, bytes(raw))
    dest.parent.mkdir(parents=True, exist_ok=True)
    out.save(dest, "PNG")
    return dest


def verify_watermark(image_path: str | Path) -> str | None:
    """Return the embedded text, or None when the image has no watermark."""
    from PIL import Image
    img = Image.open(image_path).convert("RGB")
    raw = img.tobytes()
    max_bits = min(len(raw), 8 * 512)
    bits = [raw[i] & 1 for i in range(max_bits)]
    return _bits_to_text(bits)


def default_key() -> str:
    try:
        import config
        return config.WATERMARK_KEY or config.BRAND_NAME or "Auto Anime Bot"
    except Exception:  # noqa: BLE001
        return "Auto Anime Bot"


def _main(argv: list[str]) -> int:
    if len(argv) < 3:
        print("usage: watermark embed <img> [text] | verify <img>")
        return 2
    cmd, img = argv[1], argv[2]
    if cmd == "embed":
        text = argv[3] if len(argv) > 3 else default_key()
        print(embed_watermark(img, text))
        return 0
    if cmd == "verify":
        found = verify_watermark(img)
        print(found if found else "no watermark found")
        return 0 if found else 1
    print("unknown command")
    return 2


if __name__ == "__main__":
    sys.exit(_main(sys.argv))
