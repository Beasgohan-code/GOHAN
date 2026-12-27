"""Pass 5: manga site catalog from Beasgohan-code/Manhua-Bot (arena branch).

Each class binds one real site to its theme scraper family (Madara,
MangaThemesia, Keyoapp, HeanCms, ZeistManga ...).  Only the classes
listed in sources/__init__.py (live healthcheck passed) are registered.
"""

from sources.scrapers.madara import MadaraWebs
from sources.scrapers.mangathemesia import MangaThemesiaWebs
from sources.scrapers.keyoapp import KeyoappWebs
from sources.scrapers.heancms import HeanCmsWebs
from sources.scrapers.zeistmanga import ZeistMangaWebs
from sources.scrapers.wpcomics import WpcomicsWebs
from sources.scrapers.mangareader import MangaReaderWebs
from sources.scrapers.mmrcms import MMRcmsWebs
from sources.scrapers.foolslide import FoolSlideWebs
from sources.scrapers.goda import GoDaWebs
from sources.scrapers.goku import GokuWebs
from sources.scrapers.iken import IkenWebs
from sources.scrapers.initmanga import InitMangaWebs
from sources.scrapers.mangabox import MangaBoxWebs
from sources.scrapers.mangataro import MangaTaroWebs
from sources.scrapers.yiimanga import YiimangaWebs

CATALOG = {}

class MangagokuWebs(GokuWebs):
    """MangaKakalot (S:goku/mangagoku)"""
    def __init__(self):
        super().__init__(base_url='https://www.mangagoku.com', sf='goku')

CATALOG["MangagokuWebs"] = {"key": 'mangakakalot', "name": 'MangaKakalot', "family": 'goku', "base_url": 'https://www.mangagoku.com'}

class SaiyanmangaWebs(GokuWebs):
    """Manganato (S:goku/saiyanmanga)"""
    def __init__(self):
        super().__init__(base_url='https://www.saiyanmanga.com', sf='saiyan')

CATALOG["SaiyanmangaWebs"] = {"key": 'manganato', "name": 'Manganato', "family": 'goku', "base_url": 'https://www.saiyanmanga.com'}

class ManhwafanWebs(GokuWebs):
    """ManhwaClan (S:goku/manhwafan)"""
    def __init__(self):
        super().__init__(base_url='https://www.manhwafan.com', sf='clan')

CATALOG["ManhwafanWebs"] = {"key": 'manhwaclan', "name": 'ManhwaClan', "family": 'goku', "base_url": 'https://www.manhwafan.com'}

class MadaradexWebs(MadaraWebs):
    """MadaraDex (S:madara/madaradex)"""
    def __init__(self):
        super().__init__(base_url='https://madaradex.org', sf='madaradex')

CATALOG["MadaradexWebs"] = {"key": 'madaradex', "name": 'MadaraDex', "family": 'madara', "base_url": 'https://madaradex.org'}

class KensscanWebs(MadaraWebs):
    """Kensscan (S:madara/kensscan)"""
    def __init__(self):
        super().__init__(base_url='https://kensscan.com', sf='kensscan')

CATALOG["KensscanWebs"] = {"key": 'kensscan', "name": 'Kensscan', "family": 'madara', "base_url": 'https://kensscan.com'}

class ZazamangaWebs(MadaraWebs):
    """Zazamanga (S:madara/zazamanga)"""
    def __init__(self):
        super().__init__(base_url='https://www.zazamanga.com', sf='zazamanga')

CATALOG["ZazamangaWebs"] = {"key": 'zazamanga', "name": 'Zazamanga', "family": 'madara', "base_url": 'https://www.zazamanga.com'}

class AquamangaWebs(MadaraWebs):
    """Aqua Manga (S:madara/aquamanga)"""
    def __init__(self):
        super().__init__(base_url='https://aquamanga.io', sf='aquamanga')

CATALOG["AquamangaWebs"] = {"key": 'aquamanga', "name": 'Aqua Manga', "family": 'madara', "base_url": 'https://aquamanga.io'}

class TopmanhuaWebs(MadaraWebs):
    """TopManhua (S:madara/topmanhua)"""
    def __init__(self):
        super().__init__(base_url='https://mangatop.org', sf='topmanhua')

CATALOG["TopmanhuaWebs"] = {"key": 'topmanhua', "name": 'TopManhua', "family": 'madara', "base_url": 'https://mangatop.org'}

class CocomicWebs(MadaraWebs):
    """Cocomic (S:madara/cocomic)"""
    def __init__(self):
        super().__init__(base_url='https://cocomic.co', sf='cocomic')

CATALOG["CocomicWebs"] = {"key": 'cocomic', "name": 'Cocomic', "family": 'madara', "base_url": 'https://cocomic.co'}

class BunmangaWebs(MadaraWebs):
    """Bun Manga (S:madara/bunmanga)"""
    def __init__(self):
        super().__init__(base_url='https://bunmanga.com', sf='bunmanga')

CATALOG["BunmangaWebs"] = {"key": 'bunmanga', "name": 'Bun Manga', "family": 'madara', "base_url": 'https://bunmanga.com'}

class RubycomicsWebs(MadaraWebs):
    """Ruby Comics (S:madara/rubycomics)"""
    def __init__(self):
        super().__init__(base_url='https://rubycomics.net', sf='rubycomics')

CATALOG["RubycomicsWebs"] = {"key": 'rubycomics', "name": 'Ruby Comics', "family": 'madara', "base_url": 'https://rubycomics.net'}

class YakshacomicsWebs(MadaraWebs):
    """Yaksha Comics (S:madara/yakshacomics)"""
    def __init__(self):
        super().__init__(base_url='https://yakshacomics.com', sf='yakshacomics')

CATALOG["YakshacomicsWebs"] = {"key": 'yakshacomics', "name": 'Yaksha Comics', "family": 'madara', "base_url": 'https://yakshacomics.com'}

class SetsuscansWebs(MadaraWebs):
    """Setsu Scans (S:madara/setsuscans)"""
    def __init__(self):
        super().__init__(base_url='https://setsuscans.com', sf='setsuscans')

CATALOG["SetsuscansWebs"] = {"key": 'setsuscans', "name": 'Setsu Scans', "family": 'madara', "base_url": 'https://setsuscans.com'}

class ManhwatoonWebs(MadaraWebs):
    """Manhwa Toon (S:madara/manhwatoon)"""
    def __init__(self):
        super().__init__(base_url='https://www.manhwatoon.com', sf='manhwatoon')

CATALOG["ManhwatoonWebs"] = {"key": 'manhwatoon', "name": 'Manhwa Toon', "family": 'madara', "base_url": 'https://www.manhwatoon.com'}

class ApollcomicsWebs(MadaraWebs):
    """Apoll Comics (S:madara/apollcomics)"""
    def __init__(self):
        super().__init__(base_url='https://apollcomics.es', sf='apollcomics')

CATALOG["ApollcomicsWebs"] = {"key": 'apollcomics', "name": 'Apoll Comics', "family": 'madara', "base_url": 'https://apollcomics.es'}

class BarmangaWebs(MadaraWebs):
    """BarManga (S:madara/barmanga)"""
    def __init__(self):
        super().__init__(base_url='https://archiviumbar.com', sf='barmanga')

CATALOG["BarmangaWebs"] = {"key": 'barmanga', "name": 'BarManga', "family": 'madara', "base_url": 'https://archiviumbar.com'}

class DragontranslationWebs(MadaraWebs):
    """Dragon Translation (S:madara/dragontranslation)"""
    def __init__(self):
        super().__init__(base_url='https://dragontranslation.org', sf='dragontranslation')

CATALOG["DragontranslationWebs"] = {"key": 'dragontranslation', "name": 'Dragon Translation', "family": 'madara', "base_url": 'https://dragontranslation.org'}

class MangasnosekaiWebs(MadaraWebs):
    """Mangas No Sekai (S:madara/mangasnosekai)"""
    def __init__(self):
        super().__init__(base_url='https://mangasnosekai.com', sf='mangasnosekai')

CATALOG["MangasnosekaiWebs"] = {"key": 'mangasnosekai', "name": 'Mangas No Sekai', "family": 'madara', "base_url": 'https://mangasnosekai.com'}

class TaurusfansubWebs(MadaraWebs):
    """Taurus Fansub (S:madara/taurusfansub)"""
    def __init__(self):
        super().__init__(base_url='https://lectortaurus.com', sf='taurusfansub')

CATALOG["TaurusfansubWebs"] = {"key": 'taurusfansub', "name": 'Taurus Fansub', "family": 'madara', "base_url": 'https://lectortaurus.com'}

class FrierenonlineWebs(MadaraWebs):
    """Frieren Online (S:madara/frierenonline)"""
    def __init__(self):
        super().__init__(base_url='https://www.frieren.online', sf='frierenonline')

CATALOG["FrierenonlineWebs"] = {"key": 'frierenonline', "name": 'Frieren Online', "family": 'madara', "base_url": 'https://www.frieren.online'}

class ManhuanextWebs(MadaraWebs):
    """ManhuaNext (S:madara/manhuanext)"""
    def __init__(self):
        super().__init__(base_url='https://manhuanext.com', sf='manhuanext')

CATALOG["ManhuanextWebs"] = {"key": 'manhuanext', "name": 'ManhuaNext', "family": 'madara', "base_url": 'https://manhuanext.com'}

class MangaggWebs(MadaraWebs):
    """MangaGG (S:madara/mangagg)"""
    def __init__(self):
        super().__init__(base_url='https://mangagg.com', sf='mangagg')

CATALOG["MangaggWebs"] = {"key": 'mangagg', "name": 'MangaGG', "family": 'madara', "base_url": 'https://mangagg.com'}

class InmortalscanWebs(MadaraWebs):
    """Inmortal Scan (S:madara/inmortalscan)"""
    def __init__(self):
        super().__init__(base_url='https://scan-inmortal.com', sf='inmortalscan')

CATALOG["InmortalscanWebs"] = {"key": 'inmortalscan', "name": 'Inmortal Scan', "family": 'madara', "base_url": 'https://scan-inmortal.com'}

class HadesnofansubWebs(MadaraWebs):
    """Hades no Fansub (S:madara/hadesnofansub)"""
    def __init__(self):
        super().__init__(base_url='https://lectorhades.latamtoon.com', sf='hadesnofansub')

CATALOG["HadesnofansubWebs"] = {"key": 'hadesnofansub', "name": 'Hades no Fansub', "family": 'madara', "base_url": 'https://lectorhades.latamtoon.com'}

class WebtoonxyzWebs(MadaraWebs):
    """WebtoonXYZ (S:madara/webtoonxyz)"""
    def __init__(self):
        super().__init__(base_url='https://www.webtoon.xyz', sf='webtoonxyz')

CATALOG["WebtoonxyzWebs"] = {"key": 'webtoonxyz', "name": 'WebtoonXYZ', "family": 'madara', "base_url": 'https://www.webtoon.xyz'}

class MangadassWebs(MadaraWebs):
    """Manga Dass (S:madara/mangadass)"""
    def __init__(self):
        super().__init__(base_url='https://mangadass.com', sf='mangadass')

CATALOG["MangadassWebs"] = {"key": 'mangadass', "name": 'Manga Dass', "family": 'madara', "base_url": 'https://mangadass.com'}

class RizzcomicWebs(MangaThemesiaWebs):
    """Rizz Comic (S:mangathemesia/rizzcomic)"""
    def __init__(self):
        super().__init__(base_url='https://rizzfables.com', sf='rizzcomic')

CATALOG["RizzcomicWebs"] = {"key": 'rizzcomic', "name": 'Rizz Comic', "family": 'mangathemesia', "base_url": 'https://rizzfables.com'}

class BloomscansWebs(MangaThemesiaWebs):
    """Bloom Scans (S:mangathemesia/bloomscans)"""
    def __init__(self):
        super().__init__(base_url='https://bloomscans.com', sf='bloomscans')

CATALOG["BloomscansWebs"] = {"key": 'bloomscans', "name": 'Bloom Scans', "family": 'mangathemesia', "base_url": 'https://bloomscans.com'}

class ComicasuraWebs(MangaThemesiaWebs):
    """Comic Asura (S:mangathemesia/comicasura)"""
    def __init__(self):
        super().__init__(base_url='https://comicasura.net', sf='comicasura')

CATALOG["ComicasuraWebs"] = {"key": 'comicasura', "name": 'Comic Asura', "family": 'mangathemesia', "base_url": 'https://comicasura.net'}

class RokaricomicsWebs(MangaThemesiaWebs):
    """Rokari Comics (S:mangathemesia/rokaricomics)"""
    def __init__(self):
        super().__init__(base_url='https://rokaricomics.com', sf='rokaricomics')

