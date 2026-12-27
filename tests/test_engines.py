"""Pass 5: download engine layer (fallback order, stats, /engines)."""

from __future__ import annotations

import asyncio
import http.server
import os
import stat
import subprocess
import threading
from pathlib import Path

import pytest

import config
from autoanime.services import engines
from autoanime.services import tube as tube_service
from autoanime.testing import MockCallbackQuery, MockChat, MockMessage, MockUser

PAYLOAD = (b"0123456789abcdef" * 16384)  # 256 KB


class _RangeHandler(http.server.BaseHTTPRequestHandler):
    files: dict[str, bytes] = {}
    requests: list[dict] = []

    def log_message(self, *args):  # noqa: D401
        return

    def do_GET(self):  # noqa: N802
        self.requests.append({"path": self.path, "range": self.headers.get("Range"),
                              "ua": self.headers.get("User-Agent")})
        data = self.files.get(self.path.split("?", 1)[0])
        if data is None:
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"not found")
            return
        start = 0
        rng = self.headers.get("Range")
        if rng and rng.startswith("bytes="):
            try:
                start = int(rng.split("=", 1)[1].split("-", 1)[0] or 0)
            except ValueError:
                start = 0
        if start:
            self.send_response(206)
            body = data[start:]
            self.send_header("Content-Range", f"bytes {start}-{len(data) - 1}/{len(data)}")
        else:
            self.send_response(200)
            body = data
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Type", "video/mp4")
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture
def server():
    _RangeHandler.files = {"/file.mp4": PAYLOAD, "/small.bin": b"ENGINE-TEST" * 100}
    _RangeHandler.requests = []
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _RangeHandler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    try:
        yield base, _RangeHandler.requests
    finally:
        httpd.shutdown()
        httpd.server_close()


@pytest.fixture(autouse=True)
def _clean_stats():
    engines.reset_stats()
    yield
    engines.reset_stats()


# --------------------------------------------------------------------------- order / stats
def test_engine_order_by_source_kind(monkeypatch):
    monkeypatch.setattr(config, "DOWNLOAD_ENGINES", "")
    hls = engines.order_for("https://cdn.example/master.m3u8?t=1")
    assert hls[0] == "ffmpeg_hls" and "ytdlp" in hls and "aria2_cli" in hls
    direct = engines.order_for("https://cdn.example/ep.mp4")
    assert direct[:2] == ["aria2_rpc", "aria2_cli"] and "http" in direct and "curl_cffi" in direct
    page = engines.order_for("https://site.example/watch/123", kind="tube_page")
    assert page[0] == "ytdlp"
    sample = engines.order_for("https://cdn.example/ep.mp4", max_bytes=1000)
    assert "aria2_cli" not in sample and "aria2_rpc" not in sample and "http" in sample
    monkeypatch.setattr(config, "DOWNLOAD_ENGINES", "http, aria2_cli")
    custom = engines.order_for("https://cdn.example/ep.mp4")
    assert custom[:2] == ["http", "aria2_cli"]
    assert engines.guess_ext("https://x/a.m3u8") == ".mkv"
    assert engines.guess_ext("https://x/video.mp4?x=1") == ".mp4"
    assert set(engines.availability()) == set(engines.ENGINE_NAMES)


def test_stats_and_record():
    engines.record("http", True)
    engines.record("http", False, "boom")
    engines.record("ytdlp", True)
    snap = engines.stats()
    assert snap["engines"]["http"]["success"] == 1
    assert snap["engines"]["http"]["failure"] == 1
    assert snap["engines"]["http"]["last_error"] == "boom"
    assert snap["last_win"] == "ytdlp" and snap["wins"]["http"] == 1


# --------------------------------------------------------------------------- HTTP stream + resume
def test_http_engine_download_and_range_resume(server, tmp_path):
    base, requests = server
    res = engines.download(base + "/file.mp4", tmp_path, "out.mp4", order=["http"], kind="direct")
    assert res["engine"] == "http" and Path(res["path"]).read_bytes() == PAYLOAD
    assert requests[-1]["range"] is None

    # resume: a partial .part file is continued with a Range header
    dest = tmp_path / "resume.mp4"
    (tmp_path / "resume.mp4.part").write_bytes(PAYLOAD[:1000])
    res2 = engines.download(base + "/file.mp4", tmp_path, "resume.mp4", order=["http"], kind="direct")
    assert Path(res2["path"]).read_bytes() == PAYLOAD and dest.exists()
    assert requests[-1]["range"] == "bytes=1000-"
    assert not (tmp_path / "resume.mp4.part").exists()
    assert engines.stats()["engines"]["http"]["success"] == 2


