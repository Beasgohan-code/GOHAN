"""Source registry + health-check plumbing tests (no network)."""

from autoanime.services import manga as manga_service


EXPECTED_MANGA = {
    "flamecomics", "vortexscans",
    "demonicscans", "kingofshojo", "mangadass", "mangadistrict", "manhadna",
    "mangakatana", "mangaread", "manhuaplus", "mgeko", "manhwatop",
    "zazamanga",
    "athreascans",
    "richtoscan",
    "manhwabuddy",
    "tmomanhwa",
    "leermanhwas",
    "arenascan",
    "lagoonscans",
    "lectovela",
    "genztoons",
    "mangataro",
    "roliascan",
    "toongod",
    "manhwaclub",
    "hentaixdickgirl",
    "hotcabaretscan",
    "mangalivreto",
    "yurionair",
    "ngomik",
    "komikdewasaart",
    "komikdewasak",
    "komikindo",
    "komikmu",
    "komikstation",
    "mangasusu",
    "noromax",
    "rosyscans",
    "sasangeyou",
    "imhentai", "asmhentai", "hentaifox", "allporncomic", "pornhwaz",
    "hentaixdickgirl",
    "komikdewasaart",
    "komikdewasak",
    "komikindo",
    "komikmu",
    "leermanhwas",
    "mangasusu",
    "manhwaclub",
    "sasangeyou",
    "tmomanhwa",
}
EXPECTED_ANIME = ["hianime", "anikoto", "animesalt", "animegg", "aniwave"]


def test_manga_registry_only_healthy_sources():
    ids = {s["id"] for s in manga_service.list_manga_sources(include_adult=True)}
    assert ids == EXPECTED_MANGA


def test_adult_flag_and_filter():
    adult = {s["id"] for s in manga_service.list_manga_sources(include_adult=True) if s["adult"]}
    assert adult == {"imhentai", "asmhentai", "hentaifox", "allporncomic", "pornhwaz",
                     "hentaixdickgirl",
                     "komikdewasaart",
                     "komikdewasak",
                     "komikindo",
                     "komikmu",
                     "leermanhwas",
                     "mangasusu",
                     "manhwaclub",
                     "sasangeyou",
                     "tmomanhwa",
    }
    non_adult = {s["id"] for s in manga_service.list_manga_sources(include_adult=False)}
    assert "hentaifox" not in non_adult and "manhuaplus" in non_adult


def test_every_registered_scraper_instantiates():
    for entry in manga_service.list_manga_sources(include_adult=True):
        sc = manga_service.get_scraper(entry["id"])
        assert hasattr(sc, "search")
        assert callable(getattr(sc, "get_manga", None)) or callable(getattr(sc, "get_chapters", None))


def test_anime_providers_registered():
    from anime_sources.base import SOURCE_NAMES, get_provider, is_provider_url, provider_id_for_url
    from autoanime.services.anime_search import ANIME_SOURCES

    assert ANIME_SOURCES == EXPECTED_ANIME
    for pid in ANIME_SOURCES:
        assert pid in SOURCE_NAMES
        prov = get_provider(pid)
        assert prov.id == pid
        assert callable(prov.search) and callable(prov.episodes) and callable(prov.resolve)

    assert is_provider_url("anikoto://solo-leveling/1")
    assert is_provider_url("animesalt://solo-leveling/1")
    assert provider_id_for_url("anikoto://x/1") == "anikoto"
    assert provider_id_for_url("animesalt://x/1") == "animesalt"
    assert provider_id_for_url("https://hianime.at/watch/x?ep=1") == "hianime"


def test_healthcheck_script_helpers():
    import scripts.healthcheck as hc
    assert callable(hc.check_source)
    assert callable(hc.run_manga)
    assert callable(hc.run_anime)