CATALOG["RokaricomicsWebs"] = {"key": 'rokaricomics', "name": 'Rokari Comics', "family": 'mangathemesia', "base_url": 'https://rokaricomics.com'}

class MangatvWebs(MangaThemesiaWebs):
    """Manga TV (S:mangathemesia/mangatv)"""
    def __init__(self):
        super().__init__(base_url='https://mangatv.net', sf='mangatv')

CATALOG["MangatvWebs"] = {"key": 'mangatv', "name": 'Manga TV', "family": 'mangathemesia', "base_url": 'https://mangatv.net'}

class EvascansWebs(MangaThemesiaWebs):
    """Eva Scans (S:mangathemesia/evascans)"""
    def __init__(self):
        super().__init__(base_url='https://evascans.net', sf='evascans')

CATALOG["EvascansWebs"] = {"key": 'evascans', "name": 'Eva Scans', "family": 'mangathemesia', "base_url": 'https://evascans.net'}

class MadarascansWebs(MangaThemesiaWebs):
    """Madara Scans (S:mangathemesia/madarascans)"""
    def __init__(self):
        super().__init__(base_url='https://madarascans.net', sf='madarascans')

CATALOG["MadarascansWebs"] = {"key": 'madarascans', "name": 'Madara Scans', "family": 'mangathemesia', "base_url": 'https://madarascans.net'}

class AthreascansWebs(MangaThemesiaWebs):
    """Athrea Scans (S:mangathemesia/athreascans)"""
    def __init__(self):
        super().__init__(base_url='https://athreascans.com', sf='athreascans')

CATALOG["AthreascansWebs"] = {"key": 'athreascans', "name": 'Athrea Scans', "family": 'mangathemesia', "base_url": 'https://athreascans.com'}

class RichtoscanWebs(MadaraWebs):
    """RictoScan (S:madara/richtoscan)"""
    def __init__(self):
        super().__init__(base_url='https://r1.richtoon.top', sf='richtoscan')

CATALOG["RichtoscanWebs"] = {"key": 'richtoscan', "name": 'RictoScan', "family": 'madara', "base_url": 'https://r1.richtoon.top'}

class BegatranslationWebs(MadaraWebs):
    """Bega Translation (S:madara/begatranslation)"""
    def __init__(self):
        super().__init__(base_url='https://begatranslation.com', sf='begatranslation')

CATALOG["BegatranslationWebs"] = {"key": 'begatranslation', "name": 'Bega Translation', "family": 'madara', "base_url": 'https://begatranslation.com'}

class DragonteaWebs(MadaraWebs):
    """DragonTea (S:madara/dragontea)"""
    def __init__(self):
        super().__init__(base_url='https://dragontea.ink', sf='dragontea')

CATALOG["DragonteaWebs"] = {"key": 'dragontea', "name": 'DragonTea', "family": 'madara', "base_url": 'https://dragontea.ink'}

class BrainrotcomicsWebs(MadaraWebs):
    """BrainRot Comics (S:madara/brainrotcomics)"""
    def __init__(self):
        super().__init__(base_url='https://brainrotcomics.com', sf='brainrotcomics')

CATALOG["BrainrotcomicsWebs"] = {"key": 'brainrotcomics', "name": 'BrainRot Comics', "family": 'madara', "base_url": 'https://brainrotcomics.com'}

class ToonizyWebs(MadaraWebs):
    """Toonizy (S:madara/toonizy)"""
    def __init__(self):
        super().__init__(base_url='https://toonizy.com', sf='toonizy')

CATALOG["ToonizyWebs"] = {"key": 'toonizy', "name": 'Toonizy', "family": 'madara', "base_url": 'https://toonizy.com'}

class InventarioocultoWebs(MadaraWebs):
    """Inventario Oculto (S:madara/inventariooculto)"""
    def __init__(self):
        super().__init__(base_url='https://inventariooculto.com', sf='inventariooculto')

CATALOG["InventarioocultoWebs"] = {"key": 'inventariooculto', "name": 'Inventario Oculto', "family": 'madara', "base_url": 'https://inventariooculto.com'}

class KissmangainWebs(MadaraWebs):
    """Kissmanga.in (S:madara/kissmangain)"""
    def __init__(self):
        super().__init__(base_url='https://kissmanga.in', sf='kissmangain')

CATALOG["KissmangainWebs"] = {"key": 'kissmangain', "name": 'Kissmanga.in', "family": 'madara', "base_url": 'https://kissmanga.in'}

class ManhwabuddyWebs(YiimangaWebs):
    """ManhwaBuddy (S:yiimanga/manhwabuddy)"""
    def __init__(self):
        super().__init__(base_url='https://manhwabuddy.com', sf='manhwabuddy')

CATALOG["ManhwabuddyWebs"] = {"key": 'manhwabuddy', "name": 'ManhwaBuddy', "family": 'yiimanga', "base_url": 'https://manhwabuddy.com'}

class ToongodccWebs(YiimangaWebs):
    """ToonGod (S:yiimanga/toongodcc)"""
    def __init__(self):
        super().__init__(base_url='https://www.toongod.org', sf='toongodcc')

CATALOG["ToongodccWebs"] = {"key": 'toongodcc', "name": 'ToonGod', "family": 'yiimanga', "base_url": 'https://www.toongod.org'}

class ManhwaonlineWebs(YiimangaWebs):
    """ManhwaOnline (S:yiimanga/manhwaonline)"""
    def __init__(self):
        super().__init__(base_url='https://manhwa-online.com', sf='manhwaonline')

CATALOG["ManhwaonlineWebs"] = {"key": 'manhwaonline', "name": 'ManhwaOnline', "family": 'yiimanga', "base_url": 'https://manhwa-online.com'}

class ManhwagalaxyWebs(YiimangaWebs):
    """ManhwaGalaxy (S:yiimanga/manhwagalaxy)"""
    def __init__(self):
        super().__init__(base_url='https://manhwagalaxy.com', sf='manhwagalaxy')

CATALOG["ManhwagalaxyWebs"] = {"key": 'manhwagalaxy', "name": 'ManhwaGalaxy', "family": 'yiimanga', "base_url": 'https://manhwagalaxy.com'}

class ManhwaddictWebs(YiimangaWebs):
    """Manhwaddict (S:yiimanga/manhwaddict)"""
    def __init__(self):
        super().__init__(base_url='https://manhwaddict.com', sf='manhwaddict')

CATALOG["ManhwaddictWebs"] = {"key": 'manhwaddict', "name": 'Manhwaddict', "family": 'yiimanga', "base_url": 'https://manhwaddict.com'}

class Manhwa68Webs(MadaraWebs):
    """Manhwa68 (S:madara/manhwa68)"""
    def __init__(self):
        super().__init__(base_url='https://manhwa68.com', sf='manhwa68')

CATALOG["Manhwa68Webs"] = {"key": 'manhwa68', "name": 'Manhwa68', "family": 'madara', "base_url": 'https://manhwa68.com'}

class ManhwacomicsWebs(MadaraWebs):
    """Manhwa Comics (S:madara/manhwacomics)"""
    def __init__(self):
        super().__init__(base_url='https://manhwacomics.com', sf='manhwacomics')

CATALOG["ManhwacomicsWebs"] = {"key": 'manhwacomics', "name": 'Manhwa Comics', "family": 'madara', "base_url": 'https://manhwacomics.com'}

class ManhwahubtoWebs(MadaraWebs):
    """ManhwaHub.to (S:madara/manhwahubto)"""
    def __init__(self):
        super().__init__(base_url='https://manhwahub.to', sf='manhwahubto')

CATALOG["ManhwahubtoWebs"] = {"key": 'manhwahubto', "name": 'ManhwaHub.to', "family": 'madara', "base_url": 'https://manhwahub.to'}

class Manhwa18todayWebs(MadaraWebs):
    """Manhwa18.today (S:madara/manhwa18today)"""
    def __init__(self):
        super().__init__(base_url='https://www.manhwa18.today', sf='manhwa18today')

CATALOG["Manhwa18todayWebs"] = {"key": 'manhwa18today', "name": 'Manhwa18.today', "family": 'madara', "base_url": 'https://www.manhwa18.today'}

class Manga18xWebs(MadaraWebs):
    """Manga 18x (S:madara/manga18x)"""
    def __init__(self):
        super().__init__(base_url='https://manga18x.net', sf='manga18x')

CATALOG["Manga18xWebs"] = {"key": 'manga18x', "name": 'Manga 18x', "family": 'madara', "base_url": 'https://manga18x.net'}

class MangahotWebs(MadaraWebs):
    """MangaHot (S:madara/mangahot)"""
    def __init__(self):
        super().__init__(base_url='https://mangafast.to', sf='mangahot')

CATALOG["MangahotWebs"] = {"key": 'mangahot', "name": 'MangaHot', "family": 'madara', "base_url": 'https://mangafast.to'}

class MangamaniacsWebs(MadaraWebs):
    """MangaManiacs (S:madara/mangamaniacs)"""
    def __init__(self):
        super().__init__(base_url='https://mangamaniacs.org', sf='mangamaniacs')

CATALOG["MangamaniacsWebs"] = {"key": 'mangamaniacs', "name": 'MangaManiacs', "family": 'madara', "base_url": 'https://mangamaniacs.org'}

class OctopusmangaWebs(MadaraWebs):
    """OctopusManga (S:madara/octopusmanga)"""
    def __init__(self):
        super().__init__(base_url='https://octopusmanga.com', sf='octopusmanga')

CATALOG["OctopusmangaWebs"] = {"key": 'octopusmanga', "name": 'OctopusManga', "family": 'madara', "base_url": 'https://octopusmanga.com'}

class CucumbermangaWebs(MadaraWebs):
    """Cucumber Manga (S:madara/cucumbermanga)"""
    def __init__(self):
        super().__init__(base_url='https://cucumbermanga.com', sf='cucumbermanga')

CATALOG["CucumbermangaWebs"] = {"key": 'cucumbermanga', "name": 'Cucumber Manga', "family": 'madara', "base_url": 'https://cucumbermanga.com'}

class RosesquadscansWebs(MadaraWebs):
    """Rose Squad Scans (S:madara/rosesquadscans)"""
    def __init__(self):
        super().__init__(base_url='https://rosesquadscans.aishiteru.org', sf='rosesquadscans')

CATALOG["RosesquadscansWebs"] = {"key": 'rosesquadscans', "name": 'Rose Squad Scans', "family": 'madara', "base_url": 'https://rosesquadscans.aishiteru.org'}

class SeraphicdeviltryWebs(MadaraWebs):
    """SeraphicDeviltry (S:madara/seraphicdeviltry)"""
    def __init__(self):
        super().__init__(base_url='https://seraphic-deviltry.com', sf='seraphicdeviltry')

CATALOG["SeraphicdeviltryWebs"] = {"key": 'seraphicdeviltry', "name": 'SeraphicDeviltry', "family": 'madara', "base_url": 'https://seraphic-deviltry.com'}

class WildtoonWebs(MangaThemesiaWebs):
    """Wildtoon (S:mangathemesia/wildtoon)"""
    def __init__(self):
        super().__init__(base_url='https://wildtoon.com', sf='wildtoon', directory='webtoon')

CATALOG["WildtoonWebs"] = {"key": 'wildtoon', "name": 'Wildtoon', "family": 'mangathemesia', "base_url": 'https://wildtoon.com'}

class HentaideckWebs(MangaThemesiaWebs):
    """HentaiDeck (S:mangathemesia/hentaideck)"""
    def __init__(self):
        super().__init__(base_url='https://hentaideck.com', sf='hentaideck')

CATALOG["HentaideckWebs"] = {"key": 'hentaideck', "name": 'HentaiDeck', "family": 'mangathemesia', "base_url": 'https://hentaideck.com'}

class FourporncomicWebs(YiimangaWebs):
    """4PornComic (S:yiimanga/fourporncomic)"""
    def __init__(self):
        super().__init__(base_url='https://4porncomic.com', sf='fourporncomic')

CATALOG["FourporncomicWebs"] = {"key": 'fourporncomic', "name": '4PornComic', "family": 'yiimanga', "base_url": 'https://4porncomic.com'}

class MyreadingcomicWebs(YiimangaWebs):
    """MyReadingComic (S:yiimanga/myreadingcomic)"""
    def __init__(self):
        super().__init__(base_url='https://myreadingcomic.com', sf='myreadingcomic', search_param='q')

CATALOG["MyreadingcomicWebs"] = {"key": 'myreadingcomic', "name": 'MyReadingComic', "family": 'yiimanga', "base_url": 'https://myreadingcomic.com'}

