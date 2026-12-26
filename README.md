# ✦ Auto-Anime-Bot ✦

A fresh, rich-UI Telegram bot that **searches anime & manhua, downloads new episodes, encodes every file in 5 qualities, and auto-uploads to your channel** — built on **wzgram + richgram** (Bot API 10.x rich messages and styled buttons).

> Search anime from 3 live providers → pick an episode → tap a quality → the bot downloads, encodes **480p / 720p / 1080p / 1080p HEVC • HDRip / 4K**, makes a thumbnail, uploads, and posts a beautiful episode card with quality buttons. Plus a manhua engine (13 live sources, PDF/CBZ), 14 poster styles, an automatic RSS tracker, and a mock end-to-end test mode that needs no bot token.
>
> **Pass 2 update:** dead sources were removed, new sources were added (Anikoto, AnimeSalt, HentaiFox, AllPornComic), features were ported from all three reference bots, and the repo is now Ruff-clean with pytest + selfcheck green. See [Pass 2](#-pass-2--source-health-reference-features-test-mode).

---

## ✨ Features

### 🎬 Anime (AnimeDL multi-source engine)
- **3 health-checked providers**: **Hianime**, **Anikoto** and **AnimeSalt** (search → episodes → stream resolve all pass live).
- Anikoto + AnimeSalt come from AniwatchTvdl (vendored `cantarella/scraper/` + `anime_sources/megaplay.py`, GPL-3.0; license in `LICENSES/`).
- Other providers (AllAnime, AnimeGG, AniWave, AniWorld, AnimeWorld India, Zangetsu, GogoAnime, TokyoInsider, AnimePahe) stay on disk in `anime_sources/` but are **disabled** because they returned 0 results / 0 streams in the live check. Consumet / Aniwatch-API servers remain optional via env.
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
- **Channel deep links (AniwatchTvdl):** when `BOT_USERNAME` is set, channel quality buttons are `t.me/<bot>?start=dl_<token>` links; `/start dl_<token>` looks up the stored file and copies it to the user.
- **OG upload + samples (AutoAnimeBot):** `OG_UPLOAD=true` adds an Original file + button; `SS_UPLOAD=true` posts a sample clip + screenshots + MediaInfo to `CLOUD_CHANNEL` and adds a “📺 Sample & Screenshots” button. `ENCODE=false` uploads the source without re-encoding; `LOG_ON_MAIN=true` mirrors the upload log to the main channel.

### 📚 Manhua / manga (Manhua-Bot scrapers)
- **13 live sources** loaded through one registry + the `compat` layer (modern & legacy interfaces): demonicscans, kingofshojo, mangadass, mangadistrict, manhadna, mangakatana, mangaread, manhuaplus, mgeko + adult imhentai, asmhentai, hentaifox, allporncomic.
- The 56 dead / Cloudflare-blocked scrapers stay on disk in `sources/scrapers/` but are **not registered**.
- `python scripts/healthcheck.py` re-tests every source live: search → series/chapters → page list → first image download.
- Parallel search with per-source timeouts, chapter picker, direct `/dl <source> <url|slug> [chapter]`.
- Builds **PDF or CBZ** (`/format pdf|cbz`), with live page progress.
- Adult sources are hidden unless `MANGA_ADULT_SOURCES=true`.

### 🎨 Poster maker (Anime-Poster-Bot)
- All **14 poster styles** on live AniList data (1920×1080 / 1280×720).
- `/poster <name>` → pick anime → ◀ ▶ style switcher, 🖼 next art, 📁 full-quality PNG.
- `/styles` previews every style with a sample anime.
- Channel branding (`BRAND_NAME`), custom button text, fanart.tv character art (optional keys), fonts auto-download at startup.

### 📡 Auto-upload tracker (AutoAnimeBot style)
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
- `autoanime/utils/watermark.py` — invisible LSB poster watermark (`embed` / `verify`, from Anime-Poster-Bot).
- Ruff config (`ruff.toml`, vendored/legacy scrapers excluded) and `pytest` suite in `tests/`.

---

## 🩺 Pass 2 — source health, reference features, test mode

### Source health (live check, `python scripts/healthcheck.py`)

| Result | Manga / manhua sources | What changed |
|---|---|---|
| **Kept (9)** | demonicscans, kingofshojo, mangadass, mangadistrict, manhadna, mangakatana, mangaread, manhuaplus, mgeko | search → chapters → pages → image download all pass |
| **Fixed (5)** | imhentai, asmhentai, **hentaifox** (new), **allporncomic** (new), mangadass/mangadistrict/mangaread (shared Madara reader) | `sources/base/scraper.py` now uses curl_cffi Chrome impersonation first (Cloudflare/TLS), fixed asmhentai search slicing + full-page URLs, new hentaifox scraper (search → gallery → `.webp` pages), rewrote allporncomic for the current `/porncomic/` layout, Madara chapter-link + reader fallbacks |
| **Added (3)** | hentaifox, allporncomic, plus anime providers anikoto + animesalt | ported from AniwatchTvdl (vendored, GPL-3.0) |
| **Removed (56)** | comick, flamecomics, weebcentral, manhwaclan, asurascans, templetoons, kaliscans, likemanga, mangapark, mangacloud, mangakakalotgg, mangabuddy, lunatoons, manhuaus, mangaball, allmanga, taadd, manhuatop, hivetoons, manhuapluscom, vortexscans, resetscans, nhentai, thunderscans, mangaparkalt, toonily, hentai2read, mangafire, natomanga, mangahere, firstkiss, webtoonxyz, manhuascan, omegascans, rizzfables, luminousscans, nightscans, hiperdex, manhwa18, manhwahub, manhwa18net, hotcomics, manhwaread, manhwahentai, manhwabuddy, hentalk, mangator, doujins, atsumaru, manhwatop, aquareader, batoto, manga18fx, mangamob, manhuafast, manhwasusu | sites return 403/Cloudflare, DNS-dead, 0 search results, or (atsumaru/manhwatop) page images 410/521; files stay in `sources/scrapers/` but are no longer registered |

| Anime provider | Result | Evidence |
|---|---|---|
| hianime | **Kept** | search 4, episodes 12, stream resolves (`hls.dramahot.top`) |
| anikoto | **Added** (AniwatchTvdl) | search 8, episodes 12, megaplay stream resolves |
| animesalt | **Added** (AniwatchTvdl) | search 22, episodes 1, megaplay stream resolves |
| allanime, aniwave | Removed from active list | search + episodes work, resolve returns 0 playable streams |
| animegg, aniworld, animeworldind, zangetsu, gogo, tokyoinsider, animepahe | Removed from active list | 0 search results / 403 / Cloudflare / DNS-dead |

### Adult list from the request
- **Working manga-style adult sources kept/added:** AsmHentai, HentaiFox (covers HentaiFox.tv family), ImHentai, AllPornComic — all pass search → pages → image download.
- **Probed live:** ~30 domains answered HTTP 200 (AnimeID Hentai, Hanime.red, Haho, Hentai.sh, Hentai.tv, HentaiCity, HentaiHaven, HentaiKing, HentaiPlay, Hentaverse, HenVids, HMVmania, hstream, MyHentaimovie, OnlyHentaiStuff, WatchHentai, Zhentube, …); many others are DNS-dead (HanimeHentai, Hentai.cc, HentaiBar, HentaiDB, HentaiPron.li, HentaiSteam, Oppi.stream) or Cloudflare-blocked (Muchohentai).
- **Not added:** the live remainder are **video-tube sites** (m3u8/mp4 players with per-site embed chains) — they do not fit the image-page → PDF/CBZ pipeline and were left out rather than shipped broken. This needs a separate video downloader pass.

### Feature parity taken from the three reference bots
| Reference | Ported in pass 2 |
|---|---|
| **AutoAnimeBot** | `OG_UPLOAD`, `ENCODE`, `SS_UPLOAD` (sample clip + screenshots + MediaInfo to `CLOUD_CHANNEL`), `LOG_ON_MAIN`, `SEND_SCHEDULE` (00:30 IST pinned schedule post), `RESTART_EVERDAY` (02:01 IST restart), `PROGRESS_BAR`, `OWNER`, `CRF`, `SESSION`, `MONGO_SRV/MONGO_NAME` names, RSS extra feeds, `/getlog`, admin-panel toggles |
| **AniwatchTvdl** | Anikoto + AnimeSalt clients (vendored `cantarella/scraper/`), `/start dl_<token>` deep-link delivery, channel quality buttons as `t.me` deep links, `/add_admin` + `/rm_admin` aliases |
| **Anime-Poster-Bot** | Poster styles/fonts/buttons were already identical; added invisible LSB watermark module (`autoanime/utils/watermark.py`, CLI `embed` / `verify`) |

Actually vendored code lives in `cantarella/scraper/{base,anikoto,animesalt}.py` + `anime_sources/megaplay.py` (AniwatchTvdl, GPL-3.0; license copied to `LICENSES/AniwatchTvdl-LICENSE.txt`). AutoAnimeBot license copy: `LICENSES/AutoAnimeBot-LICENSE.txt`.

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
- A real user session (`SESSION`) is not used yet; Admin URL / mapped-channel features from AniwatchTvdl that need a user session were not ported.

---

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
| `/manga <name>` · `/search <name>` | Manhua search (69 sources → chapters → PDF/CBZ) |
| `/dl <source> <url-or-slug> [chapter]` | Direct manhua chapter download |
| `/sources` | List every anime + manga source |
| `/format pdf\|cbz` | Your manhua output format |
| `/poster <name>` · `/styles` | Poster maker / preview all 14 styles |
| `/ongoing` · `/schedule` | Today's airing schedule (IST) with day navigation |
| `/track <title>` · `/untrack <title>` · `/tracks` | Follow titles for automatic new-episode uploads |
| `/settings` | Your settings (manhua format) |
| `/manage` | Admin panel (auto-upload, track-all, auto-delete, quality, feed check) |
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
about - About and credits
```

---

## 🔄 How an episode flows

1. **Search** → results cached in memory with a short token.
2. **Pick anime** → episodes fetched from the provider; AniList fills score, year, genres, synopsis.
3. **Pick episode → quality** (`720p`, `All 5 Qualities`, …) → a `Job` is queued.
4. **Worker** resolves the stream (`anime_sources`), downloads (`N_m3u8DL-RE` if present, else `ffmpeg`), embeds subtitles + OP/ED chapters.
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
  services/jobs.py          Queue + worker pipeline (episode / torrent / manga)
  services/tracker.py       RSS tracker → automatic jobs
  services/extras.py        Sample clip, screenshots, MediaInfo (SS_UPLOAD)
  services/scheduler.py     Daily 00:30 IST schedule post + 02:01 IST restart
  testing/mock_client.py    In-memory Telegram client for test mode
  handlers/                 start, anime, manga, posters, ongoing, admin, callbacks
  utils/formatting.py       Sizes, times, progress bars (PROGRESS_BAR), helpers
  utils/watermark.py        Invisible LSB poster watermark (embed / verify)
  utils/fsub.py             Force-subscribe check
anime_sources/              AnimeDL multi-source engine (3 active providers + disabled ones, megaplay.py, streamdl)
cantarella/                 Vendored Anikoto + AnimeSalt clients (AniwatchTvdl, GPL-3.0)
sources/                    Manhua-Bot scrapers + compat layer (13 active; dead ones kept unregistered)
LICENSES/                   Upstream GPL-3.0 license copies (AutoAnimeBot, AniwatchTvdl)
Templates/ + dataset.py + chname.py   14 Anime-Poster-Bot styles
scripts/selfcheck.py        Self-check (imports, cards, sources, encode, posters)
scripts/healthcheck.py      Live source health check (manga + anime)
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

For **Render / Koyeb / Railway / Heroku**: set `PORT` (e.g. `8080`) so the health server answers probes; start command is `python bot.py`. `aria2` is needed for the torrent tracker; `ffmpeg` is required for everything else.

---

## 🧪 What was tested here

- `python scripts/selfcheck.py --encode`: **32/32 checks** — imports, SQLite, rich cards with balanced HTML, captions ≤ 1024 chars, callback data ≤ 64 bytes, 3 anime providers, 13 manga sources, 5 profiles, and a **real ffmpeg encode of all 5 qualities** + thumbnail.
- `python scripts/selfcheck.py --poster`: AniList metadata load + **all 14 poster styles rendered** (pass 1).
- `python scripts/healthcheck.py`: **13/13 manga sources** and **3/3 anime providers** pass search → series → pages → first image / stream resolve.
- `python scripts/e2e_test.py`: **14/14 checks** through the mock Telegram client (5 real encodes, upload, caption, deep-link buttons, callback + `/start dl_` delivery).
- `pytest -q`: **27 passed**; `ruff check .`: **All checks passed**.
- Not tested here: a live Telegram session (no bot token in this environment) — start the bot with your `.env` and run `/start`; see “Still needs a real bot token to confirm”.

---

## 🙏 Credits & license

Built by combining and rewriting ideas/code from open-source projects:

- **[kaif-00z/AutoAnimeBot](https://github.com/kaif-00z/AutoAnimeBot)** — RSS auto-upload, button file-store upload, multi-quality encoding, OG/samples/MediaInfo, daily schedule + restart, schedule, channels (GPL-3.0, license in `LICENSES/`).
- **[abhinai2244/AniwatchTvdl](https://github.com/abhinai2244/AniwatchTvdl)** — vendored Anikoto/AnimeSalt clients + megaplay resolver (`cantarella/scraper/`, `anime_sources/megaplay.py`), `/start dl_<token>` deep links, channel link buttons, force-sub, auto-delete (GPL-3.0, license in `LICENSES/`).
- **[abhinai2244/Anime-Poster-Bot](https://github.com/abhinai2244/Anime-Poster-Bot)** — 14 poster styles (templates, fonts download, branding).
- **[Beasgohan-code/Manhua-Bot](https://github.com/Beasgohan-code/Manhua-Bot)** — 69 manhua scrapers + compat layer.
- **[Beasgohan-code/AnimeDL](https://github.com/Beasgohan-code/AnimeDL)** — multi-source anime engine (`anime_sources`) and stream downloader.
- **[Badmunda05/richgram](https://github.com/Badmunda05/richgram)** · **[wzgram](https://github.com/rjriajul/wzgram)** — rich messages and Telegram framework.

This project is licensed under **GPL-3.0** (see `LICENSE`), matching the upstream GPL projects it derives from.

> Use it responsibly. Respect the laws of your country, content rights and Telegram's Terms of Service.
