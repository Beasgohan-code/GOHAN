"""InitManga sites (mgread.io, mangadrama.com): WordPress + encrypted reader.

Search is a WP-JSON endpoint; details are HTML (post id from the body
class); chapters come from ``/wp-json/initmanga/v1/chapters``. Chapter
pages variously serve plain images, an AES-CBC-encrypted HTML payload
(PBKDF2-derived or server-issued key), or a "vault" of individually
scrambled images — decrypted here to temp files. ``S:initmanga/<site>``.
"""

import asyncio
import base64
import hashlib
import io
import json
import os
import re
import tempfile
from urllib.parse import quote, urljoin, urlparse

from bs4 import BeautifulSoup

from sources.base.scraper import Scraper
from sources.base.utils import DEAULT_MSG_FORMAT

_POST_ID = re.compile(r"postid-(\d+)")
_U32 = 0xFFFFFFFF


def _clean(url: str) -> str:
    parsed = urlparse(url)
    return parsed._replace(path=quote(parsed.path)).geturl()


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


def _own_text(node) -> str:
    if node is None:
        return ""
    from bs4 import NavigableString
    return "".join(c for c in node.contents if isinstance(c, NavigableString)).strip()


def _status_from_key(key: str) -> str:
    return {"ongoing": "Ongoing", "caught_up": "Ongoing", "completed": "Completed",
            "season_end": "Hiatus", "source_hiatus": "Hiatus",
            "dropped": "Cancelled"}.get((key or "").strip().lower(), "N/A")


def _img_url(img, base_url: str) -> str:
    if img is None:
        return ""
    for attr in ("data-original-src", "data-src", "src"):
        value = (img.get(attr) or "").strip()
        if value and not value.startswith("data:"):
            return urljoin(base_url, value)
    return ""


def _ext_of(data: bytes) -> str:
    if data[:3] == b"\xff\xd8\xff":
        return "jpg"
    if data[:4] == b"\x89PNG":
        return "png"
    if data[:4] == b"RIFF":
        return "webp"
    if data[:3] == b"GIF":
        return "gif"
    return "jpg"


def _store(data: bytes) -> str:
    folder = os.path.join(tempfile.gettempdir(), "manhua-initmanga")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{hashlib.sha256(data).hexdigest()[:24]}.{_ext_of(data)}")
    if not os.path.exists(path):
        with open(path, "wb") as handle:
            handle.write(data)
    return "file://" + path


# --- ImageProtector (port of the site's imip-reader.js) -------------------

def _hash(text: str, length: int) -> int:
    result = 5381
    for char in text:
        result = (result * 33 + ord(char)) & _U32
    result = (result * 33 + (length & 0xFFFF)) & _U32
    return result or 1


def _random(seed: int):
    state = seed & _U32

    def nxt():
        nonlocal state
        state ^= (state << 13) & _U32
        state &= _U32
        state ^= state >> 17
        state ^= (state << 5) & _U32
        state &= _U32
        return state

    return nxt


def _proof(token: str, chapter_id: str) -> str:
    return str(_hash(f"{token}:{chapter_id}:imip_v24", int(chapter_id)))


def _unlock(gate: dict, token: str, chapter_id: str):
    salt = gate.get("s")
    seed_text = f"{token}_{chapter_id}" if not salt else f"{token}_{chapter_id}_{salt}"
    rnd = _random(_hash(seed_text, 32))
    masked = base64.b64decode(gate.get("k") or "")
    key = "".join(chr((masked[i] ^ (rnd() & 0xFF))) for i in range(32))
    masked_urls = base64.b64decode(gate.get("u") or "")
    raw = bytes((byte ^ (rnd() & 0xFF) ^ ord(key[i % 32])) for i, byte in enumerate(masked_urls))
    return key, json.loads(raw.decode("utf-8"))


