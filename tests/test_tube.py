"""Tube source registry, parsers, keyboards and handler flow (no network)."""

import asyncio

import tube_sources as ts
from tube_sources.base import find_media_urls, pick_media
from tube_sources.sites import (
    HentaiCityTube, HentaiOceanTube, HentaiPlayTube, HentaiShTube,
    OnlyHentaiStuffTube, _ocean_parse,
)

EXPECTED_TUBE = {
    "hentaicity", "hentaiocean", "hentaicheeks", "hentaihavenli",
    "hentaish", "henvids", "hentaicab", "hentaigasm", "hmvmania",
    "myhentaimovie", "onlyhentaistuff", "hentaiplay",
}


def test_tube_registry_only_verified_sources():
    assert set(ts.TUBE_SOURCES) == EXPECTED_TUBE
    assert ts.TUBE_SOURCE_IDS == list(ts.TUBE_SOURCES)
    rows = ts.list_tube_sources()
    assert len(rows) == len(EXPECTED_TUBE)
    assert all(r["adult"] and r["name"] and r["base_url"] for r in rows)


def test_every_tube_source_instantiates_and_matches_its_host():
    for sid, src in ts.TUBE_SOURCES.items():
        assert src.id == sid
        assert callable(src.search) and callable(src.resolve)
        assert src.matches(src.base_url)


def test_source_for_url_and_generic_fallback():
    assert ts.source_for_url("https://hentaiocean.com/watch/x").id == "hentaiocean"
    assert ts.source_for_url("https://hentaicheeks.com/watch/x").id == "hentaicheeks"
    assert ts.source_for_url("https://example.com/video/1") is None
    assert callable(ts.resolve_generic)
    assert callable(ts.resolve_tube)


def test_hentaicity_parser_prefers_hls():
    html = (
        '<video><source src="https://hls.hentaicity.com/_hls/flv/0810/29284/,default,480p,720p,1080p,.mp4.urlset/master.m3u8?validfrom=1" type="application/x-mpegURL"></video>'
        '<meta property="og:video:url" content="https://www.hentaicity.com/flv/0810/29284/mobile.mp4">'
    )
    res = HentaiCityTube().parse_stream(html, "https://www.hentaicity.com/video/x.html")
    assert res.ext == "m3u8"
    assert res.stream_url.startswith("https://hls.hentaicity.com/")


def test_ocean_jsondata_resolves_download_url():
    html = (
        '<script> var jsondata = {"info":[{"urlname":"gals-fiction-1","videoname":"Gals\' Fiction 1"}],'
        '"mirrors":[{"mirrorurl":"https:\\/\\/w2.hentaiocean.com\\/play?vid=[HentaiOcean.com] Gals Fiction 01.mp4"}]} </script>'
    )
    res = _ocean_parse(html, "https://hentaiocean.com/embed/gals-fiction-1", "hentaiocean")
    assert res is not None
    assert res.stream_url == "https://w2.hentaiocean.com/download/[HentaiOcean.com]%20Gals%20Fiction%2001.mp4"
    assert res.headers["Referer"] == "https://hentaiocean.com/"
    # HentaiOceanTube also reads the same jsondata on a watch page
    res2 = HentaiOceanTube().parse_stream(html, "https://hentaiocean.com/watch/gals-fiction-1")
    assert res2.ext == "mp4" and "w2.hentaiocean.com/download/" in res2.stream_url


def test_onlyhentaistuff_skips_preview_and_gif():
    html = (
        'https://www.onlyhentaistuff.com/get_file/1/aaa/5000/5177/5177_preview.mp4/ '
        'https://www.onlyhentaistuff.com/get_file/1/bbb/5000/5177/5177_720p.mp4/?v-acctoken=x&amp;y=1 '
        'https://www.onlyhentaistuff.com/get_file/1/ccc/5000/5177/5177_1080p.mp4/?v-acctoken=x '
        'https://www.onlyhentaistuff.com/get_file/1/ddd/5000/5177/5177.mp4/?v-acctoken=x '
        'https://other.com/foo.gif'
    )
    best = OnlyHentaiStuffTube.pick_file(html)
    assert "5177_1080p.mp4" in best
    res = OnlyHentaiStuffTube().parse_stream(html, "https://www.onlyhentaistuff.com/videos/5177/x/")
    assert res.ext == "mp4" and "1080p" in res.stream_url


