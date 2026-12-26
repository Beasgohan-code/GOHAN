# ============================================================================
#  Manhua-Bot / Auto-Anime-Bot — live source registry (pass 2, health-checked)
# ============================================================================
#  Only sources that passed the live health check (search -> series ->
#  pages -> image download) are imported here. Dead / Cloudflare-blocked
#  scrapers stay on disk in sources/scrapers/ but are NOT registered.
#  Run `python scripts/healthcheck.py` to re-test the list below.
#
#  Original Manhua-Bot scrapers: GPL-3.0 (Beasgohan-code/Manhua-Bot).
# ============================================================================

# --- healthy: general manga / manhua / manhwa ---
from sources.scrapers.demonicscans import DemonicScansWebs
from sources.scrapers.kingofshojo import KingofShojoWebs
from sources.scrapers.mangadass import MangaDassWebs
from sources.scrapers.mangadistrict import MangaDistrictWebs
from sources.scrapers.mangadna import ManhaDNAWebs
from sources.scrapers.mangakatana import MangaKatanaWebs
from sources.scrapers.mangaread import MangaReadWebs
from sources.scrapers.manhuaplus import ManhuaplusWebs
from sources.scrapers.mgeko import MgekoWebs
# --- healthy: adult ---
from sources.scrapers.imhentai import ImHentaiWebs
from sources.scrapers.asmhentai import AsmHentaiWebs
from sources.scrapers.hentaifox import HentaiFoxWebs
from sources.scrapers.allporncomic import AllPornComicWebs

__all__ = [
    # general
    "DemonicScansWebs",
    "KingofShojoWebs",
    "MangaDassWebs",
    "MangaDistrictWebs",
    "ManhaDNAWebs",
    "MangaKatanaWebs",
    "MangaReadWebs",
    "ManhuaplusWebs",
    "MgekoWebs",
    # adult
    "ImHentaiWebs",
    "AsmHentaiWebs",
    "HentaiFoxWebs",
    "AllPornComicWebs",
]