def test_curl_cffi_engine_real_download(server, tmp_path):
    base, requests = server
    res = engines.download(base + "/small.bin", tmp_path, "small.bin", order=["curl_cffi"], kind="direct")
    assert res["engine"] == "curl_cffi"
    assert Path(res["path"]).read_bytes() == b"ENGINE-TEST" * 100
    assert "Chrome" in (requests[-1]["ua"] or "")


def test_http_engine_error_counts_failure(server, tmp_path):
    base, _ = server
    with pytest.raises(engines.EngineError) as exc:
        engines.download(base + "/missing.mp4", tmp_path, "x.mp4", order=["http"])
    assert "HTTP 404" in str(exc.value)
    assert engines.stats()["engines"]["http"]["failure"] == 1


# --------------------------------------------------------------------------- aria2 CLI / RPC
def _fake_aria2(tmp_path: Path, *, exit_code: int = 0, body: bytes = b"ARIA2DATA") -> Path:
    script = tmp_path / "fake_aria2c.py"
    script.write_text(
        "#!/usr/bin/env python3\n"
        "import argparse, sys\n"
        "p = argparse.ArgumentParser()\n"
        "p.add_argument('--dir'); p.add_argument('--out')\n"
        "args, rest = p.parse_known_args()\n"
        "open(sys.argv[0] + '.argv', 'w').write(' '.join(sys.argv[1:]))\n"
        "print('37% [1.0MiB/2.7MiB CN:4 DL:1.2MiB/s]')\n"
        f"sys.exit({exit_code})\n"
    )
    # the body write happens only on success via a second script
    if exit_code == 0:
        script.write_text(
            "#!/usr/bin/env python3\n"
            "import argparse, sys\n"
            "from pathlib import Path\n"
            "p = argparse.ArgumentParser()\n"
            "p.add_argument('--dir'); p.add_argument('--out')\n"
            "args, rest = p.parse_known_args()\n"
            "Path(sys.argv[0] + '.argv').write_text(' '.join(sys.argv[1:]))\n"
            "Path(args.dir, args.out).write_bytes(" + repr(body) + ")\n"
            "print('37% [1.0MiB/2.7MiB CN:4 DL:1.2MiB/s]')\n"
        )
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return script


def test_aria2_cli_engine_with_fake_binary(monkeypatch, tmp_path):
    fake = _fake_aria2(tmp_path)
    monkeypatch.setattr(config, "ARIA2C", str(fake))
    q = __import__("queue").Queue()
    res = engines.download("https://cdn.example/file.mp4", tmp_path / "dl", "file.mp4",
                           headers={"Referer": "https://site.example/"}, order=["aria2_cli"],
                           progress_q=q, kind="direct")
    assert res["engine"] == "aria2_cli"
    assert Path(res["path"]).read_bytes() == b"ARIA2DATA"
    argv = Path(str(fake) + ".argv").read_text()
    assert "--split=16" in argv and "--header" in argv and "Referer: https://site.example/" in argv
    events = []
    while not q.empty():
        events.append(q.get_nowait())
    assert any(e.get("engine") == "aria2_cli" for e in events)
    assert any("37" in str(e.get("percent")) for e in events)
    assert engines.stats()["engines"]["aria2_cli"]["success"] == 1


def test_fallback_after_engine_failure_records_stats(monkeypatch, tmp_path, server):
    base, _ = server
    fake = _fake_aria2(tmp_path, exit_code=3)
    monkeypatch.setattr(config, "ARIA2C", str(fake))
    q = __import__("queue").Queue()
    res = engines.download(base + "/file.mp4", tmp_path / "dl", "file.mp4",
                           order=["aria2_cli", "http"], progress_q=q, kind="direct")
    assert res["engine"] == "http"
    assert [t["engine"] for t in res["tried"]] == ["aria2_cli", "http"]
    assert res["tried"][0]["ok"] is False and "exit 3" in res["tried"][0]["error"]
    snap = engines.stats()
    assert snap["engines"]["aria2_cli"]["failure"] == 1 and snap["engines"]["http"]["success"] == 1
    assert snap["last_win"] == "http"
    events = []
    while not q.empty():
        events.append(q.get_nowait())
    assert any(e.get("engine") == "http" for e in events)
    assert any("Engine:" in str(e.get("status")) for e in events)