class MundomanhwaWebs(MadaraWebs):
    """Mundo Manhwa (S:madara/mundomanhwa)"""
    def __init__(self):
        super().__init__(base_url='https://mundomanhwa.com', sf='mundomanhwa')

CATALOG["MundomanhwaWebs"] = {"key": 'mundomanhwa', "name": 'Mundo Manhwa', "family": 'madara', "base_url": 'https://mundomanhwa.com'}

class VermanhwasWebs(MadaraWebs):
    """Ver Manhwas (S:madara/vermanhwas)"""
    def __init__(self):
        super().__init__(base_url='https://vermanhwa.com', sf='vermanhwas')

CATALOG["VermanhwasWebs"] = {"key": 'vermanhwas', "name": 'Ver Manhwas', "family": 'madara', "base_url": 'https://vermanhwa.com'}

class ToonesWebs(MadaraWebs):
    """Toon-es (S:madara/toones)"""
    def __init__(self):
        super().__init__(base_url='https://toon-es.com', sf='toones')

CATALOG["ToonesWebs"] = {"key": 'toones', "name": 'Toon-es', "family": 'madara', "base_url": 'https://toon-es.com'}

class TmomanhwaWebs(YiimangaWebs):
    """TmoManhwa (S:yiimanga/tmomanhwa)"""
    def __init__(self):
        super().__init__(base_url='https://tmomanhwa.com', sf='tmomanhwa')

CATALOG["TmomanhwaWebs"] = {"key": 'tmomanhwa', "name": 'TmoManhwa', "family": 'yiimanga', "base_url": 'https://tmomanhwa.com'}

class LeermanhwasWebs(YiimangaWebs):
    """LeerManhwas (S:yiimanga/leermanhwas)"""
    def __init__(self):
        super().__init__(base_url='https://leermanhwas.com', sf='leermanhwas')

CATALOG["LeermanhwasWebs"] = {"key": 'leermanhwas', "name": 'LeerManhwas', "family": 'yiimanga', "base_url": 'https://leermanhwas.com'}

class LectorhentaiWebs(MangaThemesiaWebs):
    """Lector Hentai (S:mangathemesia/lectorhentai)"""
    def __init__(self):
        super().__init__(base_url='https://lectorhentai.com', sf='lectorhentai')

CATALOG["LectorhentaiWebs"] = {"key": 'lectorhentai', "name": 'Lector Hentai', "family": 'mangathemesia', "base_url": 'https://lectorhentai.com'}

class FastestmangaWebs(MadaraWebs):
    """Fastest Manga (S:madara/fastestmanga)"""
    def __init__(self):
        super().__init__(base_url='https://fastestmanga.com', sf='fastestmanga')

CATALOG["FastestmangaWebs"] = {"key": 'fastestmanga', "name": 'Fastest Manga', "family": 'madara', "base_url": 'https://fastestmanga.com'}

class BoratscansWebs(MadaraWebs):
    """Borat Scans (S:madara/boratscans)"""
    def __init__(self):
        super().__init__(base_url='https://boratscans.com', sf='boratscans')

CATALOG["BoratscansWebs"] = {"key": 'boratscans', "name": 'Borat Scans', "family": 'madara', "base_url": 'https://boratscans.com'}

class DecadencescansWebs(MadaraWebs):
    """Decadence Scans (S:madara/decadencescans)"""
    def __init__(self):
        super().__init__(base_url='https://reader.decadencescans.com', sf='decadencescans')

CATALOG["DecadencescansWebs"] = {"key": 'decadencescans', "name": 'Decadence Scans', "family": 'madara', "base_url": 'https://reader.decadencescans.com'}

class GakamangasWebs(MadaraWebs):
    """GakaMangas (S:madara/gakamangas)"""
    def __init__(self):
        super().__init__(base_url='https://gakamangas.com', sf='gakamangas')

CATALOG["GakamangasWebs"] = {"key": 'gakamangas', "name": 'GakaMangas', "family": 'madara', "base_url": 'https://gakamangas.com'}

class GdscansWebs(MadaraWebs):
    """GalaxyDegen Scans (S:madara/gdscans)"""
    def __init__(self):
        super().__init__(base_url='https://gdscans.com', sf='gdscans')

CATALOG["GdscansWebs"] = {"key": 'gdscans', "name": 'GalaxyDegen Scans', "family": 'madara', "base_url": 'https://gdscans.com'}

class GourmetsupremacyWebs(MadaraWebs):
    """Gourmet Scans (S:madara/gourmetsupremacy)"""
    def __init__(self):
        super().__init__(base_url='https://gourmetsupremacy.com', sf='gourmetsupremacy')

CATALOG["GourmetsupremacyWebs"] = {"key": 'gourmetsupremacy', "name": 'Gourmet Scans', "family": 'madara', "base_url": 'https://gourmetsupremacy.com'}

class HunlightcomicsWebs(MadaraWebs):
    """Hunlight Comics (S:madara/hunlightcomics)"""
    def __init__(self):
        super().__init__(base_url='https://hunlightcomics.com', sf='hunlightcomics')

CATALOG["HunlightcomicsWebs"] = {"key": 'hunlightcomics', "name": 'Hunlight Comics', "family": 'madara', "base_url": 'https://hunlightcomics.com'}

class KsgroupscansWebs(MadaraWebs):
    """KSGroup Scans (S:madara/ksgroupscans)"""
    def __init__(self):
        super().__init__(base_url='https://ksgroupscans.com', sf='ksgroupscans')

CATALOG["KsgroupscansWebs"] = {"key": 'ksgroupscans', "name": 'KSGroup Scans', "family": 'madara', "base_url": 'https://ksgroupscans.com'}

class LhtranslationWebs(MadaraWebs):
    """LH Translation (S:madara/lhtranslation)"""
    def __init__(self):
        super().__init__(base_url='https://lhtranslation.net', sf='lhtranslation')

CATALOG["LhtranslationWebs"] = {"key": 'lhtranslation', "name": 'LH Translation', "family": 'madara', "base_url": 'https://lhtranslation.net'}

class LinkmangaWebs(MadaraWebs):
    """LinkManga (S:madara/linkmanga)"""
    def __init__(self):
        super().__init__(base_url='https://linkmanga.com', sf='linkmanga')

CATALOG["LinkmangaWebs"] = {"key": 'linkmanga', "name": 'LinkManga', "family": 'madara', "base_url": 'https://linkmanga.com'}

class LovesjaneWebs(MadaraWebs):
    """Lovesjane Scans (S:madara/lovesjane)"""
    def __init__(self):
        super().__init__(base_url='https://lovesjane.site', sf='lovesjane')

CATALOG["LovesjaneWebs"] = {"key": 'lovesjane', "name": 'Lovesjane Scans', "family": 'madara', "base_url": 'https://lovesjane.site'}

class MangaeclipseWebs(MadaraWebs):
    """Manga Eclipse (S:madara/mangaeclipse)"""
    def __init__(self):
        super().__init__(base_url='https://mangaeclipse.com', sf='mangaeclipse')

CATALOG["MangaeclipseWebs"] = {"key": 'mangaeclipse', "name": 'Manga Eclipse', "family": 'madara', "base_url": 'https://mangaeclipse.com'}

class MangaowlWebs(MadaraWebs):
    """MangaOwl (S:madara/mangaowl)"""
    def __init__(self):
        super().__init__(base_url='https://mangaowl.io', sf='mangaowl')

CATALOG["MangaowlWebs"] = {"key": 'mangaowl', "name": 'MangaOwl', "family": 'madara', "base_url": 'https://mangaowl.io'}

class MangareadorgWebs(MadaraWebs):
    """MangaRead.org (S:madara/mangareadorg)"""
    def __init__(self):
        super().__init__(base_url='https://mangaread.org', sf='mangareadorg')

CATALOG["MangareadorgWebs"] = {"key": 'mangareadorg', "name": 'MangaRead.org', "family": 'madara', "base_url": 'https://mangaread.org'}

class MangasushiWebs(MadaraWebs):
    """Mangasushi (S:madara/mangasushi)"""
    def __init__(self):
        super().__init__(base_url='https://mangasushi.org', sf='mangasushi')

CATALOG["MangasushiWebs"] = {"key": 'mangasushi', "name": 'Mangasushi', "family": 'madara', "base_url": 'https://mangasushi.org'}

class ManhuahotWebs(MadaraWebs):
    """ManhuaHot (S:madara/manhuahot)"""
    def __init__(self):
        super().__init__(base_url='https://manhuahot.com', sf='manhuahot')

CATALOG["ManhuahotWebs"] = {"key": 'manhuahot', "name": 'ManhuaHot', "family": 'madara', "base_url": 'https://manhuahot.com'}

class ManhwareadsWebs(MadaraWebs):
    """Manhwa Reads (S:madara/manhwareads)"""
    def __init__(self):
        super().__init__(base_url='https://manhwareads.com', sf='manhwareads')

CATALOG["ManhwareadsWebs"] = {"key": 'manhwareads', "name": 'Manhwa Reads', "family": 'madara', "base_url": 'https://manhwareads.com'}

class SleepytranslationsWebs(MadaraWebs):
    """Sleepy Translations (S:madara/sleepytranslations)"""
    def __init__(self):
        super().__init__(base_url='https://sleepytranslations.com', sf='sleepytranslations')

CATALOG["SleepytranslationsWebs"] = {"key": 'sleepytranslations', "name": 'Sleepy Translations', "family": 'madara', "base_url": 'https://sleepytranslations.com'}

class TritiniaWebs(MadaraWebs):
    """Tritinia Scans (S:madara/tritinia)"""
    def __init__(self):
        super().__init__(base_url='https://tritinia.org', sf='tritinia')

CATALOG["TritiniaWebs"] = {"key": 'tritinia', "name": 'Tritinia Scans', "family": 'madara', "base_url": 'https://tritinia.org'}

class KokomangasWebs(MadaraWebs):
    """KokoMangas (S:madara/kokomangas)"""
    def __init__(self):
        super().__init__(base_url='https://kokomangas.com', sf='kokomangas')

CATALOG["KokomangasWebs"] = {"key": 'kokomangas', "name": 'KokoMangas', "family": 'madara', "base_url": 'https://kokomangas.com'}

class AllporncomicioWebs(MadaraWebs):
    """AllPornComic.io (S:madara/allporncomicio)"""
    def __init__(self):
        super().__init__(base_url='https://allporncomic.io', sf='allporncomicio')

CATALOG["AllporncomicioWebs"] = {"key": 'allporncomicio', "name": 'AllPornComic.io', "family": 'madara', "base_url": 'https://allporncomic.io'}

class ApcomicsWebs(MadaraWebs):
    """AP Comics (S:madara/apcomics)"""
    def __init__(self):
        super().__init__(base_url='https://apcomics.org', sf='apcomics')

CATALOG["ApcomicsWebs"] = {"key": 'apcomics', "name": 'AP Comics', "family": 'madara', "base_url": 'https://apcomics.org'}

class CartoonpornWebs(MadaraWebs):
    """CartoonPorn (S:madara/cartoonporn)"""
    def __init__(self):
        super().__init__(base_url='https://cartoonporn.to', sf='cartoonporn')

CATALOG["CartoonpornWebs"] = {"key": 'cartoonporn', "name": 'CartoonPorn', "family": 'madara', "base_url": 'https://cartoonporn.to'}

class Ero18xWebs(MadaraWebs):
    """Ero18x (S:madara/ero18x)"""
    def __init__(self):
        super().__init__(base_url='https://ero18x.com', sf='ero18x')

CATALOG["Ero18xWebs"] = {"key": 'ero18x', "name": 'Ero18x', "family": 'madara', "base_url": 'https://ero18x.com'}

class GedecomixWebs(MadaraWebs):
    """GEDE Comix (S:madara/gedecomix)"""
    def __init__(self):
        super().__init__(base_url='https://gedecomix.com', sf='gedecomix')

CATALOG["GedecomixWebs"] = {"key": 'gedecomix', "name": 'GEDE Comix', "family": 'madara', "base_url": 'https://gedecomix.com'}

class MangaforfreeWebs(MadaraWebs):
    """MangaForFree (S:madara/mangaforfree)"""
    def __init__(self):
        super().__init__(base_url='https://mangaforfree.net', sf='mangaforfree')

CATALOG["MangaforfreeWebs"] = {"key": 'mangaforfree', "name": 'MangaForFree', "family": 'madara', "base_url": 'https://mangaforfree.net'}

class ManhwadenWebs(MadaraWebs):
    """ManhwaDen (S:madara/manhwaden)"""
    def __init__(self):
        super().__init__(base_url='https://manhwaden.com', sf='manhwaden')

