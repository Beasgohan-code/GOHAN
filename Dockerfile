FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DEBIAN_FRONTEND=noninteractive

# ffmpeg (encoding + HLS engine), aria2 (aria2c CLI + RPC engines, torrents), fonts for posters.
# Optional aria2 RPC daemon: run `aria2c --enable-rpc --rpc-listen-port=6800` and set ARIA2_RPC.
RUN apt-get update && apt-get install -y --no-install-recommends \
        ffmpeg aria2 wget2 axel fonts-dejavu-core ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
RUN mkdir -p data data/downloads fonts Templates/fonts

# optional: N_m3u8DL-RE binary (streamdl falls back to ffmpeg when absent)
# RUN python scripts/fetch_binary.py
# optional extra accelerators (already apt-installed above): axel, wget2; you-get via pip (requirements.txt)

EXPOSE 8080
CMD ["python", "bot.py"]
