# ✦ Auto-Anime-Bot ✦

A fresh, rich-UI Telegram bot that **searches anime & manhua, downloads new episodes, encodes every file in 5 qualities, and auto-uploads to your channel** — built on **wzgram + richgram** (Bot API 10.x rich messages and styled buttons).

> Search anime from 10 live sources → pick an episode → tap a quality → the bot downloads, encodes **480p / 720p / 1080p / 1080p HEVC • HDRip / 4K**, makes a thumbnail, uploads, and posts a beautiful episode card with quality buttons. Plus a manhua engine (69 scrapers, PDF/CBZ), 14 poster styles, and an automatic RSS tracker for ongoing anime.

---

## ✨ Features

### 🎬 Anime (AnimeDL multi-source engine)
- **10 built-in providers**: Hianime, AllAnime, AnimeGG, AniWave, AniWorld, AnimeWorld India, Zangetsu, GogoAnime, TokyoInsider, AnimePahe — plus optional Consumet / Aniwatch-API servers.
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

### 📚 Manhua / manga (Manhua-Bot scrapers)
- **69 scrapers** loaded through one registry + the `compat` layer (modern & legacy interfaces).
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
- `/manage` admin panel: auto-upload on/off, track-all, auto-delete timer, default quality, “check feeds now”.

### 💎 Rich UI & extras
- Home / help / search / sources / schedule / stats / settings cards rendered through **richgram** (native `<h2>`, tables, `<details>`, `<footer>`, `<hr/>`) with automatic classic-HTML fallback.
- Styled inline buttons (`primary`, `success`, `danger`, `link`) from **wzgram**.
- Force-subscribe gate, ban/unban, admin list, broadcast, user counts, `/stats`, `/ping`, `/restart`, auto-delete PM cards.
- Schedule (`/ongoing`, `/schedule`) from AniList airing data in IST.
- SQLite storage — **no external database needed**.
- Health-check server on `PORT` returning JSON (`/` and any path).
- `scripts/selfcheck.py` — 27 offline checks + optional real 5-quality encode and live poster render.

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
  handlers/                 start, anime, manga, posters, ongoing, admin, callbacks
  utils/formatting.py       Sizes, times, progress bars, filename/HTML helpers
  utils/fsub.py             Force-subscribe check
anime_sources/              AnimeDL multi-source engine (10 providers + streamdl)
sources/                    Manhua-Bot scrapers + compat layer (69 sources)
Templates/ + dataset.py + chname.py   14 Anime-Poster-Bot styles
scripts/selfcheck.py        Self-check (imports, cards, scrapers, encode, posters)
scripts/fetch_binary.py     Downloads N_m3u8DL-RE (optional)
Dockerfile · Procfile · .env.example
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

- `python scripts/selfcheck.py --encode`: **27/27 checks** — imports, SQLite, 17 rich cards with balanced HTML, captions ≤ 1024 chars, callback data ≤ 64 bytes, 10 anime sources, 69 manga scrapers, 5 profiles, and a **real ffmpeg encode of all 5 qualities** + thumbnail.
- `python scripts/selfcheck.py --poster`: AniList metadata load + **all 14 poster styles rendered**.
- Live network: Hianime search (4 results for “Solo Leveling”, 12 episodes) and ManhuaPlus search → series (528 chapters) → pages → PDF (3 pages).
- Not tested here: a live Telegram session (no bot token in this environment) — start the bot with your `.env` and run `/start`.

---

## 🙏 Credits & license

Built by combining and rewriting ideas/code from open-source projects:

- **[kaif-00z/AutoAnimeBot](https://github.com/kaif-00z/AutoAnimeBot)** — RSS auto-upload, button file-store upload, multi-quality encoding, schedule, channels (GPL-3.0).
- **[abhinai2244/AniwatchTvdl](https://github.com/abhinai2244/AniwatchTvdl)** — scraper/UI ideas, force-sub, auto-delete (GPL-3.0).
- **[abhinai2244/Anime-Poster-Bot](https://github.com/abhinai2244/Anime-Poster-Bot)** — 14 poster styles (templates, fonts download, branding).
- **[Beasgohan-code/Manhua-Bot](https://github.com/Beasgohan-code/Manhua-Bot)** — 69 manhua scrapers + compat layer.
- **[Beasgohan-code/AnimeDL](https://github.com/Beasgohan-code/AnimeDL)** — multi-source anime engine (`anime_sources`) and stream downloader.
- **[Badmunda05/richgram](https://github.com/Badmunda05/richgram)** · **[wzgram](https://github.com/rjriajul/wzgram)** — rich messages and Telegram framework.

This project is licensed under **GPL-3.0** (see `LICENSE`), matching the upstream GPL projects it derives from.

> Use it responsibly. Respect the laws of your country, content rights and Telegram's Terms of Service.