CATALOG["ManhwadenWebs"] = {"key": 'manhwaden', "name": 'ManhwaDen', "family": 'madara', "base_url": 'https://manhwaden.com'}

class WebtoonscanWebs(MadaraWebs):
    """WebtoonScan (S:madara/webtoonscan)"""
    def __init__(self):
        super().__init__(base_url='https://webtoonscan.org', sf='webtoonscan')

CATALOG["WebtoonscanWebs"] = {"key": 'webtoonscan', "name": 'WebtoonScan', "family": 'madara', "base_url": 'https://webtoonscan.org'}

class YaoiscanWebs(MadaraWebs):
    """YaoiScan (S:madara/yaoiscan)"""
    def __init__(self):
        super().__init__(base_url='https://yaoiscan.com', sf='yaoiscan')

CATALOG["YaoiscanWebs"] = {"key": 'yaoiscan', "name": 'YaoiScan', "family": 'madara', "base_url": 'https://yaoiscan.com'}

class AkazascansWebs(MangaThemesiaWebs):
    """Akaza Scans (S:mangathemesia/akazascans)"""
    def __init__(self):
        super().__init__(base_url='https://akazascans.org', sf='akazascans')

CATALOG["AkazascansWebs"] = {"key": 'akazascans', "name": 'Akaza Scans', "family": 'mangathemesia', "base_url": 'https://akazascans.org'}

class ArenascanWebs(MangaThemesiaWebs):
    """Arena Scans (S:mangathemesia/arenascan)"""
    def __init__(self):
        super().__init__(base_url='https://arenascan.com', sf='arenascan')

CATALOG["ArenascanWebs"] = {"key": 'arenascan', "name": 'Arena Scans', "family": 'mangathemesia', "base_url": 'https://arenascan.com'}

class AsterscansWebs(MangaThemesiaWebs):
    """Aster Scans (S:mangathemesia/asterscans)"""
    def __init__(self):
        super().__init__(base_url='https://asterscans.com', sf='asterscans')

CATALOG["AsterscansWebs"] = {"key": 'asterscans', "name": 'Aster Scans', "family": 'mangathemesia', "base_url": 'https://asterscans.com'}

class LagoonscansWebs(MangaThemesiaWebs):
    """Lagoon Scans (S:mangathemesia/lagoonscans)"""
    def __init__(self):
        super().__init__(base_url='https://lagoonscans.net', sf='lagoonscans')

CATALOG["LagoonscansWebs"] = {"key": 'lagoonscans', "name": 'Lagoon Scans', "family": 'mangathemesia', "base_url": 'https://lagoonscans.net'}

class MangatrendWebs(MangaThemesiaWebs):
    """Manga Trend (S:mangathemesia/mangatrend)"""
    def __init__(self):
        super().__init__(base_url='https://mangatrend.org', sf='mangatrend')

CATALOG["MangatrendWebs"] = {"key": 'mangatrend', "name": 'Manga Trend', "family": 'mangathemesia', "base_url": 'https://mangatrend.org'}

class RackusWebs(MangaThemesiaWebs):
    """Rackus (S:mangathemesia/rackus)"""
    def __init__(self):
        super().__init__(base_url='https://rackusreads.com', sf='rackus')

CATALOG["RackusWebs"] = {"key": 'rackus', "name": 'Rackus', "family": 'mangathemesia', "base_url": 'https://rackusreads.com'}

class RagescansWebs(MangaThemesiaWebs):
    """Rage Scans (S:mangathemesia/ragescans)"""
    def __init__(self):
        super().__init__(base_url='https://ragescans.com', sf='ragescans')

CATALOG["RagescansWebs"] = {"key": 'ragescans', "name": 'Rage Scans', "family": 'mangathemesia', "base_url": 'https://ragescans.com'}

class RavenscansWebs(MangaThemesiaWebs):
    """Raven Scans (S:mangathemesia/ravenscans)"""
    def __init__(self):
        super().__init__(base_url='https://ravenscans.org', sf='ravenscans')

CATALOG["RavenscansWebs"] = {"key": 'ravenscans', "name": 'Raven Scans', "family": 'mangathemesia', "base_url": 'https://ravenscans.org'}

class ScythescansWebs(MangaThemesiaWebs):
    """Scythe Scans (S:mangathemesia/scythescans)"""
    def __init__(self):
        super().__init__(base_url='https://scythescans.com', sf='scythescans')

CATALOG["ScythescansWebs"] = {"key": 'scythescans', "name": 'Scythe Scans', "family": 'mangathemesia', "base_url": 'https://scythescans.com'}

class VioletmangaWebs(MangaThemesiaWebs):
    """Violet Scans (S:mangathemesia/violetmanga)"""
    def __init__(self):
        super().__init__(base_url='https://violetmanga.com', sf='violetmanga')

CATALOG["VioletmangaWebs"] = {"key": 'violetmanga', "name": 'Violet Scans', "family": 'mangathemesia', "base_url": 'https://violetmanga.com'}

class Manhwa18txWebs(YiimangaWebs):
    """Manhwa18TX (S:yiimanga/manhwa18tx)"""
    def __init__(self):
        super().__init__(base_url='https://manhwa18tx.com', sf='manhwa18tx')

CATALOG["Manhwa18txWebs"] = {"key": 'manhwa18tx', "name": 'Manhwa18TX', "family": 'yiimanga', "base_url": 'https://manhwa18tx.com'}

class HouseofotakusWebs(MadaraWebs):
    """House Of Otakus (S:madara/houseofotakus)"""
    def __init__(self):
        super().__init__(base_url='https://houseofotakusv2.xyz', sf='houseofotakus')

CATALOG["HouseofotakusWebs"] = {"key": 'houseofotakus', "name": 'House Of Otakus', "family": 'madara', "base_url": 'https://houseofotakusv2.xyz'}

class KazokudenWebs(MadaraWebs):
    """Kazoku Den (S:madara/kazokuden)"""
    def __init__(self):
        super().__init__(base_url='https://kazokuden.com', sf='kazokuden')

CATALOG["KazokudenWebs"] = {"key": 'kazokuden', "name": 'Kazoku Den', "family": 'madara', "base_url": 'https://kazokuden.com'}

class MarmotaWebs(MadaraWebs):
    """Marmota (S:madara/marmota)"""
    def __init__(self):
        super().__init__(base_url='https://marmota.me', sf='marmota')

CATALOG["MarmotaWebs"] = {"key": 'marmota', "name": 'Marmota', "family": 'madara', "base_url": 'https://marmota.me'}

class MonopolymanhuaWebs(MadaraWebs):
    """Monopoly Scan (S:madara/monopolymanhua)"""
    def __init__(self):
        super().__init__(base_url='https://monopolymanhua.com', sf='monopolymanhua')

CATALOG["MonopolymanhuaWebs"] = {"key": 'monopolymanhua', "name": 'Monopoly Scan', "family": 'madara', "base_url": 'https://monopolymanhua.com'}

class RagnarokscanlationWebs(MadaraWebs):
    """Ragnarok Scanlation (S:madara/ragnarokscanlation)"""
    def __init__(self):
        super().__init__(base_url='https://ragnarokscanlation.org', sf='ragnarokscanlation')

CATALOG["RagnarokscanlationWebs"] = {"key": 'ragnarokscanlation', "name": 'Ragnarok Scanlation', "family": 'madara', "base_url": 'https://ragnarokscanlation.org'}

class TopcomicpornoWebs(MadaraWebs):
    """TopComicPorno (S:madara/topcomicporno)"""
    def __init__(self):
        super().__init__(base_url='https://topcomicporno.com', sf='topcomicporno')

CATALOG["TopcomicpornoWebs"] = {"key": 'topcomicporno', "name": 'TopComicPorno', "family": 'madara', "base_url": 'https://topcomicporno.com'}

class SeraphicdeviltryesWebs(MadaraWebs):
    """SeraphicDeviltry ES (S:madara/seraphicdeviltryes)"""
    def __init__(self):
        super().__init__(base_url='https://spanish.seraphic-deviltry.com', sf='seraphicdeviltryes')

CATALOG["SeraphicdeviltryesWebs"] = {"key": 'seraphicdeviltryes', "name": 'SeraphicDeviltry ES', "family": 'madara', "base_url": 'https://spanish.seraphic-deviltry.com'}

class YurionlineWebs(MadaraWebs):
    """Yuri-Online (S:madara/yurionline)"""
    def __init__(self):
        super().__init__(base_url='https://yuri-online.com', sf='yurionline')

CATALOG["YurionlineWebs"] = {"key": 'yurionline', "name": 'Yuri-Online', "family": 'madara', "base_url": 'https://yuri-online.com'}

class LectovelaWebs(MangaThemesiaWebs):
    """Miau Scan (S:mangathemesia/lectovela)"""
    def __init__(self):
        super().__init__(base_url='https://leer.lectovela.com', sf='lectovela')

CATALOG["LectovelaWebs"] = {"key": 'lectovela', "name": 'Miau Scan', "family": 'mangathemesia', "base_url": 'https://leer.lectovela.com'}

class BokugentsWebs(MangaThemesiaWebs):
    """BokugenTranslation (S:mangathemesia/bokugents)"""
    def __init__(self):
        super().__init__(base_url='https://bokugents.com', sf='bokugents')

CATALOG["BokugentsWebs"] = {"key": 'bokugents', "name": 'BokugenTranslation', "family": 'mangathemesia', "base_url": 'https://bokugents.com'}

class LegionscansWebs(MangaThemesiaWebs):
    """Cerberus Series (S:mangathemesia/legionscans)"""
    def __init__(self):
        super().__init__(base_url='https://legionscans.com', sf='legionscans')

CATALOG["LegionscansWebs"] = {"key": 'legionscans', "name": 'Cerberus Series', "family": 'mangathemesia', "base_url": 'https://legionscans.com'}

class NekoprojectWebs(MangaThemesiaWebs):
    """NekoScans (S:mangathemesia/nekoproject)"""
    def __init__(self):
        super().__init__(base_url='https://nekoproject.org', sf='nekoproject')

CATALOG["NekoprojectWebs"] = {"key": 'nekoproject', "name": 'NekoScans', "family": 'mangathemesia', "base_url": 'https://nekoproject.org'}

class RakuentranslationsWebs(MangaThemesiaWebs):
    """Rakuen Translations (S:mangathemesia/rakuentranslations)"""
    def __init__(self):
        super().__init__(base_url='https://rakuentranslations.com', sf='rakuentranslations')

CATALOG["RakuentranslationsWebs"] = {"key": 'rakuentranslations', "name": 'Rakuen Translations', "family": 'mangathemesia', "base_url": 'https://rakuentranslations.com'}

class UchuujinmangasWebs(MangaThemesiaWebs):
    """Uchuujin Projects (S:mangathemesia/uchuujinmangas)"""
    def __init__(self):
        super().__init__(base_url='https://uchuujinmangas.com', sf='uchuujinmangas')

CATALOG["UchuujinmangasWebs"] = {"key": 'uchuujinmangas', "name": 'Uchuujin Projects', "family": 'mangathemesia', "base_url": 'https://uchuujinmangas.com'}

class UndertranslationsWebs(MangaThemesiaWebs):
    """UnderTranslations (S:mangathemesia/undertranslations)"""
    def __init__(self):
        super().__init__(base_url='https://undertranslations.com', sf='undertranslations')

CATALOG["UndertranslationsWebs"] = {"key": 'undertranslations', "name": 'UnderTranslations', "family": 'mangathemesia', "base_url": 'https://undertranslations.com'}

class AsialotusWebs(MangaThemesiaWebs):
    """Asia Lotus (S:mangathemesia/asialotus)"""
    def __init__(self):
        super().__init__(base_url='https://asialotuss.com', sf='asialotus')

CATALOG["AsialotusWebs"] = {"key": 'asialotus', "name": 'Asia Lotus', "family": 'mangathemesia', "base_url": 'https://asialotuss.com'}

class BymichibyWebs(MangaThemesiaWebs):
    """Bymichi Scan (S:mangathemesia/bymichiby)"""
    def __init__(self):
        super().__init__(base_url='https://bymichiby.com', sf='bymichiby')

CATALOG["BymichibyWebs"] = {"key": 'bymichiby', "name": 'Bymichi Scan', "family": 'mangathemesia', "base_url": 'https://bymichiby.com'}

class SeinagiWebs(FoolSlideWebs):
    """Seinagi (S:foolslide/seinagi)"""
    def __init__(self):
        super().__init__(base_url='https://reader.seinagi.org.es', sf='seinagi')

CATALOG["SeinagiWebs"] = {"key": 'seinagi', "name": 'Seinagi', "family": 'foolslide', "base_url": 'https://reader.seinagi.org.es'}

