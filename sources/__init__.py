# ============================================================================
#  Manhua-Bot / Auto-Anime-Bot — live source registry (pass 2, health-checked)
# ============================================================================
#  Only sources that passed the live health check (search -> series ->
#  pages -> image download) are imported here. Dead / Cloudflare-blocked
#  scrapers stay on disk in sources/scrapers/ but are NOT registered.
#  Pass 3: manhwatop + pornhwaz re-enabled after the curl_cffi retest.
#  Pass 5: flamecomics + vortexscans revived and re-enabled after live checks.
#  Pass 5: 28 sites from the Manhua-Bot arena catalog (Madara / MangaThemesia / Yiimanga ...).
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
# --- healthy (pass 5): Manhua-Bot arena catalog sites (live healthcheck passed) ---
from sources.scrapers._catalog import ZazamangaWebs
from sources.scrapers._catalog import AthreascansWebs
from sources.scrapers._catalog import RichtoscanWebs
from sources.scrapers._catalog import ManhwabuddyWebs
from sources.scrapers._catalog import TmomanhwaWebs
from sources.scrapers._catalog import LeermanhwasWebs
from sources.scrapers._catalog import ArenascanWebs
from sources.scrapers._catalog import LagoonscansWebs
from sources.scrapers._catalog import LectovelaWebs
from sources.scrapers._catalog import GenztoonsWebs
from sources.scrapers._catalog import MangataroWebs
from sources.scrapers._catalog import RoliascanWebs
from sources.scrapers._catalog import ToongodWebs
from sources.scrapers._catalog import ManhwaclubWebs
from sources.scrapers._catalog import HentaixdickgirlWebs
from sources.scrapers._catalog import HotcabaretscanWebs
from sources.scrapers._catalog import MangalivretoWebs
from sources.scrapers._catalog import YurionairWebs
from sources.scrapers._catalog import NgomikWebs
from sources.scrapers._catalog import KomikdewasaartWebs
from sources.scrapers._catalog import KomikdewasakWebs
from sources.scrapers._catalog import KomikindoWebs
from sources.scrapers._catalog import KomikmuWebs
from sources.scrapers._catalog import KomikstationWebs
from sources.scrapers._catalog import MangasusuWebs
from sources.scrapers._catalog import NoromaxWebs
from sources.scrapers._catalog import RosyscansWebs
from sources.scrapers._catalog import SasangeyouWebs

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
    # pass 5 catalog
    "ZazamangaWebs",
    "AthreascansWebs",
    "RichtoscanWebs",
    "ManhwabuddyWebs",
    "TmomanhwaWebs",
    "LeermanhwasWebs",
    "ArenascanWebs",
    "LagoonscansWebs",
    "LectovelaWebs",
    "GenztoonsWebs",
    "MangataroWebs",
    "RoliascanWebs",
    "ToongodWebs",
    "ManhwaclubWebs",
    "HentaixdickgirlWebs",
    "HotcabaretscanWebs",
    "MangalivretoWebs",
    "YurionairWebs",
    "NgomikWebs",
    "KomikdewasaartWebs",
    "KomikdewasakWebs",
    "KomikindoWebs",
    "KomikmuWebs",
    "KomikstationWebs",
    "MangasusuWebs",
    "NoromaxWebs",
    "RosyscansWebs",
    "SasangeyouWebs",
    # adult
    "ImHentaiWebs",
    "AsmHentaiWebs",
    "HentaiFoxWebs",
    "AllPornComicWebs",
    "PornhwazWebs",
]