def test_aria2_rpc_engine_with_mock_rpc(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "ARIA2_RPC", "http://rpc.test/jsonrpc")
    monkeypatch.setattr(config, "ARIA2_SECRET", "sec")
    monkeypatch.setattr(config, "ARIA2_MAX_CONN", 8)
    calls: list[dict] = []
    state = {"polls": 0}

    class FakeResp:
        def __init__(self, data):
            self._data = data

        def raise_for_status(self):
            return None

        def json(self):
            return self._data

    def fake_post(url, json=None, timeout=None):
        calls.append(json)
        method = json["method"]
        if method == "aria2.addUri":
            return FakeResp({"result": "gid-1"})
        if method == "aria2.tellStatus":
            state["polls"] += 1
            if state["polls"] == 1:
                return FakeResp({"result": {"status": "active", "completedLength": "10", "totalLength": "20"}})
            (tmp_path / "rpc.mp4").write_bytes(b"RPC-DATA")
            return FakeResp({"result": {"status": "complete", "completedLength": "20", "totalLength": "20"}})
        return FakeResp({"result": "OK"})

    import httpx
    monkeypatch.setattr(httpx, "post", fake_post)
    res = engines.download("https://cdn.example/rpc.mp4", tmp_path, "rpc.mp4",
                           headers={"Cookie": "a=b"}, order=["aria2_rpc"], kind="direct")
    assert res["engine"] == "aria2_rpc" and Path(res["path"]).read_bytes() == b"RPC-DATA"
    add = calls[0]
    assert add["method"] == "aria2.addUri" and add["params"][0] == "token:sec"
    opts = add["params"][2]
    assert opts["split"] == "8" and "Cookie: a=b" in opts["header"]
    assert engines.stats()["engines"]["aria2_rpc"]["success"] == 1


def test_aria2_rpc_error_message(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "ARIA2_RPC", "http://rpc.test/jsonrpc")
    monkeypatch.setattr(config, "ARIA2_SECRET", "")

    class FakeResp:
        def __init__(self, data):
            self._data = data

        def raise_for_status(self):
            return None

        def json(self):
            return self._data

    def fake_post(url, json=None, timeout=None):
        if json["method"] == "aria2.addUri":
            return FakeResp({"result": "gid-2"})
        return FakeResp({"result": {"status": "error", "errorMessage": "disk full"}})

    import httpx
    monkeypatch.setattr(httpx, "post", fake_post)
    with pytest.raises(engines.EngineError) as exc:
        engines.download("https://cdn.example/a.mp4", tmp_path, "a.mp4", order=["aria2_rpc"])
    assert "disk full" in str(exc.value)
    assert engines.stats()["engines"]["aria2_rpc"]["failure"] == 1


# --------------------------------------------------------------------------- yt-dlp / ffmpeg engines
def test_ytdlp_engine_mock(monkeypatch, tmp_path):
    import yt_dlp

    seen = {}

    class FakeYDL:
        def __init__(self, opts):
            seen.update(opts)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def extract_info(self, url, download=True):
            seen["url"] = url
            out = Path(self.tmpl().replace("%(ext)s", "mp4"))
            out.write_bytes(b"YTDLP-DATA")
            for hook in seen.get("progress_hooks", []):
                hook({"status": "downloading", "downloaded_bytes": 5, "total_bytes": 10})
                hook({"status": "finished"})
            return {"title": "x"}

        def tmpl(self):
            return seen["outtmpl"]

    monkeypatch.setattr(yt_dlp, "YoutubeDL", FakeYDL)
    res = engines.download("https://site.example/watch/1", tmp_path, "video.mp4", order=["ytdlp"])
    assert res["engine"] == "ytdlp" and Path(res["path"]).read_bytes() == b"YTDLP-DATA"
    assert seen["url"] == "https://site.example/watch/1" and "merge_output_format" in seen
    assert engines.stats()["engines"]["ytdlp"]["success"] == 1


def test_ytdlp_engine_sample_cancel(monkeypatch, tmp_path):
    import yt_dlp

    class FakeYDL:
        def __init__(self, opts):
            self.opts = opts

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def extract_info(self, url, download=True):
            Path(self.opts["outtmpl"].replace("%(ext)s", "mp4") + ".part").write_bytes(b"PART")
            for hook in self.opts["progress_hooks"]:
                hook({"status": "downloading", "downloaded_bytes": 50, "total_bytes": 100})
            return {}

    monkeypatch.setattr(yt_dlp, "YoutubeDL", FakeYDL)
    res = engines.download("https://site.example/watch/2", tmp_path, "video.mp4",
                           order=["ytdlp"], max_bytes=10)
    assert res["partial"] is True and Path(res["path"]).exists()