class SeinagiesWebs(FoolSlideWebs):
    """Seinagi ES (S:foolslide/seinagies)"""
    def __init__(self):
        super().__init__(base_url='https://online.seinagi.org.es', sf='seinagies')

CATALOG["SeinagiesWebs"] = {"key": 'seinagies', "name": 'Seinagi ES', "family": 'foolslide', "base_url": 'https://online.seinagi.org.es'}

class SeinagiadultoWebs(FoolSlideWebs):
    """Seinagi Adulto (S:foolslide/seinagiadulto)"""
    def __init__(self):
        super().__init__(base_url='https://adulto.seinagi.org.es', sf='seinagiadulto')

CATALOG["SeinagiadultoWebs"] = {"key": 'seinagiadulto', "name": 'Seinagi Adulto', "family": 'foolslide', "base_url": 'https://adulto.seinagi.org.es'}

class DeathtollscansWebs(FoolSlideWebs):
    """Death Toll Scans (S:foolslide/deathtollscans)"""
    def __init__(self):
        super().__init__(base_url='https://reader.deathtollscans.net', sf='deathtollscans')

CATALOG["DeathtollscansWebs"] = {"key": 'deathtollscans', "name": 'Death Toll Scans', "family": 'foolslide', "base_url": 'https://reader.deathtollscans.net'}

class MangatellersWebs(FoolSlideWebs):
    """Mangatellers (S:foolslide/mangatellers)"""
    def __init__(self):
        super().__init__(base_url='https://reader.mangatellers.gr', sf='mangatellers')

CATALOG["MangatellersWebs"] = {"key": 'mangatellers', "name": 'Mangatellers', "family": 'foolslide', "base_url": 'https://reader.mangatellers.gr'}

class LolivaultWebs(FoolSlideWebs):
    """Lolivault (S:foolslide/lolivault)"""
    def __init__(self):
        super().__init__(base_url='https://lector.lolivault.net', sf='lolivault')

CATALOG["LolivaultWebs"] = {"key": 'lolivault', "name": 'Lolivault', "family": 'foolslide', "base_url": 'https://lector.lolivault.net'}

class MenudofansubWebs(FoolSlideWebs):
    """Menudo-Fansub (S:foolslide/menudofansub)"""
    def __init__(self):
        super().__init__(base_url='https://www.menudo-fansub.com', sf='menudofansub')

CATALOG["MenudofansubWebs"] = {"key": 'menudofansub', "name": 'Menudo-Fansub', "family": 'foolslide', "base_url": 'https://www.menudo-fansub.com'}

class NoranofansubWebs(FoolSlideWebs):
    """Nora no Fansub (S:foolslide/noranofansub)"""
    def __init__(self):
        super().__init__(base_url='https://www.noranofansub.com', sf='noranofansub')

CATALOG["NoranofansubWebs"] = {"key": 'noranofansub', "name": 'Nora no Fansub', "family": 'foolslide', "base_url": 'https://www.noranofansub.com'}

class Pzykosis666hfansubWebs(FoolSlideWebs):
    """Pzykosis666HFansub (S:foolslide/pzykosis666hfansub)"""
    def __init__(self):
        super().__init__(base_url='https://lector.pzykosis666hfansub.com', sf='pzykosis666hfansub')

CATALOG["Pzykosis666hfansubWebs"] = {"key": 'pzykosis666hfansub', "name": 'Pzykosis666HFansub', "family": 'foolslide', "base_url": 'https://lector.pzykosis666hfansub.com'}

class ArtlapsaWebs(KeyoappWebs):
    """Art Lapsa (S:keyoapp/artlapsa)"""
    def __init__(self):
        super().__init__(base_url='https://artlapsa.com', sf='artlapsa', variant='livewire')

CATALOG["ArtlapsaWebs"] = {"key": 'artlapsa', "name": 'Art Lapsa', "family": 'keyoapp', "base_url": 'https://artlapsa.com'}

class AsmotoonWebs(KeyoappWebs):
    """Asmodeus Scans (S:keyoapp/asmotoon)"""
    def __init__(self):
        super().__init__(base_url='https://asmotoon.com', sf='asmotoon', variant='v2')

CATALOG["AsmotoonWebs"] = {"key": 'asmotoon', "name": 'Asmodeus Scans', "family": 'keyoapp', "base_url": 'https://asmotoon.com'}

class ErisscansWebs(KeyoappWebs):
    """Eris Scans (S:keyoapp/erisscans)"""
    def __init__(self):
        super().__init__(base_url='https://erisscans.com', sf='erisscans', variant='v1')

CATALOG["ErisscansWebs"] = {"key": 'erisscans', "name": 'Eris Scans', "family": 'keyoapp', "base_url": 'https://erisscans.com'}

class KaizenscanWebs(KeyoappWebs):
    """Kaizen Scan (S:keyoapp/kaizenscan)"""
    def __init__(self):
        super().__init__(base_url='https://kaizenscan.com', sf='kaizenscan', variant='v2')

CATALOG["KaizenscanWebs"] = {"key": 'kaizenscan', "name": 'Kaizen Scan', "family": 'keyoapp', "base_url": 'https://kaizenscan.com'}

class KewnscansWebs(KeyoappWebs):
    """Kewn Scans (S:keyoapp/kewnscans)"""
    def __init__(self):
        super().__init__(base_url='https://kewnscans.org', sf='kewnscans', variant='v1')

CATALOG["KewnscansWebs"] = {"key": 'kewnscans', "name": 'Kewn Scans', "family": 'keyoapp', "base_url": 'https://kewnscans.org'}

class KitsunedawnWebs(KeyoappWebs):
    """Kitsune Dawn (S:keyoapp/kitsunedawn)"""
    def __init__(self):
        super().__init__(base_url='https://kitsunedawn.com', sf='kitsunedawn', variant='livewire')

CATALOG["KitsunedawnWebs"] = {"key": 'kitsunedawn', "name": 'Kitsune Dawn', "family": 'keyoapp', "base_url": 'https://kitsunedawn.com'}

class MeitoonWebs(KeyoappWebs):
    """MeiToon (S:keyoapp/meitoon)"""
    def __init__(self):
        super().__init__(base_url='https://meitoon.org', sf='meitoon', variant='v1')

CATALOG["MeitoonWebs"] = {"key": 'meitoon', "name": 'MeiToon', "family": 'keyoapp', "base_url": 'https://meitoon.org'}

class MistscansWebs(KeyoappWebs):
    """Mist Scans (S:keyoapp/mistscans)"""
    def __init__(self):
        super().__init__(base_url='https://mistscans.to', sf='mistscans', variant='v2')

CATALOG["MistscansWebs"] = {"key": 'mistscans', "name": 'Mist Scans', "family": 'keyoapp', "base_url": 'https://mistscans.to'}

class NyanukafeWebs(KeyoappWebs):
    """Nyanu Kafe (S:keyoapp/nyanukafe)"""
    def __init__(self):
        super().__init__(base_url='https://nyanukafe.com', sf='nyanukafe', variant='v1')

CATALOG["NyanukafeWebs"] = {"key": 'nyanukafe', "name": 'Nyanu Kafe', "family": 'keyoapp', "base_url": 'https://nyanukafe.com'}

class RitharscansWebs(KeyoappWebs):
    """RitharScans (S:keyoapp/ritharscans)"""
    def __init__(self):
        super().__init__(base_url='https://ritharscans.com', sf='ritharscans', variant='livewire')

CATALOG["RitharscansWebs"] = {"key": 'ritharscans', "name": 'RitharScans', "family": 'keyoapp', "base_url": 'https://ritharscans.com'}

class SirenscansWebs(KeyoappWebs):
    """Siren Scans (S:keyoapp/sirenscans)"""
    def __init__(self):
        super().__init__(base_url='https://sirenscans.net', sf='sirenscans', variant='v2')

CATALOG["SirenscansWebs"] = {"key": 'sirenscans', "name": 'Siren Scans', "family": 'keyoapp', "base_url": 'https://sirenscans.net'}

class GenztoonsWebs(KeyoappWebs):
    """Genz Toons (S:keyoapp/genztoons)"""
    def __init__(self):
        super().__init__(base_url='https://genztoons.net', sf='genztoons', variant='v2')

CATALOG["GenztoonsWebs"] = {"key": 'genztoons', "name": 'Genz Toons', "family": 'keyoapp', "base_url": 'https://genztoons.net'}

class TimelesstoonsWebs(KeyoappWebs):
    """TimelessToons (S:keyoapp/timelesstoons)"""
    def __init__(self):
        super().__init__(base_url='https://timelesstoons.net', sf='timelesstoons', variant='v2')

CATALOG["TimelesstoonsWebs"] = {"key": 'timelesstoons', "name": 'TimelessToons', "family": 'keyoapp', "base_url": 'https://timelesstoons.net'}

class WriterscansWebs(KeyoappWebs):
    """Writer Scans (S:keyoapp/writerscans)"""
    def __init__(self):
        super().__init__(base_url='https://writerscans.com', sf='writerscans', variant='v1')

CATALOG["WriterscansWebs"] = {"key": 'writerscans', "name": 'Writer Scans', "family": 'keyoapp', "base_url": 'https://writerscans.com'}

class ManhuascansWebs(GoDaWebs):
    """Goda (S:goda/manhuascans)"""
    def __init__(self):
        super().__init__(base_url='https://manhuascans.org', sf='manhuascans')

CATALOG["ManhuascansWebs"] = {"key": 'manhuascans', "name": 'Goda', "family": 'goda', "base_url": 'https://manhuascans.org'}

class ManganowWebs(MangaReaderWebs):
    """MangaNow (S:mangareader/manganow)"""
    def __init__(self):
        super().__init__(base_url='https://manganow.to', sf='manganow')

CATALOG["ManganowWebs"] = {"key": 'manganow', "name": 'MangaNow', "family": 'mangareader', "base_url": 'https://manganow.to'}

class NyxscansWebs(IkenWebs):
    """Nyx Scans (S:iken/nyxscans)"""
    def __init__(self):
        super().__init__(base_url='https://nyxscans.com', sf='nyxscans')

CATALOG["NyxscansWebs"] = {"key": 'nyxscans', "name": 'Nyx Scans', "family": 'iken', "base_url": 'https://nyxscans.com'}

class OrionscansWebs(IkenWebs):
    """Orion Scans (S:iken/orionscans)"""
    def __init__(self):
        super().__init__(base_url='https://orion-scans.com', sf='orionscans')

CATALOG["OrionscansWebs"] = {"key": 'orionscans', "name": 'Orion Scans', "family": 'iken', "base_url": 'https://orion-scans.com'}

class SanascansWebs(IkenWebs):
    """Sana Scans (S:iken/sanascans)"""
    def __init__(self):
        super().__init__(base_url='https://sanascans.com', sf='sanascans')

CATALOG["SanascansWebs"] = {"key": 'sanascans', "name": 'Sana Scans', "family": 'iken', "base_url": 'https://sanascans.com'}

class LuacomicWebs(HeanCmsWebs):
    """Lua Scans (S:heancms/luacomic)"""
    def __init__(self):
        super().__init__(base_url='https://luacomic.org', sf='luacomic')

CATALOG["LuacomicWebs"] = {"key": 'luacomic', "name": 'Lua Scans', "family": 'heancms', "base_url": 'https://luacomic.org'}

class MangataroWebs(MangaTaroWebs):
    """MangaTaro (S:mangataro/mangataro)"""
    def __init__(self):
        super().__init__(base_url='https://mangataro.org', sf='mangataro')

CATALOG["MangataroWebs"] = {"key": 'mangataro', "name": 'MangaTaro', "family": 'mangataro', "base_url": 'https://mangataro.org'}

class RoliascanWebs(MangaTaroWebs):
    """Rolia Scan (S:mangataro/roliascan)"""
    def __init__(self):
        super().__init__(base_url='https://roliascan.com', sf='roliascan')

CATALOG["RoliascanWebs"] = {"key": 'roliascan', "name": 'Rolia Scan', "family": 'mangataro', "base_url": 'https://roliascan.com'}

class ReadcomicsonlineWebs(MMRcmsWebs):
    """Read Comics Online (S:mmrcms/readcomicsonline)"""
    def __init__(self):
        super().__init__(base_url='https://readcomicsonline.ru', sf='readcomicsonline')

CATALOG["ReadcomicsonlineWebs"] = {"key": 'readcomicsonline', "name": 'Read Comics Online', "family": 'mmrcms', "base_url": 'https://readcomicsonline.ru'}

class AnzmangaWebs(MMRcmsWebs):
    """AnzManga (S:mmrcms/anzmanga)"""
    def __init__(self):
        super().__init__(base_url='https://www.anzmanga25.com', sf='anzmanga', lang='es')