def _imip_decrypt(data: bytes, key: str):
    size = len(data)
    if size < 68 or data[size - 3] != 0x38 or data[size - 2] != 0x7E:
        return None
    mode = data[size - 1]
    if mode not in (0x91, 0x92):
        return None
    shuffled = mode == 0x92
    total_len = size - 36
    scramble_len = min(1024, total_len - 32)
    rnd = _random(_hash(key, total_len))
    body_mask = [rnd() & 0xFF for _ in range(scramble_len)]
    header_mask = [rnd() & 0xFF for _ in range(32)]
    checksum = 0x5A
    header = bytearray(32)
    for i in range(32):
        byte = data[total_len + i] ^ ord(key[(i * 13 + 3) % len(key)]) ^ header_mask[i]
        checksum ^= byte
        header[i] = byte
    if (data[size - 4] ^ 0xA5) != checksum:
        return None
    body = bytearray(data[32:32 + scramble_len])
    for i in range(scramble_len):
        byte = body[i] ^ ord(key[(i * 7 + 11) % len(key)]) ^ body_mask[i]
        body[i] = ((byte << 4) | (byte >> 4)) & 0xFF
    image = bytes(header) + bytes(body) + data[32 + scramble_len:total_len]
    if not shuffled:
        return image
    try:
        from PIL import Image
        bitmap = Image.open(io.BytesIO(image)).convert("RGB")
    except Exception:
        return image
    strip_height = bitmap.height // 16 // 8 * 8
    if bitmap.width < 64 or strip_height < 16:
        return image
    rnd = _random(_hash(f"{key}_imip_s25", 16))
    strips = list(range(16))
    for i in range(15, 0, -1):
        j = (rnd() & 0x7FFFFFFF) % (i + 1)
        strips[i], strips[j] = strips[j], strips[i]
    result = Image.new("RGB", bitmap.size)
    result.paste(bitmap, (0, 0))
    for slot, strip in enumerate(strips):
        result.paste(bitmap.crop((0, slot * strip_height, bitmap.width, (slot + 1) * strip_height)),
                     (0, strip * strip_height))
    buffer = io.BytesIO()
    result.save(buffer, format="JPEG", quality=90)
    return buffer.getvalue()