def test_ffmpeg_engine_real_download(server, tmp_path):
    base, _ = server
    clip = tmp_path / "clip.mp4"
    cmd = [config.FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
           "-f", "lavfi", "-i", "testsrc2=size=160x120:rate=15:duration=0.5",
           "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(clip)]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0 or not clip.exists():
        pytest.skip("ffmpeg sample clip unavailable")
    _RangeHandler.files["/clip.mp4"] = clip.read_bytes()
    res = engines.download(base + "/clip.mp4", tmp_path / "out", "out.mp4",
                           order=["ffmpeg_hls"], kind="direct")
    assert res["engine"] == "ffmpeg_hls"
    assert Path(res["path"]).stat().st_size > 1000
    assert engines.stats()["engines"]["ffmpeg_hls"]["success"] == 1


# --------------------------------------------------------------------------- integrations
def test_streamdl_wrapper_uses_engine_layer(monkeypatch, server, tmp_path):
    from anime_sources.streamdl import download_stream
    base, _ = server
    monkeypatch.setattr(config, "DOWNLOAD_ENGINES", "http")
    q = __import__("queue").Queue()
    path = download_stream(base + "/file.mp4", {}, tmp_path, "ep1", "Show EP 1", q, dl_type="sub")
    assert Path(path).read_bytes() == PAYLOAD
    events = []
    while not q.empty():
        events.append(q.get_nowait())
    assert any(e.get("engine") == "http" for e in events)
    assert any("Engine:" in str(e.get("status")) for e in events)


def test_tube_download_falls_back_from_ytdlp(monkeypatch, server, tmp_path):
    import yt_dlp
    from tube_sources import ResolvedStream

    base, _ = server
    monkeypatch.setattr(config, "DOWNLOAD_ENGINES", "http")

    class FailingYDL:
        def __init__(self, opts):
            self.opts = opts

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def extract_info(self, url, download=True):
            raise RuntimeError("extractor blocked")

    monkeypatch.setattr(yt_dlp, "YoutubeDL", FailingYDL)
    res_obj = ResolvedStream(title="Fallback Video", stream_url=base + "/file.mp4",
                             page_url="https://tube.example/watch/1", source="fake", headers={})
    monkeypatch.setattr(tube_service, "resolve_tube", lambda url, source_id=None: res_obj)
    q = __import__("queue").Queue()
    res = tube_service.download_tube("https://tube.example/watch/1", tmp_path / "tube",
                                     progress_q=q, resolved=res_obj)
    assert res["ok"] is True and res["engine"] == "http"
    assert Path(res["file"]).read_bytes() == PAYLOAD
    snap = engines.stats()
    assert snap["engines"]["ytdlp"]["failure"] == 1 and snap["engines"]["http"]["success"] == 1
    events = []
    while not q.empty():
        events.append(q.get_nowait())
    assert any(e.get("engine") == "http" for e in events)


def test_jobs_drain_and_progress_show_engine():
    from autoanime.services.jobs import Job, JobManager, _drain_dl
    q = __import__("queue").Queue()
    state: dict = {}
    q.put({"engine": "ffmpeg_hls"})
    q.put({"percent": "50%", "speed": "2 MB/s"})
    _drain_dl(q, state)
    assert state["engine"] == "ffmpeg_hls" and state["percent"] == 50.0
    job = Job(kind="episode", user_id=1, chat_id=1, title="Engine Show", episode="2")
    job.extra["engine"] = "curl_cffi"
    from autoanime.services.jobs import _engine_label
    html = JobManager._progress_html(
        job, "Uploading", 85, [("⚙️ Download engine", _engine_label(job.extra["engine"]))], None)
    assert "Download engine" in html and "curl_cffi" in html
    assert _engine_label("http") == "HTTP range stream"
    assert _engine_label(None) == "auto"


def test_admin_engines_view_and_manage_button(monkeypatch, mock_client):
    async def run():
        from autoanime import db as db_module
        from autoanime.handlers import admin
        await db_module.db.init()
        mock = mock_client
        owner = MockUser(config.OWNER_ID, "Owner", "owner")
        msg = MockMessage(1, MockChat(owner.id), text="/engines", from_user=owner)
        await admin.engines_cmd(mock, msg)
        card = mock.find(owner.id)[-1]
        assert "Download engines" in card.text and "ffmpeg_hls" in card.text and "http" in card.text
        cb = MockCallbackQuery(data="adm:engines", from_user=owner,
                               message=MockMessage(2, MockChat(owner.id), text="manage"))
        await admin.cb_admin(mock, cb, "engines", "")
        assert "Download engines" in mock.edits[-1]["text"]

        def fake_download(url, dest_dir, filename, **kw):
            return {"ok": True, "path": str(Path(dest_dir) / filename), "engine": "http", "bytes": 42}

        monkeypatch.setattr(engines, "download", fake_download)
        cb2 = MockCallbackQuery(data="adm:enginetest", from_user=owner,
                                message=MockMessage(3, MockChat(owner.id), text="engines"))
        await admin.cb_admin(mock, cb2, "enginetest", "")
        assert any("Engine http downloaded" in (a[0] or "") for a in cb2.answers)

        from autoanime.handlers.admin import _manage_buttons
        datas = [b.callback_data for row in _manage_buttons().inline_keyboard for b in row]
        assert "adm:engines" in datas

    asyncio.run(run())


def test_manage_card_and_start_help_mention_engines():
    from autoanime.handlers import _command_map
    from autoanime.handlers.start import HELP_COMMANDS
    assert "engines" in _command_map()
    assert any(c == "engines" for c, _ in HELP_COMMANDS)
