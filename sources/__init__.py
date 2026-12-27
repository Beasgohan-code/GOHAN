# ============================================================================
#  Manhua-Bot / Auto-Anime-Bot — live source registry (pass 2, health-checked)
# ============================================================================
#  Only sources that passed the live health check (search -> series ->
#  pages -> image download) are imported here. Dead / Cloudflare-blocked
#  scrapers stay on disk in sources/scrapers/ but are NOT registered.
#  Pass 3: manhwatop + pornhwaz re-enabled after the curl_cffi retest.
#  Pass 5: flamecomics + vortexscans revived and re-enabled after live checks.
#  Run `python scripts/healthcheck.py` to re-test the list below.
#
#  Original Manhua-Bot scrapers: GPL-3.0 (Beasgohan-code/Manhua-Bot).
# ============================================================================

# --- healthy: general manga / manhua / manhwa ---
# pass 5 revived:
from sources.scrapers.flamecomics import FlameComicsWebs
from sources.scrapers.vortexscans import VortexScansWebs
from sources.scrapers.demonicscans import DemonicScansWebs
from sources.scrapers.kingofshojo import KingofShojoWebs
from sources.scrapers.mangadass import MangaDassWebs
from sources.scrapers.mangadistrict import MangaDistrictWebs
from sources.scrapers.mangadna import ManhaDNAWebs
from sources.scrapers.mangakatana import MangaKatanaWebs
from sources.scrapers.mangaread import MangaReadWebs
from sources.scrapers.manhuaplus import ManhuaplusWebs
from sources.scrapers.mgeko import MgekoWebs
from sources.scrapers.manhwatop import ManhwaTopWebs
# --- healthy: adult ---
from sources.scrapers.imhentai import ImHentaiWebs
from sources.scrapers.asmhentai import AsmHentaiWebs
from sources.scrapers.hentaifox import HentaiFoxWebs
from sources.scrapers.allporncomic import AllPornComicWebs
from sources.scrapers.pornhwaz import PornhwazWebs

__all__ = [
    # general
    "FlameComicsWebs",
    "VortexScansWebs",
    "DemonicScansWebs",
    "KingofShojoWebs",
    "MangaDassWebs",
    "MangaDistrictWebs",
    "ManhaDNAWebs",
    "MangaKatanaWebs",
    "MangaReadWebs",
    "ManhuaplusWebs",
    "MgekoWebs",
    "ManhwaTopWebs",
    # adult
    "ImHentaiWebs",
    "AsmHentaiWebs",
    "HentaiFoxWebs",
    "AllPornComicWebs",
    "PornhwazWebs",
]