CATALOG["AnzmangaWebs"] = {"key": 'anzmanga', "name": 'AnzManga', "family": 'mmrcms', "base_url": 'https://www.anzmanga25.com'}

class MurimscansWebs(ZeistMangaWebs):
    """MurimScan (S:zeistmanga/murimscans)"""
    def __init__(self):
        super().__init__(base_url='https://www.murimscans.site', sf='murimscans', lang='en')

CATALOG["MurimscansWebs"] = {"key": 'murimscans', "name": 'MurimScan', "family": 'zeistmanga', "base_url": 'https://www.murimscans.site'}

class DarkroomfansubWebs(ZeistMangaWebs):
    """Dark Room Fansub (S:zeistmanga/darkroomfansub)"""
    def __init__(self):
        super().__init__(base_url='https://lector-darkroomfansub.blogspot.com', sf='darkroomfansub', lang='es')

CATALOG["DarkroomfansubWebs"] = {"key": 'darkroomfansub', "name": 'Dark Room Fansub', "family": 'zeistmanga', "base_url": 'https://lector-darkroomfansub.blogspot.com'}

class DatgarscanlationWebs(ZeistMangaWebs):
    """Dat-Gar Scan (S:zeistmanga/datgarscanlation)"""
    def __init__(self):
        super().__init__(base_url='https://datgarscanlation.blogspot.com', sf='datgarscanlation', lang='es')

CATALOG["DatgarscanlationWebs"] = {"key": 'datgarscanlation', "name": 'Dat-Gar Scan', "family": 'zeistmanga', "base_url": 'https://datgarscanlation.blogspot.com'}

class HibonblWebs(ZeistMangaWebs):
    """Hibon BL Scanlation (S:zeistmanga/hibonbl)"""
    def __init__(self):
        super().__init__(base_url='https://hibon-bl.blogspot.com', sf='hibonbl', lang='es')

CATALOG["HibonblWebs"] = {"key": 'hibonbl', "name": 'Hibon BL Scanlation', "family": 'zeistmanga', "base_url": 'https://hibon-bl.blogspot.com'}

class JentranslationWebs(ZeistMangaWebs):
    """JenTranslation (S:zeistmanga/jentranslation)"""
    def __init__(self):
        super().__init__(base_url='https://jentranslation11.blogspot.com', sf='jentranslation', lang='es')

CATALOG["JentranslationWebs"] = {"key": 'jentranslation', "name": 'JenTranslation', "family": 'zeistmanga', "base_url": 'https://jentranslation11.blogspot.com'}

class KokkokuteiWebs(ZeistMangaWebs):
    """Kokkokutei Scan KT (S:zeistmanga/kokkokutei)"""
    def __init__(self):
        super().__init__(base_url='https://kokkokuteisukyankt.blogspot.com', sf='kokkokutei', lang='es')

CATALOG["KokkokuteiWebs"] = {"key": 'kokkokutei', "name": 'Kokkokutei Scan KT', "family": 'zeistmanga', "base_url": 'https://kokkokuteisukyankt.blogspot.com'}

class MangadramaWebs(InitMangaWebs):
    """Manga Drama (S:initmanga/mangadrama)"""
    def __init__(self):
        super().__init__(base_url='https://mangadrama.com', sf='mangadrama', directory='manga')

CATALOG["MangadramaWebs"] = {"key": 'mangadrama', "name": 'Manga Drama', "family": 'initmanga', "base_url": 'https://mangadrama.com'}

class MgreadWebs(InitMangaWebs):
    """Mgread.io (S:initmanga/mgread)"""
    def __init__(self):
        super().__init__(base_url='https://mgread.io', sf='mgread', directory='manga')

CATALOG["MgreadWebs"] = {"key": 'mgread', "name": 'Mgread.io', "family": 'initmanga', "base_url": 'https://mgread.io'}

class MangabatsWebs(MangaBoxWebs):
    """Mangabat (S:mangabox/mangabats)"""
    def __init__(self):
        super().__init__(base_url='https://www.mangabats.com', sf='mangabats', legacy=True)

CATALOG["MangabatsWebs"] = {"key": 'mangabats', "name": 'Mangabat', "family": 'mangabox', "base_url": 'https://www.mangabats.com'}

class XoxocomicWebs(WpcomicsWebs):
    """XOXO Comics (S:wpcomics/xoxocomic)"""
    def __init__(self):
        super().__init__(base_url='https://xoxocomic.com', sf='xoxocomic', search_path='search-comic', pages_suffix='/all')

CATALOG["XoxocomicWebs"] = {"key": 'xoxocomic', "name": 'XOXO Comics', "family": 'wpcomics', "base_url": 'https://xoxocomic.com'}

class MangahomeWebs(MangaThemesiaWebs):
    """MangaHome (S:mangathemesia/mangahome)"""
    def __init__(self):
        super().__init__(base_url='https://www.mangahome.com', sf='mangahome')

CATALOG["MangahomeWebs"] = {"key": 'mangahome', "name": 'MangaHome', "family": 'mangathemesia', "base_url": 'https://www.mangahome.com'}

class MangafreeWebs(MadaraWebs):
    """Mangafree (S:madara/mangafree)"""
    def __init__(self):
        super().__init__(base_url='https://eggplants.net', sf='mangafree')

CATALOG["MangafreeWebs"] = {"key": 'mangafree', "name": 'Mangafree', "family": 'madara', "base_url": 'https://eggplants.net'}

class CoffeemangaWebs(MangaThemesiaWebs):
    """Coffee Manga (S:mangathemesia/coffeemanga)"""
    def __init__(self):
        super().__init__(base_url='https://coffeemanga.net', sf='coffeemanga')

CATALOG["CoffeemangaWebs"] = {"key": 'coffeemanga', "name": 'Coffee Manga', "family": 'mangathemesia', "base_url": 'https://coffeemanga.net'}

class MangaparktvWebs(MadaraWebs):
    """MangaPark.tv (S:madara/mangaparktv)"""
    def __init__(self):
        super().__init__(base_url='https://mangapark.tv', sf='mangaparktv')

CATALOG["MangaparktvWebs"] = {"key": 'mangaparktv', "name": 'MangaPark.tv', "family": 'madara', "base_url": 'https://mangapark.tv'}

class ToongodWebs(YiimangaWebs):
    """ToonGod.cc (S:yiimanga/toongod)"""
    def __init__(self):
        super().__init__(base_url='https://toongod.cc', sf='toongod')

CATALOG["ToongodWebs"] = {"key": 'toongod', "name": 'ToonGod.cc', "family": 'yiimanga', "base_url": 'https://toongod.cc'}

class ManhwaclubWebs(MadaraWebs):
    """ManhwaClub.net (S:madara/manhwaclub)"""
    def __init__(self):
        super().__init__(base_url='https://manhwaclub.net', sf='manhwaclub')

CATALOG["ManhwaclubWebs"] = {"key": 'manhwaclub', "name": 'ManhwaClub.net', "family": 'madara', "base_url": 'https://manhwaclub.net'}

class Hentai20Webs(YiimangaWebs):
    """Hentai20 (S:yiimanga/hentai20)"""
    def __init__(self):
        super().__init__(base_url='https://hentai20.lol', sf='hentai20')

CATALOG["Hentai20Webs"] = {"key": 'hentai20', "name": 'Hentai20', "family": 'yiimanga', "base_url": 'https://hentai20.lol'}

class HentaidesiWebs(MangaThemesiaWebs):
    """Hentai Desi (S:mangathemesia/hentaidesi)"""
    def __init__(self):
        super().__init__(base_url='https://hentaidesi.com', sf='hentaidesi')

CATALOG["HentaidesiWebs"] = {"key": 'hentaidesi', "name": 'Hentai Desi', "family": 'mangathemesia', "base_url": 'https://hentaidesi.com'}

class TopmanhuafanWebs(MadaraWebs):
    """TopManhua.fan (S:madara/topmanhuafan)"""
    def __init__(self):
        super().__init__(base_url='https://www.topmanhua.fan', sf='topmanhuafan')

CATALOG["TopmanhuafanWebs"] = {"key": 'topmanhuafan', "name": 'TopManhua.fan', "family": 'madara', "base_url": 'https://www.topmanhua.fan'}

class HeavenmangaWebs(MadaraWebs):
    """HeavenManga (S:madara/heavenmanga)"""
    def __init__(self):
        super().__init__(base_url='https://heavenmanga.com', sf='heavenmanga')

CATALOG["HeavenmangaWebs"] = {"key": 'heavenmanga', "name": 'HeavenManga', "family": 'madara', "base_url": 'https://heavenmanga.com'}

class OmegascansWebs(HeanCmsWebs):
    """Omega Scans (S:heancms/omegascans)"""
    def __init__(self):
        super().__init__(base_url='https://omegascans.org', sf='omegascans')

CATALOG["OmegascansWebs"] = {"key": 'omegascans', "name": 'Omega Scans', "family": 'heancms', "base_url": 'https://omegascans.org'}

class AllporncomicWebs(MadaraWebs):
    """AllPornComic (S:madara/allporncomic)"""
    def __init__(self):
        super().__init__(base_url='https://allporncomic.com', sf='allporncomic')

CATALOG["AllporncomicWebs"] = {"key": 'allporncomic', "name": 'AllPornComic', "family": 'madara', "base_url": 'https://allporncomic.com'}

class Hm2dWebs(MadaraWebs):
    """HM2D (S:madara/hm2d)"""
    def __init__(self):
        super().__init__(base_url='https://doujindistrict.com', sf='hm2d')

CATALOG["Hm2dWebs"] = {"key": 'hm2d', "name": 'HM2D', "family": 'madara', "base_url": 'https://doujindistrict.com'}

class Hentai1ioWebs(MadaraWebs):
    """Hentai1.io (S:madara/hentai1io)"""
    def __init__(self):
        super().__init__(base_url='https://hentai1.io', sf='hentai1io')

CATALOG["Hentai1ioWebs"] = {"key": 'hentai1io', "name": 'Hentai1.io', "family": 'madara', "base_url": 'https://hentai1.io'}

class Hentai4freeWebs(MadaraWebs):
    """Hentai4Free (S:madara/hentai4free)"""
    def __init__(self):
        super().__init__(base_url='https://hentai4free.net', sf='hentai4free')

CATALOG["Hentai4freeWebs"] = {"key": 'hentai4free', "name": 'Hentai4Free', "family": 'madara', "base_url": 'https://hentai4free.net'}

class HentaixcomicWebs(MadaraWebs):
    """HentaiXComic (S:madara/hentaixcomic)"""
    def __init__(self):
        super().__init__(base_url='https://hentaixcomic.com', sf='hentaixcomic')

CATALOG["HentaixcomicWebs"] = {"key": 'hentaixcomic', "name": 'HentaiXComic', "family": 'madara', "base_url": 'https://hentaixcomic.com'}

class HentaixdickgirlWebs(MadaraWebs):
    """HentaiXDickgirl (S:madara/hentaixdickgirl)"""
    def __init__(self):
        super().__init__(base_url='https://hentaixdickgirl.com', sf='hentaixdickgirl')

CATALOG["HentaixdickgirlWebs"] = {"key": 'hentaixdickgirl', "name": 'HentaiXDickgirl', "family": 'madara', "base_url": 'https://hentaixdickgirl.com'}

class HentaixyuriWebs(MadaraWebs):
    """HentaiXYuri (S:madara/hentaixyuri)"""
    def __init__(self):
        super().__init__(base_url='https://hentaixyuri.com', sf='hentaixyuri')

CATALOG["HentaixyuriWebs"] = {"key": 'hentaixyuri', "name": 'HentaiXYuri', "family": 'madara', "base_url": 'https://hentaixyuri.com'}

class LgbticsWebs(MadaraWebs):
    """Lgbtics (S:madara/lgbtics)"""
    def __init__(self):
        super().__init__(base_url='https://lgbtics.com', sf='lgbtics')

CATALOG["LgbticsWebs"] = {"key": 'lgbtics', "name": 'Lgbtics', "family": 'madara', "base_url": 'https://lgbtics.com'}

class LilymangaWebs(MadaraWebs):
    """Lily Manga (S:madara/lilymanga)"""
    def __init__(self):
        super().__init__(base_url='https://lilymanga.net', sf='lilymanga')

CATALOG["LilymangaWebs"] = {"key": 'lilymanga', "name": 'Lily Manga', "family": 'madara', "base_url": 'https://lilymanga.net'}

class Manga18freeWebs(MadaraWebs):
    """Manga18Free (S:madara/manga18free)"""
    def __init__(self):
        super().__init__(base_url='https://manga18free.com', sf='manga18free')