class InitMangaWebs(Scraper):
    def __init__(self, base_url: str = "", sf: str = "", directory: str = "",
                 prefix: str = "Chapter"):
        super().__init__()
        self.url = base_url.rstrip("/") + "/"
        self.sf = sf or "initmanga"
        self.directory = (directory or "seri").strip("/")
        self.prefix = prefix or "Chapter"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Referer": self.url,
        }

    def _abs(self, url: str) -> str:
        return _clean(urljoin(self.url, url)) if url else ""

    async def search(self, query: str = ""):
        payload = await self.get(
            f"{self.url}wp-json/initlise/v1/search?term={quote(query)}&page=1",
            rjson=True, headers=self.headers)
        out = []
        for item in payload or []:
            if not isinstance(item, dict) or item.get("post_type") != "manga":
                continue
            title = BeautifulSoup(str(item.get("title") or ""), "html.parser").get_text(" ", strip=True)
            path = urlparse(str(item.get("url") or "")).path
            out.append({
                "title": " ".join(title.split()),
                "url": urljoin(self.url, path),
                "poster": _clean(str(item["thumb"])) if item.get("thumb") else None,
            })
        return out

    async def get_chapters(self, data, page: int = 1):
        results = data
        path = urlparse(str(results.get("url") or "")).path
        manga_path = path.rstrip("/")
        content = await self.get(results["url"], headers=self.headers)
        chapters = []
        if content:
            bs = BeautifulSoup(content, "html.parser")
            heading = bs.select_one("h1")
            if heading and _text(heading):
                results["title"] = _text(heading)
            if not results.get("poster"):
                meta = bs.select_one('meta[property="og:image"]')
                poster = ""
                if meta is not None and meta.get("content"):
                    poster = meta["content"]
                else:
                    poster = _img_url(bs.select_one("a.story-cover img"), self.url)
                if poster:
                    results["poster"] = self._abs(poster)

            def info_value(labels):
                box = bs.select_one("div.manga-info-details")
                if box is None:
                    return ""
                from bs4 import NavigableString
                for node in box.contents:
                    if isinstance(node, NavigableString) and node.strip().rstrip(":").lower() in labels:
                        sibling = node.next_sibling
                        while sibling is not None and not hasattr(sibling, "get_text"):
                            sibling = sibling.next_sibling
                        return _text(sibling) if sibling is not None else ""
                return ""

            author = info_value({"yazar", "author", "autor"})
            artist = info_value({"illüstratör", "illustrator", "artist", "artista"})
            status = "N/A"
            ribbon = bs.select_one("div.story-cover-wrap span.manga-status-ribbon")
            if ribbon is not None:
                for cls in ribbon.get("class") or []:
                    if cls.startswith("ribbon-"):
                        status = _status_from_key(cls[len("ribbon-"):])
                        break
            if status == "N/A":
                status_el = bs.select_one("#manga-status")
                if status_el is not None:
                    status = _status_from_key(_text(status_el).lower().replace(" ", "_"))
            genres = [_text(a) for a in bs.select("div#genre-tags a:not(.uk-disabled)")]
            summary = _text(bs.select_one("div#manga-description"))
            alt_el = bs.select_one("span#comic-othername")
            if alt_el is not None:
                alts = [a.strip() for a in re.split(r"; |, | \| | / ", _text(alt_el)) if a.strip()]
                if alts:
                    summary = (summary + "\n\nAlternative titles: " + ", ".join(alts)).strip()
            if author or artist:
                who = f"Author: {author}" if author else ""
                if artist:
                    who = (who + ", Artist: " + artist) if who else "Artist: " + artist
                summary = (who + " - " + summary) if summary else who
            results["msg"] = DEAULT_MSG_FORMAT.format(
                title=results.get("title", ""), status=status,
                genres=", ".join(g for g in genres if g) or "N/A",
                summary=" ".join(summary.split())[:200] or "N/A", url=results["url"])
            body = bs.body
            match = _POST_ID.search(body.get("class") and " ".join(body.get("class")) or "")
            post_id = match.group(1) if match else ""
            if post_id:
                pages = await self._chapter_pages(post_id)
                for item in pages:
                    slug = str(item.get("slug") or "").strip("/")
                    if not slug:
                        continue
                    locked = item.get("lock_type") not in (None, "none") and not item.get("is_purchased")
                    title = str(item.get("title") or "").strip()
                    number = str(item.get("number"))
                    if number.endswith(".0"):
                        number = number[:-2]
                    if title.lower().startswith(("bölüm", "chapter")):
                        name = title
                    else:
                        name = f"{self.prefix} {number}"
                        if title:
                            name += f" - {title}"
                    if locked:
                        name = "🔒 " + name
                    chapters.append({
                        "title": name,
                        "url": f"{self.url.rstrip('/')}{manga_path}/{slug}/",
                        "group": "",
                    })
                chapters.reverse()
        results["chapters"] = chapters
        return results

    async def _chapter_pages(self, manga_id: str) -> list:
        collected = []
        page = 1
        while page <= 20:
            payload = await self.get(
                f"{self.url}wp-json/initmanga/v1/chapters?manga_id={manga_id}&per_page=50&paged={page}",
                rjson=True, headers=self.headers)
            if not isinstance(payload, dict):
                break
            items = payload.get("items") or []
            collected.extend(i for i in items if isinstance(i, dict))
            if page >= (payload.get("total_pages") or 1):
                break
            page += 1
        return collected

    def iter_chapters(self, data, page: int = 1):
        if not data or "chapters" not in data:
            return []
        rows = [{
            "title": card.get("title", ""),
            "url": card.get("url", ""),
            "group": card.get("group", ""),
            "manga_title": data.get("title", ""),
            "poster": data.get("poster"),
        } for card in data["chapters"] if card.get("url")]
        return rows[(page - 1) * 60:page * 60] if page != 1 else rows

    @staticmethod
    def _script_contents(bs) -> list:
        out = []
        for script in bs.select("script"):
            src = script.get("src") or ""
            if "base64," in src:
                try:
                    out.append(base64.b64decode(src.split("base64,", 1)[1]).decode("utf-8", "replace"))
                    continue
                except Exception:
                    pass
            out.append(script.get_text())
        return out

    @staticmethod
    def _object_literal(text: str):
        start, end = text.find("{"), text.rfind("}")
        if start < 0 or end < start:
            return None
        try:
            return json.loads(text[start:end + 1])
        except ValueError:
            return None

    def _fragment_pages(self, html: str, base_url: str) -> list:
        soup = BeautifulSoup(html, "html.parser")
        out = []
        for element in soup.select("img, canvas[data-enc]"):
            if element.name == "canvas":
                raw = base64.b64decode(element.get("data-enc") or "")
                url = raw[::-1].decode("utf-8", "replace")
                if url:
                    out.append(urljoin(base_url, url))
            else:
                url = _img_url(element, base_url)
                if url:
                    out.append(url)
        return [self._abs(u) if not u.startswith("http") else _clean(u) for u in out]

    async def get_pictures(self, url, data=None):
        content = await self.get(url, headers={**self.headers, "Accept": "text/html,*/*"})
        if not content:
            return []
        bs = BeautifulSoup(content, "html.parser")
        if bs.select_one("div.lock-card") is not None:
            return []
        scripts = self._script_contents(bs)
        gallery = bs.select_one("div.imip-protected-gallery")
        if gallery is not None:
            return await self._vault_pictures(gallery, scripts, url)
        payload = None
        for text in scripts:
            if '"ciphertext"' in text:
                payload = self._object_literal(text)
                if payload:
                    break
        if payload is None:
            out = []
            for img in bs.select("div#chapter-content > img"):
                value = _img_url(img, url)
                if value:
                    out.append(self._abs(value))
            return out
        meta = None
        for text in scripts:
            if '"decryption_key"' in text:
                meta = self._object_literal(text)
                if meta:
                    break
        salt = payload.get("salt")
        if salt:
            passphrase = base64.b64decode((meta or {}).get("decryption_key") or "").decode("utf-8", "replace")
            key = hashlib.pbkdf2_hmac("sha512", passphrase.encode(), bytes.fromhex(str(salt)), 999, 32)
        else:
            key = await self._chapter_key(payload, (meta or {}).get("nonce"), url)
            if key is None:
                return []
        try:
            from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
            from cryptography.hazmat.primitives import padding
            decryptor = Cipher(
                algorithms.AES(key),
                modes.CBC(bytes.fromhex(str(payload.get("iv") or "")))).decryptor()
            padded = decryptor.update(base64.b64decode(payload.get("ciphertext") or "")) + decryptor.finalize()
            plain = padding.PKCS7(128).unpadder()
            text = (plain.update(padded) + plain.finalize()).decode("utf-8", "replace")
        except Exception:
            return []
        return self._fragment_pages(text, url)

    async def _chapter_key(self, payload: dict, nonce, chapter_url: str):
        attempt = {}

        async def call(token: str, use_nonce: bool):
            headers = {**self.headers, "Referer": chapter_url, "Content-Type": "application/json"}
            if use_nonce and nonce:
                headers["X-WP-Nonce"] = str(nonce)
            body = {
                "chapter_id": payload.get("cid"),
                "epoch": payload.get("e"),
                "grant": payload.get("g"),
                "verdict": "pass",
                "score": 0,
                "codes": [],
                "challenge_token": token,
            }
            return await self.post(
                f"{self.url}wp-json/initmanga/v1/chapter-key",
                json=body, rjson=True, headers=headers)

        result = await call("", True)
        if isinstance(result, dict) and result.get("code") == "imc_challenge_required" \
                and (result.get("data") or {}).get("token"):
            await asyncio.sleep(0.5)
            attempt["token"] = result["data"]["token"]
            result = await call(attempt["token"], True)
        if isinstance(result, dict) and result.get("code") == "rest_cookie_invalid_nonce" and nonce:
            result = await call(attempt.get("token", ""), False)
        if isinstance(result, dict) and result.get("key"):
            try:
                return bytes.fromhex(str(result["key"]))
            except ValueError:
                return None
        return None

    async def _vault_pictures(self, gallery, scripts: list, chapter_url: str) -> list:
        vault = None
        for text in scripts:
            if "admin-ajax" in text and '"nonce"' in text:
                vault = self._object_literal(text)
                if vault:
                    break
        if not vault:
            return []
        chapter_id = gallery.get("data-cid") or ""
        form = {
            "action": "imip_gate_unlock",
            "cid": chapter_id,
            "nonce": vault.get("nonce") or "",
            "tok": vault.get("tok") or "",
            "p": _proof(str(vault.get("tok") or ""), chapter_id),
            "e": gallery.get("data-e") or "0",
            "g": gallery.get("data-g") or "",
        }
        gate = await self.post(str(vault.get("url") or ""), data=form, rjson=True,
                               headers={**self.headers, "Referer": chapter_url})
        data = gate.get("data") if isinstance(gate, dict) else None
        if not isinstance(data, dict):
            return []
        try:
            key, urls = _unlock(data, str(vault.get("tok") or ""), chapter_id)
        except Exception:
            return []
        out = []
        for image_url in urls:
            if not isinstance(image_url, str) or not image_url:
                continue
            full = self._abs(image_url)
            raw = await self._fetch_bytes(full)
            if raw is None:
                continue
            plain = _imip_decrypt(raw, key)
            out.append(_store(plain) if plain else full)
        return out

    async def _fetch_bytes(self, url: str):
        def send():
            return self.session.get(url, headers={**self.headers, "Referer": self.url}, timeout=60)

        try:
            resp = await asyncio.to_thread(send)
        except Exception:
            return None
        if resp is None or resp.status_code != 200:
            return None
        return resp.content
