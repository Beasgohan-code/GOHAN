# ✦ Auto-Anime-Bot ✦

A fresh, rich-UI Telegram bot that **searches anime & manhua, downloads new episodes, encodes every file in 5 qualities, and auto-uploads to your channel** — built on **wzgram + richgram** (Bot API 10.x rich messages and styled buttons).

> Search anime from 5 live providers → pick an episode → tap a quality → the bot downloads, encodes **480p / 720p / 1080p / 1080p HEVC • HDRip / 4K**, makes a thumbnail, uploads, and posts a beautiful episode card with quality buttons. Plus a manhua engine (45 live sources, PDF/CBZ), 12 tube sites, 14 poster styles, a multi-engine download layer, an automatic RSS tracker, and a mock end-to-end test mode that needs no bot token.
>
> **Pass 2 update:** dead sources were removed, new sources were added (Anikoto, AnimeSalt, HentaiFox, AllPornComic), features were ported from all three reference bots, and the repo is now Ruff-clean with pytest + selfcheck green. See [Pass 2](#-pass-2--source-health-reference-features-test-mode).
>
> **Pass 5 update:** a download **engine layer** (yt-dlp, aria2 RPC, aria2 CLI, curl_cffi, HTTP range-resume, FFmpeg HLS) with fallback order, per-engine health stats and the admin `/engines` view; revived sources (FlameComics, VortexScans, AniWave); **28 new manga sites** from the site catalog; and one merged `LICENSES/NOTICE` file. See [Pass 5](#-pass-5--download-engines-revived-sources-more-sites).
>
> **Pass 3 update:** new **video-tube source kind** (search → video page → stream URL → yt-dlp → same 5-quality encode → upload → caption with quality buttons), 12 live tube sites, generic yt-dlp fallback, and re-tested disabled anime/manga sources (AnimeGG, ManhwaTop, Pornhwaz re-enabled). See [Pass 3](#-pass-3--video-tube-path-re-tested-sources).

---

## ✨ Features

### 🎬 Anime (multi-source engine)
- **5 health-checked providers**: **Hianime**, **Anikoto**, **AnimeSalt**, **AnimeGG** and **AniWave** (search → episodes → stream resolve all pass live).
- Other providers (AllAnime, AniWorld, AnimeWorld India, Zangetsu, GogoAnime, TokyoInsider, AnimePahe) stay on disk in `anime_sources/` but are **disabled**: pass-5 live checks found dead domains, Cloudflare walls, 0 results, or no playable streams (AllAnime needs a signed `aaReq` token). Consumet / Aniwatch-API servers remain optional via env.
- Search one source or **all sources at once**, episode lists, dub fallback, cross-source recovery, subtitle embedding, AniSkip OP/ED chapters.
- Quality picker with **5 encodes** or **“All 5 Qualities”** in one job.
- Live progress panels for download → encode → upload.

### 🎞️ 5-quality FFmpeg encoder
| Quality | Video | Audio | Container | Notes |
|---|---|---|---|---|
| **480p** | H.264, 480p, CRF 28 | AAC 96k | MP4 | light, fast download |
| **720p** | H.264, 720p, CRF 25 | AAC 128k | MP4 | balanced HD |
| **1080p** | H.264, 1080p, CRF 22 | AAC 160k | MP4 | Full HD |
| **1080p HEVC • HDRip** | H.265, 1080p, CRF 27 | AAC 128k | MKV | small size |
| **4K** | H.264, 2160p, CRF 24 | AAC 192k | MP4 | Ultra HD |

- Never upscales: `scale=-2:'min(ih,H)'` keeps the source if it is smaller.
- Tunable with `QUALITIES`, `CRF_OFFSET`, `FFMPEG_PRESET`, `FFMPEG_THREADS`.
- Auto 1280×720 thumbnail (frame + brand pill + episode badge + title).

### 🖼️ Episode card + templates
- Default **`variant`** caption (title, season, episode, quality, audio, size, rating/genres, synopsis quote, brand) and **`classic`** mode with your original layout:

```text
{TITLE}
──────────────────────
➥ Season: {S}
➤ Episode: {E}
➥ Quality: {QUALITY}
──────────────────────
"{SYNOPSIS}"
```

- Quality buttons under the card (`📥 480p`, `📥 720p`, …) send that file to the user's private chat using a persistent **file store** (`files` table).
- Files go to `BACKUP_CHANNEL` (or `MAIN_CHANNEL` / PM), the card is posted to `MAIN_CHANNEL` **and** edited into the user's progress message.
- **Channel deep links:** when `BOT_USERNAME` is set, channel quality buttons are `t.me/<bot>?start=dl_<token>` links; `/start dl_<token>` looks up the stored file and copies it to the user.
- **OG upload + samples:** `OG_UPLOAD=true` adds an Original file + button; `SS_UPLOAD=true` posts a sample clip + screenshots + MediaInfo to `CLOUD_CHANNEL` and adds a “📺 Sample & Screenshots” button. `ENCODE=false` uploads the source without re-encoding; `LOG_ON_MAIN=true` mirrors the upload log to the main channel.

### 📚 Manhua / manga (site scrapers + catalog)
- **45 live sources** (30 general + 15 adult) loaded through one registry + the `compat` layer: 10 original general sources, 2 revived (flamecomics, vortexscans), 28 from the pass-5 site catalog (zazamanga, athreascans, richtoscan, manhwabuddy, arenascan, lagoonscans, lectovela, genztoons, mangataro, roliascan, toongod, manhwaclub, komikindo, komikstation, komikmu, komikmanga-family ..., hotcabaretscan, mangalivreto, yurionair, ngomik, noromax, rosyscans ...), plus adult imhentai, asmhentai, hentaifox, allporncomic, pornhwaz and the adult catalog sites.
- Unregistered scrapers and catalog classes stay on disk in `sources/scrapers/`; only live healthcheck winners are registered.
- `python scripts/healthcheck.py` re-tests every source live: search → series/chapters → page list → first image download.
- Parallel search with per-source timeouts, chapter picker, direct `/dl <source> <url|slug> [chapter]`.
- Builds **PDF or CBZ** (`/format pdf|cbz`), with live page progress.
- Adult sources are hidden unless `MANGA_ADULT_SOURCES=true`.

### 🔞 Video-tube path (pass 3)
- New source kind next to manga (image pages) and anime (provider streams), with its own registry (`tube_sources/`).
- Flow: `/tube <name>` (or the “🔞 Hentai Tube” home button) → search all tube sites → pick a video → quality picker → `Job(kind="tube")` → site scraper resolves the video page to a stream URL (mp4 / HLS m3u8) → yt-dlp download → the same **5-quality FFmpeg encode → upload → caption + quality buttons** flow as anime.
- **12 live tube sources**: hentaicity, hentaiocean, hentaicheeks, hentaihavenli, hentaish, henvids, hentaicab, hentaigasm, hmvmania, myhentaimovie, onlyhentaistuff, hentaiplay.
- **Generic yt-dlp fallback**: any URL without a site scraper (`/tube <url>`) uses yt-dlp's generic extractor (`generic:impersonate=chrome`), then scans page media and embed iframes. Direct mp4 / m3u8 URLs work with no scraper at all.
- yt-dlp is a dependency (`yt-dlp>=2025.1.1`); `TUBE_ENABLED=1` by default; `/sources` lists the tube registry too.

### 🎨 Poster maker
- All **14 poster styles** on live AniList data (1920×1080 / 1280×720).
- `/poster <name>` → pick anime → ◀ ▶ style switcher, 🖼 next art, 📁 full-quality PNG.
- `/styles` previews every style with a sample anime.
- Channel branding (`BRAND_NAME`), custom button text, fanart.tv character art (optional keys), fonts auto-download at startup.

### 📡 Auto-upload tracker
- Polls RSS feeds (SubsPlease by default) every `TRACKER_INTERVAL` seconds.
- `/track <title>` to follow shows, or `TRACK_ALL=true` to grab every new item.
- Dedup database, torrent download via **aria2c**, 5-quality encode, thumbnail, channel post, log channel.
- `/manage` admin panel: auto-upload on/off, track-all, auto-delete timer, default quality, Encode / OG upload / Samples / Log-on-main toggles, “check feeds now”, `/getlog`.
- `RSS_FEEDS_EXTRA` adds more feeds (1080 / 720 / sd variants); `SET_INTERVAL` is accepted as an alias of `TRACKER_INTERVAL`.
- **Daily scheduler (AutoAnimeBot):** `SEND_SCHEDULE=true` posts the day's schedule card to `MAIN_CHANNEL` at 00:30 IST (pinned); `RESTART_EVERDAY=true` restarts the bot at 02:01 IST. Both are skipped in `TEST_MODE`.

### 💎 Rich UI & extras
- Home / help / search / sources / schedule / stats / settings cards rendered through **richgram** (native `<h2>`, tables, `<details>`, `<footer>`, `<hr/>`) with automatic classic-HTML fallback.
- Styled inline buttons (`primary`, `success`, `danger`, `link`) from **wzgram**.
- Force-subscribe gate, ban/unban, admin list, broadcast, user counts, `/stats`, `/ping`, `/restart`, auto-delete PM cards.
- Schedule (`/ongoing`, `/schedule`) from AniList airing data in IST.
- SQLite storage — **no external database needed**.
- Health-check server on `PORT` returning JSON (`/` and any path).
- `scripts/selfcheck.py` — 32 offline checks + optional real 5-quality encode and live poster render.
- `autoanime/testing/mock_client.py` — in-memory Telegram client: run the full flow (search → source video → 5 encodes → upload → caption + quality buttons → callback / deep link → file delivered) without API_ID / API_HASH / BOT_TOKEN via `python scripts/e2e_test.py` or `TEST_MODE=1 python bot.py`.
- `autoanime/utils/watermark.py` — invisible LSB poster watermark (`embed` / `verify`).
- Ruff config (`ruff.toml`, vendored/legacy scrapers excluded) and `pytest` suite in `tests/`.

---

## 🩺 Pass 2 — source health, reference features, test mode

### Source health (live check, `python scripts/healthcheck.py`)

| Result | Manga / manhua sources | What changed |
|---|---|---|
| **Kept (9)** | demonicscans, kingofshojo, mangadass, mangadistrict, manhadna, mangakatana, mangaread, manhuaplus, mgeko | search → chapters → pages → image download all pass |
| **Fixed (5)** | imhentai, asmhentai, **hentaifox** (new), **allporncomic** (new), mangadass/mangadistrict/mangaread (shared Madara reader) | `sources/base/scraper.py` now uses curl_cffi Chrome impersonation first (Cloudflare/TLS), fixed asmhentai search slicing + full-page URLs, new hentaifox scraper (search → gallery → `.webp` pages), rewrote allporncomic for the current `/porncomic/` layout, Madara chapter-link + reader fallbacks |
| **Added (3)** | hentaifox, allporncomic, plus anime providers anikoto + animesalt | new scrapers + provider clients |
| **Removed (56)** | comick, flamecomics, weebcentral, manhwaclan, asurascans, templetoons, kaliscans, likemanga, mangapark, mangacloud, mangakakalotgg, mangabuddy, lunatoons, manhuaus, mangaball, allmanga, taadd, manhuatop, hivetoons, manhuapluscom, vortexscans, resetscans, nhentai, thunderscans, mangaparkalt, toonily, hentai2read, mangafire, natomanga, mangahere, firstkiss, webtoonxyz, manhuascan, omegascans, rizzfables, luminousscans, nightscans, hiperdex, manhwa18, manhwahub, manhwa18net, hotcomics, manhwaread, manhwahentai, manhwabuddy, hentalk, mangator, doujins, atsumaru, manhwatop, aquareader, batoto, manga18fx, mangamob, manhuafast, manhwasusu | sites return 403/Cloudflare, DNS-dead, 0 search results, or (atsumaru/manhwatop) page images 410/521; files stay in `sources/scrapers/` but are no longer registered |

| Anime provider | Result | Evidence |
|---|---|---|
| hianime | **Kept** | search 4, episodes 12, stream resolves (`hls.dramahot.top`) |
| anikoto | **Added** | search 8, episodes 12, stream resolves |
| animesalt | **Added** | search 22, episodes 1, stream resolves |
| allanime, aniwave | Removed from active list | search + episodes work, resolve returns 0 playable streams |
| animegg, aniworld, animeworldind, zangetsu, gogo, tokyoinsider, animepahe | Removed from active list | 0 search results / 403 / Cloudflare / DNS-dead |

### Adult list from the request
- **Working manga-style adult sources kept/added:** AsmHentai, HentaiFox (covers HentaiFox.tv family), ImHentai, AllPornComic — all pass search → pages → image download.
- **Probed live:** ~30 domains answered HTTP 200 (AnimeID Hentai, Hanime.red, Haho, Hentai.sh, Hentai.tv, HentaiCity, HentaiHaven, HentaiKing, HentaiPlay, Hentaverse, HenVids, HMVmania, hstream, MyHentaimovie, OnlyHentaiStuff, WatchHentai, Zhentube, …); many others are DNS-dead (HanimeHentai, Hentai.cc, HentaiBar, HentaiDB, HentaiPron.li, HentaiSteam, Oppi.stream) or Cloudflare-blocked (Muchohentai).
- **Not added:** the live remainder are **video-tube sites** (m3u8/mp4 players with per-site embed chains) — they do not fit the image-page → PDF/CBZ pipeline and were left out rather than shipped broken. This needs a separate video downloader pass.

### Feature parity notes
| Feature group | Ported in pass 2 |
|---|---|
| **Upload extras** | `OG_UPLOAD`, `ENCODE`, `SS_UPLOAD` (sample clip + screenshots + MediaInfo to `CLOUD_CHANNEL`), `LOG_ON_MAIN`, `SEND_SCHEDULE` (00:30 IST pinned schedule post), `RESTART_EVERDAY` (02:01 IST restart), `PROGRESS_BAR`, `OWNER`, `CRF`, `SESSION`, `MONGO_SRV/MONGO_NAME` names, RSS extra feeds, `/getlog`, admin-panel toggles |
| **Anime clients + deep links** | Anikoto + AnimeSalt clients, `/start dl_<token>` deep-link delivery, channel quality buttons as `t.me` deep links, `/add_admin` + `/rm_admin` aliases |
| **Poster extras** | 14 poster styles/fonts/buttons; invisible LSB watermark module (`autoanime/utils/watermark.py`, CLI `embed` / `verify`) |


### Test mode (no bot token)
```bash
python scripts/e2e_test.py        # full mock flow, prints PASS/FAIL per step
TEST_MODE=1 python bot.py         # same script, launched by the bot entry point
python scripts/healthcheck.py     # live manga source table
python scripts/healthcheck.py --anime
python -m pytest -q               # unit tests (mock client, deep links, watermark, scheduler, sources)
ruff check .                      # lint
```
The e2e run checks: live Hianime search → episodes → stream resolve; a short generated clip stands in for the network download; **5 real FFmpeg encodes** → thumbnail → upload to the mock store channel → channel caption with 5 quality deep-link buttons + OG + sample button → PM card with 5 callback buttons → pressing a quality button copies the stored file to the user → `/start dl_<token>` delivers the file. Result in this environment: **14/14 checks passed**.

### Still needs a real bot token to confirm
- Real Telegram uploads (2 GB split, video streaming attributes, thumbnails), channel posting/pinning, force-subscribe checks, `copy_message` delivery to real users, `/broadcast`, and `RESTART_EVERDAY` actually restarting.
- `SEND_SCHEDULE` needs live AniList access on the host; `SS_UPLOAD` was checked only against the mock channel.
- A real user session (`SESSION`) is not used yet; admin URL features that need a user session were not ported.

---

## 🔞 Pass 3 — video-tube path, re-tested sources

### Tube sites — kept (12, live search → resolve → yt-dlp sample download)

| Tube source | Domain | Stream | Note |
|---|---|---|---|
| `hentaicity` | www.hentaicity.com | HLS master (`hls.hentaicity.com`) | falls back to `mobile.mp4` |
| `hentaiocean` | hentaiocean.com | direct mp4 (`w2.hentaiocean.com/download/...`) | reads `jsondata.mirrors` |
| `hentaicheeks` | hentaicheeks.com | direct mp4 (HentaiOcean) | embeds HentaiOcean; search runs on the ocean index |
| `hentaihavenli` | hentaihaven.li | direct mp4 (HentaiOcean) | series search → watch page embeds HentaiOcean |
| `hentaish` | hentai.sh | HLS (`edge1.hentai.sh/.../master.m3u8`) | `/browse?q=` search |
| `henvids` | henvids.com | HLS (`cdn.henvids.com/.../playlist.m3u8`) | `/search?q=` |
| `hentaicab` | hentaicab.com | HLS (`frontseat.hentaicab.com/...m3u8`) | `/?s=` search |
| `hentaigasm` | hentaigasm.com | direct mp4 (`hgasm2.com/...mp4`) | `/?s=` search |
| `hmvmania` | hmvmania.com | direct mp4 (`wp-content/uploads/...mp4`) | `/?s=` search |
| `myhentaimovie` | myhentaimovie.com | direct mp4 (`upload/videos/...mp4`) | `/search?keyword=` |
| `onlyhentaistuff` | www.onlyhentaistuff.com | direct mp4 (`get_file/...`) | picks 720p/1080p, skips preview + GIF decoys |
| `hentaiplay` | hentaiplay.net | direct mp4 (`hentaiplanet.info/...mp4`) | `/?s=` search |

Live check: `python scripts/healthcheck.py --tube` → **12/12 KEEP** (search hits, resolved stream, yt-dlp sample bytes downloaded).

### Tube sites — dead / mapped / removed

| Requested domain | Result | Reason / mapping |
|---|---|---|
| Oppi.stream | **Mapped → oppai.stream**, removed | domain is `oppai.stream` (live); player is a JS/canvas player with no extractable stream URL |
| HentaiHaven (.li) | **Kept → `hentaihavenli`** | live, resolves via HentaiOcean embed |
| HentaiHaven (.co) | Removed | live, but embeds nhplayer.com (proof-of-work + fingerprint anti-bot player) |
| HentaiHaven (.com, .xxx) | Removed | live, custom Next.js player, no direct stream / auth-less API |
| Hanime.red, Hentai.tv, AnimeIDHentai, HentaiKing, HentaiFox.tv, UncensoredHentai | Removed | live, but all use nhplayer.com's proof-of-work + browser-fingerprint player (SHA-256 challenge + DOM challenge) |
| Hentai.cc | Removed | dead; hentaicc.com is an unrelated Chinese site |
| HentaiDB | Removed | dead; hentaidb.net / .org serve a parked 47-byte page |
| HentaiMoon | Removed | parked domain (no site) |
| Hentai.ht | Removed | parked landing page, no catalog |
| HanimeHentai | Removed | DNS-dead (.com / .net / .org) |
| HentaiBar | Removed | DNS-dead (.com / .net / .org) |
| HentaiPron.li | Removed | DNS-dead |
| HentaiSteam | Removed | DNS-dead (.com / .net / .org) |
| Hentalia | Removed | timeout / DNS-dead |
| Muchohentai | Removed | Cloudflare 403 challenge (curl_cffi + yt-dlp impersonate) |
| WatchHentai | Removed | dooplayer theme; stream needs nonce-protected `admin-ajax` API |
| UnderHentai | Removed | live, but no stream/media in page (custom player) |
| Zhentube | Removed | live, embeds javbest.cc obfuscated player (no direct source) |
| Hentaverse | Removed | live, page exposes preview.mp4 only; playback uses its API/login |
| hstream | Removed | Livewire JS player, no direct stream / API |

### Re-tested disabled sources (curl_cffi + alternate domains)

**Manga**

| Source | Result | Detail |
|---|---|---|
| `pornhwaz` (adult) | **Fixed / re-enabled** | search → 14 chapters → 14 pages → 621 KB page image |
| `manhwatop` | **Fixed / re-enabled** | search 6, 26 chapters, page images download (healthcheck now tries several chapters) |
| `atsumaru` | Removed | search 8, 140 chapters, but page CDN returns HTTP 410 (`atsu.moe` pages blocked/expired) |
| `flamecomics` | Removed | search 2, series returns 0 chapters (chapter parser broken) |
| Other 50 disabled scrapers | Removed | search returns 0 results or errors (markup drift / Cloudflare / DNS); stayed unregistered on disk |

**Anime**

| Provider | Result | Detail |
|---|---|---|
| `animegg` | **Fixed / re-enabled** | www.animegg.org: search 10, episodes 12, streams 4 — now in the active list (`ANIME_SEARCH_TIMEOUT` raised to 30s for its slow first query) |
| `gogo` | Removed | anitaku.pe serves a blank page; mapped to current domain `anitaku.io` (live) but its search page serves the static home page → 0 results |
| `aniworld` | Removed | aniworld.to / .cc live (200), but `/search?q=` and `/suche?q=` return no results (JS/POST search) |
| `tokyoinsider` | Removed | home answers via curl_cffi, but `/anime/list` and series pages hit Cloudflare 403 challenge |
| `animepahe` | Removed | animepahe.ru redirects to animepahe.su (blank 1.5 KB shell); .pw / .com / .org Cloudflare 403 |
| `zangetsu` | Removed | zangetsu.cc / .io / .to DNS-dead; .xyz / .net connect / TLS errors |
| `animeworldind` | Removed | anime-world.in timeout; animeworldindia.com parked (114 bytes); animeworld.in for sale |
| `allanime` | Removed | API returns “no playable links” for every episode; allanime.day redirect loop; allmanga.to timeout; allanime.to parked |
| `aniwave` | Removed | aniwave.to timeout; .se cert error; .nz DNS-dead; .vc parked; provider resolves 0 supported servers |

### Pass 3 test results

- `python scripts/selfcheck.py --encode`: **44/44 checks** (adds yt-dlp import, tube registry 12/12, tube parsers, generic fallback, tube command/job, tube keyboards + the 5-quality real encode).
- `python scripts/e2e_test.py`: **20/20 checks** — adds live tube search → resolve, a full `Job(kind="tube")` run through the mock client (download stand-in → 5 real encodes → upload → channel caption with 5 quality deep links → PM quality callbacks) and the tube handler flow (result → quality picker → queued job).
- `python scripts/healthcheck.py --tube`: **12/12 tube sources KEEP**; `--anime`: **4/4 KEEP** (AnimeGG included); manga: **15/15** after re-enabling ManhwaTop and Pornhwaz.
- `pytest -q`: **38 passed**; `ruff check .`: **All checks passed**.

---

## 🔄 Pass 4 — full reference parity, polish, channels

Pass 4 closes the gaps left by pass 2. New in this pass:

- **Mapped channels** — `/setmap <channel> <anime name>`, `/maplist`, `/unmap`.
  Episodes of a mapped anime upload to its channel with quality deep-link
  buttons. The main channel card shows a **📥 Download** button that opens the
  mapped channel. `/manage` → **Mapping mode** switches between *batch* (main
  channel = Download button) and *single* (main channel keeps quality buttons).
- **User session** — `SESSION` (Telethon string session) unlocks `/makechannel
  <anime>` (create a channel, promote the bot, export an invite link, map the
  anime) and `SEPARATE_CHANNEL_UPLOAD` (auto channel per anime + user-session
  uploads up to 4 GB). Without `SESSION` the bot says exactly what to set, logs
  a warning, and falls back to the normal main-channel upload.
- **Favorites** — ❤/🤍 button on every episode list, `/favorites` with paging,
  tap a favorite to open its episodes again.
- **Batch ranges** — **🔢 Range** on episode lists and chapter lists accepts
  `1-12`, `5-`, `7` or `all` (cap: `MAX_RANGE_EPISODES`, default 100). Anime
  ranges get a quality toggle picker (✅ marks) and queue one job per episode;
  manga ranges queue one job per chapter.
- **±100 pagination everywhere** — anime results, episode lists, manga results,
  manga chapters and tube results use 10 items per page with `⏪ -100` /
  `+100 ⏩` jumps (10 pages), plus Prev / Next.
- **Force-sub admin UI** — `/fsub` (or 📡 Force-Sub in `/manage`): add, remove,
  switch a channel between *join channel* and *join-request* mode, set an invite
  link. `/fsubadd`, `/fsubdel`, `/fsubapprove`. Checks run across every channel
  (`FORCESUB_CHANNEL` still works as a legacy fallback). In join-request mode a
  pending request counts as joined; the "✅ I Joined" button records it, and a
  join-request handler is registered when the client library supports it.
- **Poster channels** — `/addchnl <channel>` (bot + user must be admins),
  `/mychnls`, `/removechnl`, `/brand <text>` (or 🎨 Brand on a poster).
  **📣 Post to Channel** on every poster: pick a channel → send caption/text →
  send buttons (`Text - link`, rows split with `|`) → preview → post. The
  user's brand text is drawn on their posters.
- **Polish** — buttons get an automatic colour when no style is given (danger:
  cancel/back/remove, success: download/add/start, else primary); richer
  `/stats` (disk, DB size, queue/active, admins, session, mappings); rotating
  `AutoAnimeBot.log` in `DATA_DIR` + `/getlog` (sends the file, or the tail when
  big); broadcast supports media copy and `/cancel`; `/getlog` + log file from
  the manage card; `ALLOWED_USERS` enforced in both gates; tube progress/card
  labels say **Video** instead of Episode; double callback answers removed;
  `/sources` respects `MANGA_ADULT_SOURCES`.
- **Fixes / reliability** — manga job now really fetches the AniList synopsis
  (it was cleared before); tracker feed fetch (2 tries), episode-list fetch
  (2 tries) and job download acquisition (1 retry with progress note) retry;
  malformed feeds are logged; mapped-channel and session failures log clear
  warnings instead of crashing a job.

### Parity checklist — AutoAnimeBot (kaif-00z/AutoAnimeBot)

| Feature | Status | Notes |
|---|---|---|
| RSS auto-upload tracker (feeds, tracked titles, track-all) | Done | `services/tracker.py`; feed fetch retries and logs malformed feeds |
| Quality set + FFmpeg encode (5 profiles) | Done | 480p / 720p / 1080p / 1080p HEVC / 4K |
| Original file upload toggle (OG) | Done | `/manage` toggle + Original button |
| Button file store + deep links | Done | quality buttons in PM and `t.me/...?start=dl_` links in channels |
| Main / backup / log channels, log-on-main | Done | env + `/manage` |
| Samples & screenshots bundle | Done | `SS_UPLOAD` + `CLOUD_CHANNEL` |
| Separate anime channel + user-session upload | Done | pass 4: `/makechannel`, `SEPARATE_CHANNEL_UPLOAD`, graceful without `SESSION` |
| Force-sub channel | Done | pass 4: DB multi-channel + admin UI + request mode |
| Mapped channels (series → channel) | Done | pass 4: `/setmap`, `/maplist`, `/unmap`, main Download button |
| Favorites | Done | pass 4 |
| Batch range download (`1-12`, `all`) | Done | pass 4 |
| ±100 pagination | Done | pass 4 everywhere |
| Auto-delete PM card | Done | `/autodel`, `AUTO_DELETE_SECS` |
| Auto-restart every day | Done | scheduler |
| Broadcast | Done | text or media copy, `/cancel` stops it |
| Admin log file + `/getlog` | Done | pass 4: rotating `AutoAnimeBot.log`, sent as document/tail |
| Admin panel toggles, stats, admins, ban/unban | Done | `/manage`, `/stats`, `/addadmin`, `/rmadmin`, `/ban`, `/unban` |
| `ALLOWED_USERS` allowlist | Done | enforced in `gate` and `gate_callback` |
| Torrent (aria2) acquisition | Done | `_acquire_torrent` |
| MongoDB storage (`MONGO_SRV`) | Not done | SQLite is the single store; keeping one database avoids split state. `MONGO_SRV` is still read by config for compatibility only |
| Interactive env/deploy generator (`auto_env_gen.py`, Heroku `app.json`) | Not done | interactive secret generator is intentionally not ported; use `.env.example` and set secrets in the host panel |

### Parity checklist — poster maker

| Feature | Status | Notes |
|---|---|---|
| 14 poster styles on AniList data | Done | `dataset.py`, `/poster`, `/styles` |
| Art cycling (poster / character) | Done | 🖼 Next Art |
| Send PNG file | Done | 📁 PNG File |
| User brand text on posters | Done | pass 4: `/brand` or 🎨 Brand; falls back to `BRAND_NAME` |
| Poster channels (`/addchnl`, `/mychnls`, `/removechnl`) | Done | pass 4: checks bot + user are admins; invite link captured |
| Post rendered poster to a channel | Done | pass 4: 📣 Post to Channel → text → buttons → preview → post (photo caption ≤1024, long text follows as a message) |
| Button builder (`Text - link`, `|` rows) | Done | pass 4: validated, max 4 per row / 10 rows, clear errors |
| Force-sub gate | Done | shared multi-channel force-sub |
| MongoDB user/channel store | Not done | SQLite tables `user_channels` + `user_settings` instead |
| AES-256-GCM sealed image protection | Not done | our watermark is LSB text; sealed/encrypted images are not portable to Telegram (re-encode strips them) and add key handling. Normal share protection is done with the brand watermark |

### Parity checklist — client features

| Feature | Status | Notes |
|---|---|---|
| Multi-source anime search → episodes → streams | Done | 5 healthy providers (hianime, anikoto, animesalt, animegg, aniwave) |
| Channel cards with quality deep-link buttons | Done | PM callback buttons + channel `dl_` links |
| Separate channel per anime via user session | Done | pass 4: `/makechannel`, auto channel, bot promoted, invite exported |
| Title → channel mapping | Done | pass 4: `/setmap`, `/maplist`, `/unmap`, longest-key match |
| Main channel Download button for mapped anime | Done | pass 4 |
| Mapping batch / single mode | Done | `/manage` → Mapping mode (batch: Download-only main card, single: quality buttons) |
| Force-sub channels (add/toggle/remove) | Done | pass 4: `/fsub` admin panel + `/fsubadd` / `/fsubdel` / `/fsubapprove` |
| Join-request mode | Done | pass 4: request counts as joined; "I Joined" records it; handler auto-registers when the library exposes join requests |
| Favorites | Done | pass 4 |
| Range / batch download (`1-12`, `all`) | Done | pass 4: anime (with quality picker) and manga |
| ±100 pagination | Done | pass 4 |
| Auto button colours by label | Done | pass 4: `keys.auto_style` |
| `/stats`, `/broadcast`, `/ban`, `/add_admin` / `/rm_admin` | Done | plus `/cancel` for broadcasts |
| Site crawl of ongoing/active source (animetsu) | Not done | scraping a third-party site's catalogue is fragile and duplicates the RSS tracker + multi-source search; only providers with a real API/download path are shipped |

## 🚀 Pass 5 — download engines, revived sources, more sites

### Download engine layer (`autoanime/services/engines.py`)

Every job goes through one engine layer. It picks the best engine for the URL, tries the next engine on failure, records win/fail counts per engine and reports the winner in the progress card, the upload log and the admin view.

| Engine | Used for | Notes |
|---|---|---|
| `ffmpeg_hls` | HLS / `.m3u8` streams, broken streams | first choice for HLS; copies streams and reports time progress |
| `ytdlp` | tube pages and generic extractors | first choice for page URLs; extractor stays primary for tube jobs |
| `aria2_rpc` | direct media | split connections over aria2 JSON-RPC (`ARIA2_RPC`, `ARIA2_SECRET`, `ARIA2_MAX_CONN`) |
| `aria2_cli` | direct media, torrents | split connections with the `aria2c` binary (`ARIA2C`) |
| `curl_cffi` | direct media | Chrome TLS impersonation for hosts that block plain clients |
| `http` | direct media | plain HTTP stream with `Range` resume from a `.part` file |
| `you_get` | tube pages, generic | you-get extractor for hosts yt-dlp misses |
| `wget2` | direct media | Wget2 multi-connection download with resume |
| `axel` | direct media | Axel multi-connection accelerator |
| `nm3u8dlre` | HLS | N_m3u8DL-RE for encrypted / DASH streams |

- Order: page URLs → `ytdlp`, `you_get`; HLS → `ffmpeg_hls`, `nm3u8dlre`; direct media → `aria2_rpc`, `aria2_cli`, `curl_cffi`, `http`, `wget2`, `axel`, `you_get`, `ytdlp`, `ffmpeg_hls`, `nm3u8dlre`. Samples / `max_bytes` skip aria2, wget2, axel and you-get.
- Override the order with `DOWNLOAD_ENGINES=aria2_cli,http` (optional).
- `/engines` (admin) shows availability, win / fail counts, success rate, last error and the last winner, with Refresh and Test buttons. `/manage` → 🚀 Engines opens the same card.
- Dockerfile installs `ffmpeg` and `aria2`; requirements notes list the engine packages and system tools.
- Tests (`tests/test_engines.py`, 17 tests): real local HTTP server (200/206/416 range resume), real curl_cffi download, fake `aria2c` CLI, mocked aria2 JSON-RPC, mocked yt-dlp (normal + sample cancel), real FFmpeg download, fallback order and stats, stream/tube wrappers, job progress, `/engines` admin view.

### Revived sources (pass 5 live checks)

| Source | Kind | Result |
|---|---|---|
| flamecomics | manga | **Revived** — new chapter page images read from `__NEXT_DATA__`; KEEP |
| vortexscans | manga | **Revived** — chapter list read from Next.js RSC flight; page images from `storage.vortexscans.org`; KEEP |
| aniwave | anime | **Revived** — new `<li data-link-id>` server markup + AJAX header for the player API; search 7, 13 eps, streams + subtitles |
| atsumaru | manga | Search 8 → 213 chapters → 127 page URLs work, but page images return HTTP 410 from this IP; **not registered** |
| gogo | anime | Mirrors answer generic shells / no category links; **dead** |
| animepahe | anime | `.com` 403 Cloudflare, `.ru`/`.su` anti-bot pages; **dead** |
| tokyoinsider | anime | Homepage 200, `/anime/list` 403 Cloudflare; **dead** |
| zangetsu | anime | `zangetsu.cc` DNS-dead; `flixera.co` 403 Cloudflare; **dead** |
| animeworldind | anime | Old mirrors DNS-dead; `animeworld-india.com` is an APK blog; **dead** |
| aniworld | anime | Site 200 but search endpoint removed (no results); pass-3 provider cannot list; **dead** |
| allanime | anime | Search + episodes work; episode links need a signed `aaReq` token (`AA_CRYPTO_MISSING`); **disabled** |
| dead manga scrapers on disk | manga | Only alive sites were registered; Cloudflare/403/DNS-dead ones stay unregistered |

### New manga sites (live healthcheck passed, 28)

Pulled from the project's site catalog (arena branch): 251 candidate sites across theme scraper families (Madara, MangaThemesia, Keyoapp, HeanCms, ZeistManga, Yiimanga, FoolSlide, GoDa, Goku, Iken, InitManga, MangaBox, MangaReader, MangaTaro, MMRcms, Wpcomics). 204 had a live domain, all 204 ran the full healthcheck (search → series/chapters → pages → first image); **28 passed and are registered**:

| Theme family | Sites |
|---|---|
| Madara (16) | zazamanga, athreascans, richtoscan, hotcabaretscan, mangalivreto, yurionair, lectovela, genztoons, toongod, komikdewasak, komikindo, mangasusu, sasangeyou + adult leermanhwas, tmomanhwa, manhwaclub |
| MangaThemesia (12) | arenascan, lagoonscans, komikstation, komikmu, noromax, rosyscans, ngomik + adult komikdewasaart, hentaixdickgirl ... |
| Yiimanga / MangaTaro | manhwabuddy, mangataro, roliascan |

(Some adult sites share the Madara / MangaThemesia engines; the full list is in `sources/__init__.py`.)

- 127 site adapters from the anime scraper catalog (arena branch) were also probed: most fail search or return embed/player URLs that are not direct streams; `9anime`, `aheaven` and `aniworld` return sources but still need a player resolver. They are not registered.
- No site is registered without a passing live healthcheck.

### Pass 5 checks (run here)

| Check | Result |
|---|---|
| `.venv/bin/ruff check .` | All checks passed |
| `.venv/bin/python -m pytest -q` | 85 passed (17 new in `tests/test_engines.py`) |
| `scripts/selfcheck.py --encode` | 76/76 (pass-5 engine, catalog and notice checks added) |
| `scripts/e2e_test.py` | 43/43 (5 new pass-5 checks: `/engines` card, callback, engine order/stats, revived sources, `/about`) |
| `scripts/healthcheck.py` (manga) | 45/45 sources (imhentai needed one retry after a transient rate limit) |
| `scripts/healthcheck.py --anime` | 5/5 providers (hianime, anikoto, animesalt, animegg, aniwave) |
| `scripts/healthcheck.py --tube` | 12/12 tube sources |
| Engine availability here | yt-dlp, curl_cffi, http, ffmpeg_hls ready; `aria2c` is not installed in this test VM, so aria2 CLI/RPC are covered by tests with a fake `aria2c` and a mocked JSON-RPC server; the Dockerfile installs `aria2` |

### Pass 4 checks (run here)

| Check | Result |
|---|---|
| `.venv/bin/ruff check .` | All checks passed |
| `.venv/bin/pytest -q` | 68 passed (30 new in `tests/test_pass4.py`) |
| `scripts/selfcheck.py --encode` | 64/64 |
| `scripts/e2e_test.py` | 38/38 (mock client; 18 new pass-4 checks incl. mapped upload, session fallback, force-sub UI, poster post) |
| `scripts/healthcheck.py` (manga) | 15/15 sources |
| `scripts/healthcheck.py --anime` | 4/4 providers |
| `scripts/healthcheck.py --tube` | 12/12 tube sources |
| Live encode test | 5/5 qualities + thumbnail + probe |

### Needs a real bot token / user session to confirm

- Real `BOT_TOKEN` + channel ids: posting to a mapped channel, the main-channel
  Download button, and real admin checks (`get_chat`, `get_chat_member`).
- Real `SESSION` (Telethon) + `API_ID` / `API_HASH`: `/makechannel` creating a
  real channel, promoting the bot, exporting the invite link, 4 GB user-session
  uploads, and `SEPARATE_CHANNEL_UPLOAD` auto-created channels. All of this was
  tested only with the mock user-session adapter (`MockUserSession`).
- Real force-sub channel: membership checks, invite links, approve-request call
  in Telegram, and automatic join-request capture (only when the installed
  wzgram exposes `ChatJoinRequestHandler`; the installed version here does not,
  so request-mode was verified through the recorded-request path).
- Poster post flow in a real channel with a real user admin account.
- `/getlog` document upload in a real chat (file sending itself is covered by
  the mock client).

## 🚀 Quick start

```bash
git clone https://github.com/Beasgohan-code/Auto-Anime-Bot.git
cd Auto-Anime-Bot
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# system tools
sudo apt install -y ffmpeg aria2 fonts-dejavu-core      # ffmpeg required, aria2 for RSS torrents
# optional faster stream downloader:
python scripts/fetch_binary.py                           # puts N_m3u8DL-RE in ./binary

cp .env.example .env
# fill API_ID, API_HASH, BOT_TOKEN, OWNER_ID (+ channels)
python bot.py
```

- Python **3.12+** (3.10/3.11 also work).
- Bot needs to be an **admin** in `MAIN_CHANNEL` / `BACKUP_CHANNEL` / `LOG_CHANNEL` to post files there.
- Verify everything before start:

```bash
python scripts/selfcheck.py            # fast: imports, cards, scrapers, profiles
python scripts/selfcheck.py --encode   # + real ffmpeg test encode (all 5 qualities) + thumbnail
python scripts/selfcheck.py --poster   # + live AniList load + all 14 poster styles
```

---

## ⚙️ Environment variables

### Required
| Variable | What it is |
|---|---|
| `API_ID`, `API_HASH` | From https://my.telegram.org |
| `BOT_TOKEN` | From @BotFather |
| `OWNER_ID` | Your numeric Telegram user id |

### Channels & branding
| Variable | Default | What it does |
|---|---|---|
| `MAIN_CHANNEL` | — | New episode cards (photo + caption + quality buttons) are posted here |
| `BACKUP_CHANNEL` | — | File store for quality buttons (recommended) |
| `LOG_CHANNEL` | — | Download/encode/upload logs |
| `CLOUD_CHANNEL` | — | Samples / screenshots (optional) |
| `FORCESUB_CHANNEL`, `FORCESUB_CHANNEL_LINK` | — | Force-join gate |
| `MAIN_CHANNEL_URL`, `SUPPORT_URL` | `https://t.me/` | Link buttons |
| `BOT_NAME`, `BRAND_TOP`, `BRAND_BOTTOM`, `BRAND_NAME` | Auto Anime | Branding on cards, posters, thumbnails |
| `START_IMAGES` | — | Comma-separated URLs (optional) |

### Encoding & jobs
| Variable | Default | What it does |
|---|---|---|
| `QUALITIES` | `480p,720p,1080p,1080p HEVC,4K` | Enabled qualities (any of the 5) |
| `CRF_OFFSET` | `0` | + = smaller files, − = better quality |
| `FFMPEG`, `FFPROBE`, `ARIA2C` | `ffmpeg`, `ffprobe`, `aria2c` | Binary paths |
| `FFMPEG_PRESET`, `FFMPEG_THREADS` | profile / 0 | Encode tuning |
| `WORKERS` | `2` | Concurrent jobs |
| `BUTTON_UPLOAD` | `true` | Upload to store channel + post button card |
| `AUTO_DELETE_SECS` | `0` | Delete the PM card after N seconds (0 = off) |
| `MAX_UPLOAD_MB` | `1990` | Files above this are split into parts |
| `EPISODE_CAPTION_STYLE` | `variant` | `variant` (upgraded) or `classic` |
| `FORMAT` | `[S{season}-E{episode}] {title} [{quality}] [{audio}]` | Downloaded filename |

### Tracker
| Variable | Default | What it does |
|---|---|---|
| `TRACKER_ENABLED` | `true` | Run the RSS tracker |
| `TRACKER_INTERVAL` | `300` | Seconds between feed polls |
| `RSS_FEEDS` | `https://subsplease.org/rss/?t=` | Comma-separated feeds |
| `TRACK_TITLES` | — | Comma-separated titles to follow (plus `/track`) |
| `TRACK_ALL` | `false` | Grab every feed item |
| `TRACK_QUALITIES` | all 5 | Qualities for tracker jobs |

### Misc
| Variable | Default | What it does |
|---|---|---|
| `DATA_DIR`, `DB_PATH`, `DOWNLOAD_DIR` | `./data`, `./data/autoanime.db`, `./data/downloads` | Storage |
| `PORT` | `0` | Health-check server (JSON) when > 0 |
| `LOG_LEVEL` | `INFO` | Logging |
| `MANGA_ADULT_SOURCES` | `false` | Include adult manhua sources |
| `FANART_API_KEY`, `TMDB_API_KEY` | — | Optional character art for posters |
| `SAMPLE_ANIME_ID` | `1535` | AniList id used by `/styles` |
| `ADMINS` | — | Extra admin ids |
| `ANIMEDL_CONSUMET_URL`, `ANIMEDL_ANIWATCH_URL`, `GOGO_BASE` | — | Extra / override anime endpoints |

---

## 🤖 Commands

| Command | What it does |
|---|---|
| `/start` · `/help` · `/about` · `/ping` | Home card, command list, credits, latency |
| *(send any text)* | Default: anime search across all sources |
| `/anime <name>` | Anime search (source picker → episodes → quality) |
| `/manga <name>` · `/search <name>` | Manhua search (45 live sources → chapters → PDF/CBZ) |
| `/tube <name\|url>` | Adult tube search (12 sites → video → quality) or resolve any video URL through yt-dlp |
| `/dl <source> <url-or-slug> [chapter]` | Direct manhua chapter download |
| `/sources` | List every anime + manga + tube source |
| `/format pdf\|cbz` | Your manhua output format |
| `/poster <name>` · `/styles` | Poster maker / preview all 14 styles |
| `/ongoing` · `/schedule` | Today's airing schedule (IST) with day navigation |
| `/track <title>` · `/untrack <title>` · `/tracks` | Follow titles for automatic new-episode uploads |
| `/settings` | Your settings (manhua format) |
| `/manage` | Admin panel (auto-upload, track-all, auto-delete, quality, feed check, engines) |
| `/engines` | Admin: per-engine win/fail counts, availability, last winner, engine self-test |
| `/admins` · `/users` · `/stats` | Admin tools |
| `/broadcast` | Owner: send text to all users |
| `/addadmin <id>` · `/rmadmin <id>` | Owner: manage admins |
| `/ban <id>` · `/unban <id>` | Admin: block / unblock users |
| `/autodel <secs>` | Admin: auto-delete PM episode cards |
| `/restart` | Owner: restart the process |

**BotFather command list:**

```text
start - Start the bot
help - Command list
anime - Search anime
manga - Search manhua / manga
tube - Search tube sites or resolve a video URL
dl - Direct manhua chapter download
sources - List all sources
format - Pick PDF or CBZ
poster - Make an anime poster
styles - Preview 14 poster styles
ongoing - Today's anime schedule
schedule - Today's anime schedule
track - Follow a title for auto upload
untrack - Stop following a title
tracks - List followed titles
settings - Your settings
manage - Admin settings panel
admins - List admins
users - User count (admin)
stats - Bot statistics (admin)
broadcast - Broadcast to users (owner)
addadmin - Add admin (owner)
rmadmin - Remove admin (owner)
ban - Ban a user (admin)
unban - Unban a user (admin)
autodel - Auto-delete PM card timer (admin)
ping - Bot latency
restart - Restart the bot (owner)
about - About this bot
```

---

## 🔄 How an episode flows

1. **Search** → results cached in memory with a short token.
2. **Pick anime** → episodes fetched from the provider; AniList fills score, year, genres, synopsis.
3. **Pick episode → quality** (`720p`, `All 5 Qualities`, …) → a `Job` is queued.
4. **Worker** resolves the stream (`anime_sources`) and downloads it through the engine layer (best engine first, fall back on failure; the winner is logged and shown on the progress card), embeds subtitles + OP/ED chapters.
5. **Encoder** builds every requested quality with live progress (percent, speed, progress bar).
6. **Thumbnail** is generated from a frame at 25% with brand, episode badge and title.
7. **Upload** to the store channel → `files` table stores `(ep_key, quality) → (chat_id, message_id, file_id, size)`.
8. **Publish**: PM card is edited into a rich “Upload complete” card with quality buttons; `MAIN_CHANNEL` gets a photo + caption + the same buttons.
9. Pressing `📥 720p` runs `copy_message` to the user's private chat.

**Tracker flow:** RSS item → parse title/season/episode → AniList metadata → aria2c magnet download → steps 5–8 → dedup via `uploads` table.

---

## 🧩 Project layout

```text
bot.py                      Entry point (wzgram client, health server, workers)
config.py                   All environment settings (+ poster engine settings)
autoanime/
  db.py                     SQLite: users, admins, settings, files, uploads, tracks
  ui/keys.py                Styled inline buttons (primary/success/danger/link)
  ui/templates.py           Episode captions + quality/search/episode keyboards
  ui/cards.py               Richgram cards (home, help, progress, done, …)
  ui/send.py                send/edit helpers + LivePanel (throttled progress edits)
  services/anilist.py       AniList search / details / IST airing schedule
  services/anime_search.py  Unified anime search + episodes over anime_sources
  services/encoder.py       5 quality profiles, ffmpeg commands, thumbnails
  services/downloader.py    Stream/torrent downloaders + telegram upload helpers
  services/manga.py         Manga registry, parallel search, series, pages, PDF/CBZ
  services/tube.py          Tube service: search, resolve, yt-dlp download
  services/jobs.py          Queue + worker pipeline (episode / torrent / manga / tube)
  services/tracker.py       RSS tracker → automatic jobs
  services/extras.py        Sample clip, screenshots, MediaInfo (SS_UPLOAD)
  services/scheduler.py     Daily 00:30 IST schedule post + 02:01 IST restart
  testing/mock_client.py    In-memory Telegram client for test mode
  handlers/                 start, anime, manga, tube, posters, ongoing, admin, callbacks
  utils/formatting.py       Sizes, times, progress bars (PROGRESS_BAR), helpers
  utils/watermark.py        Invisible LSB poster watermark (embed / verify)
  utils/fsub.py             Force-subscribe check
anime_sources/              Multi-source anime engine (5 active providers + disabled ones, megaplay.py, streamdl)
autoanime/services/engines.py  Download engine layer (fallback order + health stats)
tube_sources/               Tube registry: base, 12 site scrapers, generic yt-dlp fallback
cantarella/                 Anikoto + AnimeSalt clients
sources/                    Manga scrapers + theme families + catalog (45 active; dead ones kept unregistered)
LICENSES/NOTICE             Merged third-party notices and license texts
Templates/ + dataset.py + chname.py   14 poster styles
scripts/selfcheck.py        Self-check (imports, cards, sources, encode, posters)
scripts/healthcheck.py      Live source health check (manga + anime + tube)
scripts/e2e_test.py         End-to-end mock-client test (no bot token)
tests/                      pytest suite
e2e · ruff.toml · pytest.ini · Dockerfile · Procfile · .env.example
```

---

## 🐳 Docker

```bash
docker build -t auto-anime-bot .
docker run -d --name auto-anime-bot --restart unless-stopped \
  --env-file .env -p 8080:8080 auto-anime-bot
```

For **Render / Koyeb / Railway / Heroku**: set `PORT` (e.g. `8080`) so the health server answers probes; start command is `python bot.py`. `aria2` (CLI + optional RPC daemon) powers torrents and split-connection downloads; `ffmpeg` powers encoding and the HLS engine.

---

## 🚀 Deploy on Render

1. Fork / push this repo to GitHub.
2. In Render, click **New → Web Service** and connect the repo.
3. Choose **Docker** as the runtime (Render reads the included `Dockerfile`, which installs `aria2` and `ffmpeg`).
4. Set these environment variables in the Render dashboard:
   - Required: `API_ID`, `API_HASH`, `BOT_TOKEN`, `OWNER_ID`
   - Optional: `SESSION` (Telethon user session), `KEEP_ALIVE` (self-ping URL or `1`), `PORT` (default `8080`)
   - Channels / branding / encode settings as needed (see Environment variables above).
5. Pick a plan. The **free plan sleeps after 15 minutes of no HTTP traffic**; set `KEEP_ALIVE` to your Render URL to reduce sleeps, or use the **Background Worker** plan, which fits this bot better (no sleep, no port needed).
6. Deploy. The health page is served on `PORT` (e.g. `https://your-service.onrender.com/`).

## 🧪 What was tested here

- `python scripts/selfcheck.py --encode`: **76/76 checks** — imports, yt-dlp, SQLite, rich cards with balanced HTML, captions ≤ 1024 chars, callback data ≤ 64 bytes, 5 anime providers, 45 manga sources, 12 tube sources, engine layer order/stats, merged notice file, 5 profiles, and a **real ffmpeg encode of all 5 qualities** + thumbnail.
- `python scripts/selfcheck.py --poster`: AniList metadata load + **all 14 poster styles rendered**.
- `python scripts/healthcheck.py`: **45/45 manga sources**, **5/5 anime providers** and **12/12 tube sources** pass search → resolve → download (image / stream / yt-dlp sample).
- `python scripts/e2e_test.py`: **43/43 checks** through the mock Telegram client (anime + tube jobs with 5 real encodes, upload, caption, deep-link buttons, callbacks, `/start dl_` delivery, tube handler flow, `/engines` admin view, engine fallback order, revived sources).
- `pytest -q`: **85 passed**; `ruff check .`: **All checks passed**.
- Not tested here: a live Telegram session (no bot token in this environment) — start the bot with your `.env` and run `/start`; aria2 CLI/RPC against a real aria2 daemon (the VM has no `aria2c`; the Docker image installs it).

---

## 📄 License

License texts and third-party notices: [LICENSES/NOTICE](LICENSES/NOTICE).

> Use it responsibly. Respect the laws of your country, content rights and Telegram's Terms of Service.


## 🌐 Pass 8 — web app (Render)
Pages: `/`, `/login`, `/search`, `/title/{source}/{id}`, `/jobs`, `/history`, `/favorites`, `/pricing`, `/profile`, `/owner`, `/owner/users`, `/owner/sources`, `/owner/payments`, `/owner/logs`.
Env vars: `WEBAPP=1`, `PORT`, `WEB_SECRET`, `PREMIUM_PRICE_STARS`, `FREE_DAILY_DOWNLOADS`, `FREE_MAX_QUALITY`, `PREMIUM_DAILY_DOWNLOADS`, `PREMIUM_MAX_QUALITY`, `OWNER_ID`, `BOT_USERNAME`.
Render: use render.yaml or set start command `python bot.py` and env vars above.