CATALOG["Manga18freeWebs"] = {"key": 'manga18free', "name": 'Manga18Free', "family": 'madara', "base_url": 'https://manga18free.com'}

class MangaforfreecomWebs(MadaraWebs):
    """Mangaforfree.com (S:madara/mangaforfreecom)"""
    def __init__(self):
        super().__init__(base_url='https://mangaforfree.com', sf='mangaforfreecom')

CATALOG["MangaforfreecomWebs"] = {"key": 'mangaforfreecom', "name": 'Mangaforfree.com', "family": 'madara', "base_url": 'https://mangaforfree.com'}

class Mangafree2Webs(MadaraWebs):
    """Mangafree (S:madara/mangafree2)"""
    def __init__(self):
        super().__init__(base_url='https://mangafree.info', sf='mangafree2')

CATALOG["Mangafree2Webs"] = {"key": 'mangafree2', "name": 'Mangafree', "family": 'madara', "base_url": 'https://mangafree.info'}

class Mangahot2Webs(MadaraWebs):
    """MangaHot (S:madara/mangahot2)"""
    def __init__(self):
        super().__init__(base_url='https://mangahot.org', sf='mangahot2')

CATALOG["Mangahot2Webs"] = {"key": 'mangahot2', "name": 'MangaHot', "family": 'madara', "base_url": 'https://mangahot.org'}

class Manhuaus2Webs(MadaraWebs):
    """ManhuaUS (S:madara/manhuaus2)"""
    def __init__(self):
        super().__init__(base_url='https://manhuaus.club', sf='manhuaus2')

CATALOG["Manhuaus2Webs"] = {"key": 'manhuaus2', "name": 'ManhuaUS', "family": 'madara', "base_url": 'https://manhuaus.club'}

class NovelcrowWebs(MadaraWebs):
    """NovelCrow (S:madara/novelcrow)"""
    def __init__(self):
        super().__init__(base_url='https://novelcrow.com', sf='novelcrow')

CATALOG["NovelcrowWebs"] = {"key": 'novelcrow', "name": 'NovelCrow', "family": 'madara', "base_url": 'https://novelcrow.com'}

class OrchisasiaWebs(MadaraWebs):
    """Orchisasia (S:madara/orchisasia)"""
    def __init__(self):
        super().__init__(base_url='https://www.orchisasia.org', sf='orchisasia')

CATALOG["OrchisasiaWebs"] = {"key": 'orchisasia', "name": 'Orchisasia', "family": 'madara', "base_url": 'https://www.orchisasia.org'}

class DoujinshellWebs(MadaraWebs):
    """DoujinsHell (S:madara/doujinshell)"""
    def __init__(self):
        super().__init__(base_url='https://doujinshell.net', sf='doujinshell')

CATALOG["DoujinshellWebs"] = {"key": 'doujinshell', "name": 'DoujinsHell', "family": 'madara', "base_url": 'https://doujinshell.net'}

class TopcomicpornonetWebs(MadaraWebs):
    """TopComicPorno.net (S:madara/topcomicpornonet)"""
    def __init__(self):
        super().__init__(base_url='https://topcomicporno.net', sf='topcomicpornonet')

CATALOG["TopcomicpornonetWebs"] = {"key": 'topcomicpornonet', "name": 'TopComicPorno.net', "family": 'madara', "base_url": 'https://topcomicporno.net'}

class AcervohentaiWebs(MadaraWebs):
    """Acervo Hentai (S:madara/acervohentai)"""
    def __init__(self):
        super().__init__(base_url='https://acervohentai.com', sf='acervohentai')

CATALOG["AcervohentaiWebs"] = {"key": 'acervohentai', "name": 'Acervo Hentai', "family": 'madara', "base_url": 'https://acervohentai.com'}

class AmuyWebs(MadaraWebs):
    """Amuy (S:madara/amuy)"""
    def __init__(self):
        super().__init__(base_url='https://apenasmaisumyaoi.com', sf='amuy')

CATALOG["AmuyWebs"] = {"key": 'amuy', "name": 'Amuy', "family": 'madara', "base_url": 'https://apenasmaisumyaoi.com'}

class ArthurscanWebs(MadaraWebs):
    """Arthur Scan (S:madara/arthurscan)"""
    def __init__(self):
        super().__init__(base_url='https://arthurscan.xyz', sf='arthurscan')

CATALOG["ArthurscanWebs"] = {"key": 'arthurscan', "name": 'Arthur Scan', "family": 'madara', "base_url": 'https://arthurscan.xyz'}

class BlackparadiseWebs(MadaraWebs):
    """Black Paradise (S:madara/blackparadise)"""
    def __init__(self):
        super().__init__(base_url='https://blackparadiseyaoi.com', sf='blackparadise')

CATALOG["BlackparadiseWebs"] = {"key": 'blackparadise', "name": 'Black Paradise', "family": 'madara', "base_url": 'https://blackparadiseyaoi.com'}

class CafecomyaoiWebs(MadaraWebs):
    """Café com Yaoi (S:madara/cafecomyaoi)"""
    def __init__(self):
        super().__init__(base_url='https://cafecomyaoi.com.br', sf='cafecomyaoi')

CATALOG["CafecomyaoiWebs"] = {"key": 'cafecomyaoi', "name": 'Café com Yaoi', "family": 'madara', "base_url": 'https://cafecomyaoi.com.br'}

class CovenscanWebs(MadaraWebs):
    """Coven Scan (S:madara/covenscan)"""
    def __init__(self):
        super().__init__(base_url='https://covendasbruxonas.com', sf='covenscan')

CATALOG["CovenscanWebs"] = {"key": 'covenscan', "name": 'Coven Scan', "family": 'madara', "base_url": 'https://covendasbruxonas.com'}

class EuphoriascanWebs(MadaraWebs):
    """Euphoria Scan (S:madara/euphoriascan)"""
    def __init__(self):
        super().__init__(base_url='https://euphoriascan.com', sf='euphoriascan')

CATALOG["EuphoriascanWebs"] = {"key": 'euphoriascan', "name": 'Euphoria Scan', "family": 'madara', "base_url": 'https://euphoriascan.com'}

class FlowermanganetWebs(MadaraWebs):
    """FlowerManga.net (S:madara/flowermanganet)"""
    def __init__(self):
        super().__init__(base_url='https://flowermangas.net', sf='flowermanganet')

CATALOG["FlowermanganetWebs"] = {"key": 'flowermanganet', "name": 'FlowerManga.net', "family": 'madara', "base_url": 'https://flowermangas.net'}

class HanamiheavenWebs(MadaraWebs):
    """Hanami Heaven (S:madara/hanamiheaven)"""
    def __init__(self):
        super().__init__(base_url='https://hanamiheaven.org', sf='hanamiheaven')

CATALOG["HanamiheavenWebs"] = {"key": 'hanamiheaven', "name": 'Hanami Heaven', "family": 'madara', "base_url": 'https://hanamiheaven.org'}

class HentaitecanetWebs(MadaraWebs):
    """Hentai Teca.net (S:madara/hentaitecanet)"""
    def __init__(self):
        super().__init__(base_url='https://hentaiteca.net', sf='hentaitecanet')

CATALOG["HentaitecanetWebs"] = {"key": 'hentaitecanet', "name": 'Hentai Teca.net', "family": 'madara', "base_url": 'https://hentaiteca.net'}

class HentaitecaWebs(MadaraWebs):
    """Hentai Teca (S:madara/hentaiteca)"""
    def __init__(self):
        super().__init__(base_url='https://hentaiteca.online', sf='hentaiteca')

CATALOG["HentaitecaWebs"] = {"key": 'hentaiteca', "name": 'Hentai Teca', "family": 'madara', "base_url": 'https://hentaiteca.online'}

class HotcabaretscanWebs(MadaraWebs):
    """Hot Cabaret Scan (S:madara/hotcabaretscan)"""
    def __init__(self):
        super().__init__(base_url='https://hotcabaretscan.com', sf='hotcabaretscan')

CATALOG["HotcabaretscanWebs"] = {"key": 'hotcabaretscan', "name": 'Hot Cabaret Scan', "family": 'madara', "base_url": 'https://hotcabaretscan.com'}

class InkapkWebs(MadaraWebs):
    """Inkapk (S:madara/inkapk)"""
    def __init__(self):
        super().__init__(base_url='https://inkapk.net', sf='inkapk')

CATALOG["InkapkWebs"] = {"key": 'inkapk', "name": 'Inkapk', "family": 'madara', "base_url": 'https://inkapk.net'}

class BorutoexplorerWebs(MadaraWebs):
    """Boruto Explorer (S:madara/borutoexplorer)"""
    def __init__(self):
        super().__init__(base_url='https://leitor.borutoexplorer.com.br', sf='borutoexplorer')

CATALOG["BorutoexplorerWebs"] = {"key": 'borutoexplorer', "name": 'Boruto Explorer', "family": 'madara', "base_url": 'https://leitor.borutoexplorer.com.br'}

class KamisamaexplorerWebs(MadaraWebs):
    """Kami Sama Explorer (S:madara/kamisamaexplorer)"""
    def __init__(self):
        super().__init__(base_url='https://leitor.kamisama.com.br', sf='kamisamaexplorer')

CATALOG["KamisamaexplorerWebs"] = {"key": 'kamisamaexplorer', "name": 'Kami Sama Explorer', "family": 'madara', "base_url": 'https://leitor.kamisama.com.br'}

class MangalivretoWebs(MadaraWebs):
    """Manga Livre.to (S:madara/mangalivreto)"""
    def __init__(self):
        super().__init__(base_url='https://mangalivre.to', sf='mangalivreto')

CATALOG["MangalivretoWebs"] = {"key": 'mangalivreto', "name": 'Manga Livre.to', "family": 'madara', "base_url": 'https://mangalivre.to'}

class MinitwoscanWebs(MadaraWebs):
    """MiniTwo Scan (S:madara/minitwoscan)"""
    def __init__(self):
        super().__init__(base_url='https://minitwoscan.com', sf='minitwoscan')

CATALOG["MinitwoscanWebs"] = {"key": 'minitwoscan', "name": 'MiniTwo Scan', "family": 'madara', "base_url": 'https://minitwoscan.com'}

class MrtenzusWebs(MadaraWebs):
    """MR Tenzus (S:madara/mrtenzus)"""
    def __init__(self):
        super().__init__(base_url='https://mrtenzus.com', sf='mrtenzus')

CATALOG["MrtenzusWebs"] = {"key": 'mrtenzus', "name": 'MR Tenzus', "family": 'madara', "base_url": 'https://mrtenzus.com'}

class NebulosascanWebs(MadaraWebs):
    """Nebulosa Scan (S:madara/nebulosascan)"""
    def __init__(self):
        super().__init__(base_url='https://nebulosascan.com', sf='nebulosascan')

CATALOG["NebulosascanWebs"] = {"key": 'nebulosascan', "name": 'Nebulosa Scan', "family": 'madara', "base_url": 'https://nebulosascan.com'}

class NinjascanWebs(MadaraWebs):
    """Ninja Scan (S:madara/ninjascan)"""
    def __init__(self):
        super().__init__(base_url='https://ninjacomics.xyz', sf='ninjascan')

CATALOG["NinjascanWebs"] = {"key": 'ninjascan', "name": 'Ninja Scan', "family": 'madara', "base_url": 'https://ninjacomics.xyz'}

class NocturnesummerWebs(MadaraWebs):
    """Nocturne Summer (S:madara/nocturnesummer)"""
    def __init__(self):
        super().__init__(base_url='https://nocfsb.com', sf='nocturnesummer')

CATALOG["NocturnesummerWebs"] = {"key": 'nocturnesummer', "name": 'Nocturne Summer', "family": 'madara', "base_url": 'https://nocfsb.com'}

class PortalyaoiWebs(MadaraWebs):
    """Portal Yaoi (S:madara/portalyaoi)"""
    def __init__(self):
        super().__init__(base_url='https://portalyaoi.com', sf='portalyaoi')

CATALOG["PortalyaoiWebs"] = {"key": 'portalyaoi', "name": 'Portal Yaoi', "family": 'madara', "base_url": 'https://portalyaoi.com'}

class PinkseaunicornWebs(MadaraWebs):
    """Pink Sea Unicorn (S:madara/pinkseaunicorn)"""
    def __init__(self):
        super().__init__(base_url='https://psunicorn.com', sf='pinkseaunicorn')

CATALOG["PinkseaunicornWebs"] = {"key": 'pinkseaunicorn', "name": 'Pink Sea Unicorn', "family": 'madara', "base_url": 'https://psunicorn.com'}

class HuntersscanWebs(MadaraWebs):
    """Hunters Scan (S:madara/huntersscan)"""
    def __init__(self):
        super().__init__(base_url='https://readhunters.xyz', sf='huntersscan')

