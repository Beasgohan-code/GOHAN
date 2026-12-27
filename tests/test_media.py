"""Media helper tests (ffmpeg mocked)."""

from __future__ import annotations

from pathlib import Path
from unittest import mock

import autoanime.services.media as media


def test_extract_frame_uses_ffmpeg(tmp_path):
    video = tmp_path / "v.mp4"
    video.write_bytes(b"x")
    out = tmp_path / "frame.jpg"

    def fake_run(cmd, *a, **k):
        Path(cmd[-1]).write_bytes(b"FRAME")
        class R:
            returncode = 0
        return R()

    with mock.patch("subprocess.run", side_effect=fake_run):
        res = media.extract_frame(video, out, at=3.0)
    assert res == str(out)
    assert out.exists()


def test_extract_frame_fallback_first(tmp_path):
    video = tmp_path / "v.mp4"
    video.write_bytes(b"x")
    out = tmp_path / "frame.jpg"

    calls = {"n": 0}

    def fake_run(cmd, *a, **k):
        calls["n"] += 1
        class R:
            returncode = 1
        return R()

    with mock.patch("subprocess.run", side_effect=fake_run):
        res = media.extract_frame(video, out, at=3.0)
    assert res is None
    assert calls["n"] == 2  # tried at=3 and fallback 0


def test_set_metadata_success(tmp_path):
    path = tmp_path / "a.mp4"
    path.write_bytes(b"DATA")

    def fake_run(cmd, *a, **k):
        # write the tmp output path (last arg)
        Path(cmd[-1]).write_bytes(b"NEW")
        class R:
            returncode = 0
        return R()

    with mock.patch("subprocess.run", side_effect=fake_run):
        ok = media.set_metadata(path, title="T", performer="P", duration=10.0)
    assert ok is True
    assert path.read_bytes() == b"NEW"


def test_make_cover_success(tmp_path):
    src = tmp_path / "img.jpg"
    src.write_bytes(b"IMG")
    out = tmp_path / "cover.jpg"

    def fake_run(cmd, *a, **k):
        Path(cmd[-1]).write_bytes(b"COVER")
        class R:
            returncode = 0
        return R()

    with mock.patch("subprocess.run", side_effect=fake_run):
        res = media.make_cover(src, out)
    assert res == str(out)
    assert out.exists()