def test_hentaish_strips_trailing_backslash():
    html = 'var u = "https://edge1.hentai.sh/v/sakura-ep-2/master.m3u8?v=smy0oxf7h\\";'
    res = HentaiShTube().parse_stream(html, "https://hentai.sh/video/sakura-ep-2")
    assert res.stream_url.endswith("?v=smy0oxf7h")
    assert "%5C" not in res.stream_url


def test_hentaiplay_picks_mp4_source():
    html = '<video id="my-video" class="fluidplayer"><source src="https://hentaiplanet.info/Sakura-Episode-2-RAW.mp4" type="video/mp4"></video>'
    res = HentaiPlayTube().parse_stream(html, "https://hentaiplay.net/sakura-episode-2/")
    assert res.ext == "mp4" and res.stream_url.startswith("https://hentaiplanet.info/")


def test_generic_media_probe_skips_ads_and_prefers_m3u8():
    html = (
        '<iframe src="https://a.adtng.com/get/1"></iframe>'
        '<script>file: "https://cdn.example.com/a/preview.mp4"</script>'
        '<script>sources: [{"file":"https://cdn.example.com/v/master.m3u8?t=1"}]</script>'
    )
    urls = find_media_urls(html)
    assert urls == ["https://cdn.example.com/a/preview.mp4", "https://cdn.example.com/v/master.m3u8?t=1"]
    assert pick_media(urls) == "https://cdn.example.com/v/master.m3u8?t=1"


def test_tube_keyboards_callback_data_and_rows():
    from autoanime.ui.templates import tube_quality_buttons, tube_result_buttons

    results = [{"title": f"Result {i} title long enough", "source_name": "HentaiOcean"} for i in range(14)]
    rb = tube_result_buttons("abcd1234", results, 2)
    qb = tube_quality_buttons("abcd1234", 3)
    assert len(qb.inline_keyboard) == 5      # 5 qualities → 3 rows (2+2+1) + All 5 + nav
    for markup in (rb, qb):
        for row in markup.inline_keyboard:
            for b in row:
                cd = getattr(b, "callback_data", None)
                if cd is not None:
                    assert len(str(cd).encode()) <= 64


def test_tube_handler_pick_and_enqueue(mock_client):
    from autoanime.handlers import tube
    from autoanime.handlers.state import TUBE_CACHE
    from autoanime.services.jobs import manager
    from autoanime.testing import MockCallbackQuery, MockChat, MockMessage, MockUser

    token = "tubetok1"
    TUBE_CACHE[token] = {
        "query": "sakura",
        "results": [{"title": "Sakura Test", "url": "https://hentaiocean.com/watch/sakura-test",
                     "source": "hentaiocean", "source_name": "HentaiOcean", "poster": ""}],
        "ts": 0.0, "selected": None,
    }
    user = MockUser(999, "Tester", "tester")

    async def run():
        while not manager.queue.empty():
            manager.queue.get_nowait()
        cb = MockCallbackQuery(data=f"tpick:{token}:0", from_user=user,
                               message=MockMessage(1, MockChat(999), text="results"))
        await tube.cb_pick(mock_client, cb, token, "0")
        edited = mock_client.edits[-1]["reply_markup"]
        datas = [b.callback_data for row in edited.inline_keyboard for b in row
                 if (b.callback_data or "").startswith(f"tq:{token}:0:")]
        assert len(datas) == 5
        all_btn = [b.callback_data for row in edited.inline_keyboard for b in row
                   if b.callback_data == f"tqa:{token}:0"]
        assert all_btn

        cb2 = MockCallbackQuery(data=f"tqa:{token}:0", from_user=user,
                                message=MockMessage(1, MockChat(999), text="quality"))
        await tube.cb_download_all(mock_client, cb2, token, "0")
        job = manager.queue.get_nowait()
        assert job.kind == "tube" and job.url == "https://hentaiocean.com/watch/sakura-test"
        assert job.source == "hentaiocean" and len(job.qualities) == 5
        TUBE_CACHE.pop(token, None)

    asyncio.run(run())