CATALOG["HuntersscanWebs"] = {"key": 'huntersscan', "name": 'Hunters Scan', "family": 'madara', "base_url": 'https://readhunters.xyz'}

class FleurblancheWebs(MadaraWebs):
    """Fleur Blanche (S:madara/fleurblanche)"""
    def __init__(self):
        super().__init__(base_url='https://squadxfbs.com', sf='fleurblanche')

CATALOG["FleurblancheWebs"] = {"key": 'fleurblanche', "name": 'Fleur Blanche', "family": 'madara', "base_url": 'https://squadxfbs.com'}

class TankouhentaiWebs(MadaraWebs):
    """Tankou Hentai (S:madara/tankouhentai)"""
    def __init__(self):
        super().__init__(base_url='https://tankouhentai.com', sf='tankouhentai')

CATALOG["TankouhentaiWebs"] = {"key": 'tankouhentai', "name": 'Tankou Hentai', "family": 'madara', "base_url": 'https://tankouhentai.com'}

class TiamanhwaWebs(MadaraWebs):
    """Tia Manhwa (S:madara/tiamanhwa)"""
    def __init__(self):
        super().__init__(base_url='https://tiamanhwa.com', sf='tiamanhwa')

CATALOG["TiamanhwaWebs"] = {"key": 'tiamanhwa', "name": 'Tia Manhwa', "family": 'madara', "base_url": 'https://tiamanhwa.com'}

class LittletyrantWebs(MadaraWebs):
    """Little Tyrant (S:madara/littletyrant)"""
    def __init__(self):
        super().__init__(base_url='https://tiraninha.world', sf='littletyrant')

CATALOG["LittletyrantWebs"] = {"key": 'littletyrant', "name": 'Little Tyrant', "family": 'madara', "base_url": 'https://tiraninha.world'}

class YaoifanclubWebs(MadaraWebs):
    """Yaoi Fan Club (S:madara/yaoifanclub)"""
    def __init__(self):
        super().__init__(base_url='https://yaoifanclub.com', sf='yaoifanclub')

CATALOG["YaoifanclubWebs"] = {"key": 'yaoifanclub', "name": 'Yaoi Fan Club', "family": 'madara', "base_url": 'https://yaoifanclub.com'}

class YurionairWebs(MadaraWebs):
    """Yuri on Air (S:madara/yurionair)"""
    def __init__(self):
        super().__init__(base_url='https://yurionair.top', sf='yurionair')

CATALOG["YurionairWebs"] = {"key": 'yurionair', "name": 'Yuri on Air', "family": 'madara', "base_url": 'https://yurionair.top'}

class KlikmangaWebs(MadaraWebs):
    """KlikManga (S:madara/klikmanga)"""
    def __init__(self):
        super().__init__(base_url='https://klikmanga.org', sf='klikmanga')

CATALOG["KlikmangaWebs"] = {"key": 'klikmanga', "name": 'KlikManga', "family": 'madara', "base_url": 'https://klikmanga.org'}

class OtascansWebs(MadaraWebs):
    """Ota Scans (S:madara/otascans)"""
    def __init__(self):
        super().__init__(base_url='https://yurilab.top', sf='otascans')

CATALOG["OtascansWebs"] = {"key": 'otascans', "name": 'Ota Scans', "family": 'madara', "base_url": 'https://yurilab.top'}

class TsundokutraducoesWebs(MangaThemesiaWebs):
    """Tsundoku Traduções (S:mangathemesia/tsundokutraducoes)"""
    def __init__(self):
        super().__init__(base_url='https://tsundoku.com.br', sf='tsundokutraducoes')

CATALOG["TsundokutraducoesWebs"] = {"key": 'tsundokutraducoes', "name": 'Tsundoku Traduções', "family": 'mangathemesia', "base_url": 'https://tsundoku.com.br'}

class NgomikWebs(MangaThemesiaWebs):
    """Ngomik (S:mangathemesia/ngomik)"""
    def __init__(self):
        super().__init__(base_url='https://02.ngomik.cc', sf='ngomik')

CATALOG["NgomikWebs"] = {"key": 'ngomik', "name": 'Ngomik', "family": 'mangathemesia', "base_url": 'https://02.ngomik.cc'}

class AstralscansWebs(MangaThemesiaWebs):
    """Astral Scans (S:mangathemesia/astralscans)"""
    def __init__(self):
        super().__init__(base_url='https://astralscans.site', sf='astralscans')

CATALOG["AstralscansWebs"] = {"key": 'astralscans', "name": 'Astral Scans', "family": 'mangathemesia', "base_url": 'https://astralscans.site'}

class DojingnetWebs(MangaThemesiaWebs):
    """Dojing.net (S:mangathemesia/dojingnet)"""
    def __init__(self):
        super().__init__(base_url='https://dojing.net', sf='dojingnet')

CATALOG["DojingnetWebs"] = {"key": 'dojingnet', "name": 'Dojing.net', "family": 'mangathemesia', "base_url": 'https://dojing.net'}

class KanzeninWebs(MangaThemesiaWebs):
    """Kanzenin (S:mangathemesia/kanzenin)"""
    def __init__(self):
        super().__init__(base_url='https://kanzenin.info', sf='kanzenin')

CATALOG["KanzeninWebs"] = {"key": 'kanzenin', "name": 'Kanzenin', "family": 'mangathemesia', "base_url": 'https://kanzenin.info'}

class KombatchWebs(MangaThemesiaWebs):
    """Kombatch (S:mangathemesia/kombatch)"""
    def __init__(self):
        super().__init__(base_url='https://kombatch.cc', sf='kombatch')

CATALOG["KombatchWebs"] = {"key": 'kombatch', "name": 'Kombatch', "family": 'mangathemesia', "base_url": 'https://kombatch.cc'}

class KomikdewasaartWebs(MangaThemesiaWebs):
    """Komik Dewasa Art (S:mangathemesia/komikdewasaart)"""
    def __init__(self):
        super().__init__(base_url='https://komikdewasa.art', sf='komikdewasaart')

CATALOG["KomikdewasaartWebs"] = {"key": 'komikdewasaart', "name": 'Komik Dewasa Art', "family": 'mangathemesia', "base_url": 'https://komikdewasa.art'}

class KomikdewasakWebs(MangaThemesiaWebs):
    """Komik Dewasak (S:mangathemesia/komikdewasak)"""
    def __init__(self):
        super().__init__(base_url='https://komikdewasa.mom', sf='komikdewasak')

CATALOG["KomikdewasakWebs"] = {"key": 'komikdewasak', "name": 'Komik Dewasak', "family": 'mangathemesia', "base_url": 'https://komikdewasa.mom'}

class KomikindoWebs(MangaThemesiaWebs):
    """Komikindo (S:mangathemesia/komikindo)"""
    def __init__(self):
        super().__init__(base_url='https://komikindo.click', sf='komikindo')

CATALOG["KomikindoWebs"] = {"key": 'komikindo', "name": 'Komikindo', "family": 'mangathemesia', "base_url": 'https://komikindo.click'}

class KomikmuWebs(MangaThemesiaWebs):
    """Komikmu (S:mangathemesia/komikmu)"""
    def __init__(self):
        super().__init__(base_url='https://komikmu.top', sf='komikmu')

CATALOG["KomikmuWebs"] = {"key": 'komikmu', "name": 'Komikmu', "family": 'mangathemesia', "base_url": 'https://komikmu.top'}

class KomikstationWebs(MangaThemesiaWebs):
    """Komik Station (S:mangathemesia/komikstation)"""
    def __init__(self):
        super().__init__(base_url='https://komikstation.org', sf='komikstation')

CATALOG["KomikstationWebs"] = {"key": 'komikstation', "name": 'Komik Station', "family": 'mangathemesia', "base_url": 'https://komikstation.org'}

class KomiktapWebs(MangaThemesiaWebs):
    """Komiktap (S:mangathemesia/komiktap)"""
    def __init__(self):
        super().__init__(base_url='https://komiktap.info', sf='komiktap')

CATALOG["KomiktapWebs"] = {"key": 'komiktap', "name": 'Komiktap', "family": 'mangathemesia', "base_url": 'https://komiktap.info'}

class KumapoiWebs(MangaThemesiaWebs):
    """KumaPoi (S:mangathemesia/kumapoi)"""
    def __init__(self):
        super().__init__(base_url='https://kumapoi.info', sf='kumapoi')

CATALOG["KumapoiWebs"] = {"key": 'kumapoi', "name": 'KumaPoi', "family": 'mangathemesia', "base_url": 'https://kumapoi.info'}

class KuromangaWebs(MangaThemesiaWebs):
    """Kuro Manga (S:mangathemesia/kuromanga)"""
    def __init__(self):
        super().__init__(base_url='https://kuromanga.id', sf='kuromanga')

CATALOG["KuromangaWebs"] = {"key": 'kuromanga', "name": 'Kuro Manga', "family": 'mangathemesia', "base_url": 'https://kuromanga.id'}

class MangacanWebs(MangaThemesiaWebs):
    """Manga Can (S:mangathemesia/mangacan)"""
    def __init__(self):
        super().__init__(base_url='https://mangacanblog.com', sf='mangacan')

CATALOG["MangacanWebs"] = {"key": 'mangacan', "name": 'Manga Can', "family": 'mangathemesia', "base_url": 'https://mangacanblog.com'}

class MangasusuWebs(MangaThemesiaWebs):
    """Mangasusu (S:mangathemesia/mangasusu)"""
    def __init__(self):
        super().__init__(base_url='https://mangasusuku.com', sf='mangasusu')

CATALOG["MangasusuWebs"] = {"key": 'mangasusu', "name": 'Mangasusu', "family": 'mangathemesia', "base_url": 'https://mangasusuku.com'}

class MihentaiWebs(MangaThemesiaWebs):
    """Mihentai (S:mangathemesia/mihentai)"""
    def __init__(self):
        super().__init__(base_url='https://mihentai.net', sf='mihentai')

CATALOG["MihentaiWebs"] = {"key": 'mihentai', "name": 'Mihentai', "family": 'mangathemesia', "base_url": 'https://mihentai.net'}

class NoromaxWebs(MangaThemesiaWebs):
    """Noromax (S:mangathemesia/noromax)"""
    def __init__(self):
        super().__init__(base_url='https://noromax02.my.id', sf='noromax')

CATALOG["NoromaxWebs"] = {"key": 'noromax', "name": 'Noromax', "family": 'mangathemesia', "base_url": 'https://noromax02.my.id'}

class RosyscansWebs(MangaThemesiaWebs):
    """Rosyscans (S:mangathemesia/rosyscans)"""
    def __init__(self):
        super().__init__(base_url='https://rosyscans.com', sf='rosyscans')

CATALOG["RosyscansWebs"] = {"key": 'rosyscans', "name": 'Rosyscans', "family": 'mangathemesia', "base_url": 'https://rosyscans.com'}

class SasangeyouWebs(MangaThemesiaWebs):
    """Sasangeyou (S:mangathemesia/sasangeyou)"""
    def __init__(self):
        super().__init__(base_url='https://sasangeyou.net', sf='sasangeyou')

CATALOG["SasangeyouWebs"] = {"key": 'sasangeyou', "name": 'Sasangeyou', "family": 'mangathemesia', "base_url": 'https://sasangeyou.net'}

class ManhwalandbabyWebs(MangaThemesiaWebs):
    """ManhwaLand.baby (S:mangathemesia/manhwalandbaby)"""
    def __init__(self):
        super().__init__(base_url='https://www.manhwaland.baby', sf='manhwalandbaby')

CATALOG["ManhwalandbabyWebs"] = {"key": 'manhwalandbaby', "name": 'ManhwaLand.baby', "family": 'mangathemesia', "base_url": 'https://www.manhwaland.baby'}

class Manhwaonline2Webs(YiimangaWebs):
    """ManhwaOnline (S:yiimanga/manhwaonline2)"""
    def __init__(self):
        super().__init__(base_url='https://manhwaonline.org', sf='manhwaonline2')

CATALOG["Manhwaonline2Webs"] = {"key": 'manhwaonline2', "name": 'ManhwaOnline', "family": 'yiimanga', "base_url": 'https://manhwaonline.org'}

class Yaoiscan2Webs(YiimangaWebs):
    """YaoiScan (S:yiimanga/yaoiscan2)"""
    def __init__(self):
        super().__init__(base_url='https://yaoiscan.me', sf='yaoiscan2')

CATALOG["Yaoiscan2Webs"] = {"key": 'yaoiscan2', "name": 'YaoiScan', "family": 'yiimanga', "base_url": 'https://yaoiscan.me'}

