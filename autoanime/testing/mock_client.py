"""In-memory Telegram client that records every call.

Lets the whole bot flow run without API_ID / API_HASH / BOT_TOKEN:
search → download → 5 encodes → upload → caption + quality buttons →
button callback / deep link → file delivered.
"""

from __future__ import annotations

from datetime import datetime, timezone


class MockUser:
    def __init__(self, user_id: int = 999, first_name: str = "Tester",
                 username: str = "tester", is_bot: bool = False):
        self.id = user_id
        self.first_name = first_name
        self.username = username
        self.is_bot = is_bot


class MockChat:
    def __init__(self, chat_id: int, chat_type: str = "private", title: str | None = None,
                 username: str | None = None, invite_link: str | None = None):
        self.id = chat_id
        self.type = chat_type
        self.title = title
        self.username = username
        self.invite_link = invite_link


class MockMessage:
    def __init__(self, msg_id: int, chat: MockChat, *, text: str | None = None,
                 caption: str | None = None, from_user: MockUser | None = None,
                 reply_markup=None, kind: str = "text", media_path: str | None = None):
        self.id = msg_id
        self.chat = chat
        self.text = text
        self.caption = caption
        self.from_user = from_user
        self.reply_markup = reply_markup
        self.kind = kind
        self.media_path = media_path
        self.photo = None
        self.video = None
        self.document = None
        self.date = datetime.now(timezone.utc)
        if kind in ("video", "document", "photo"):
            media = type("MockMedia", (), {"file_id": f"mock_file_{msg_id}", "file_unique_id": f"mock_u_{msg_id}"})()
            setattr(self, kind, media)


class MockCallbackQuery:
    def __init__(self, data: str, from_user: MockUser, message: MockMessage,
                 cb_id: str = "cb_1"):
        self.id = cb_id
        self.data = data
        self.from_user = from_user
        self.message = message
        self.answers: list[tuple[str | None, bool]] = []

    async def answer(self, text: str | None = None, show_alert: bool = False) -> bool:
        self.answers.append((text, show_alert))
        return True


class MockClient:
    """Drop-in stand-in for the wzgram Client used by the handlers/services."""

    def __init__(self, user_id: int = 7000, username: str = "mock_bot"):
        self._me = MockUser(user_id, "Mock Bot", username, is_bot=True)
        self._next_id = 100
        self.sent: list[MockMessage] = []
        self.messages: dict[int, MockMessage] = {}
        self.calls: list[tuple] = []
        self.copied: list[dict] = []
        self.deleted: list[tuple] = []
        self.pinned: list[tuple] = []
        self.edits: list[dict] = []
        self.chats: dict[int, MockChat] = {}
        self.members: dict[tuple[int, int], str] = {}
        self.approved_requests: list[tuple[int, int]] = []
        self.invite_links: list[tuple[int, str]] = []

    # -- channels / members (mapped channels, force-sub, poster channels) ---
    def add_channel(self, chat_id: int, title: str, username: str | None = None,
                    invite_link: str | None = None, bot_status: str = "administrator") -> MockChat:
        chat = MockChat(int(chat_id), "channel", title=title, username=username,
                        invite_link=invite_link)
        self.chats[int(chat_id)] = chat
        if username:
            self.chats[username.lower().lstrip("@")] = chat  # type: ignore[index]
        self.members[(int(chat_id), int(self._me.id))] = bot_status
        return chat

    def add_member(self, chat_id: int, user_id: int, status: str = "member") -> None:
        self.members[(int(chat_id), int(user_id))] = status

    def set_bot_status(self, chat_id: int, status: str) -> None:
        self.members[(int(chat_id), int(self._me.id))] = status

    async def get_chat(self, chat_id):
        key = chat_id.lower().lstrip("@") if isinstance(chat_id, str) and not chat_id.lstrip("-").isdigit() else chat_id
        if isinstance(key, str) and key.lstrip("-").isdigit():
            key = int(key)
        chat = self.chats.get(key)  # type: ignore[arg-type]
        if chat is None:
            raise RuntimeError(f"Peer id invalid: {chat_id}")
        self.calls.append(("get_chat", chat_id))
        return chat

    async def get_chat_member(self, chat_id, user_id):
        if user_id == "me":
            user_id = self._me.id
        self.calls.append(("get_chat_member", chat_id, user_id))
        status = self.members.get((int(chat_id), int(user_id)))
        if status is None:
            raise RuntimeError("UserNotParticipant: user is not a participant of the chat")
        return type("MockMember", (), {"status": status})()

    async def create_chat_invite_link(self, chat_id, **kw):
        link = f"https://t.me/+mock{int(chat_id)}"
        self.invite_links.append((int(chat_id), link))
        chat = self.chats.get(int(chat_id))
        if chat is not None and not chat.invite_link:
            chat.invite_link = link
        return type("MockInvite", (), {"invite_link": link})()

    async def approve_chat_join_request(self, chat_id, user_id):
        self.approved_requests.append((int(chat_id), int(user_id)))
        self.members[(int(chat_id), int(user_id))] = "member"
        return True

    # -- helpers ------------------------------------------------------------
    def _new_message(self, chat_id: int, **kw) -> MockMessage:
        self._next_id += 1
        chat = MockChat(int(chat_id),
                        "private" if int(chat_id) > 0 else "channel")
        msg = MockMessage(self._next_id, chat, **kw)
        self.messages[msg.id] = msg
        self.sent.append(msg)
        return msg

    def find(self, chat_id: int, **match) -> list[MockMessage]:
        out = []
        for m in self.sent:
            if m.chat.id != int(chat_id):
                continue
            if all(getattr(m, k, None) == v for k, v in match.items()):
                out.append(m)
        return out

    # -- client surface -----------------------------------------------------
    async def get_me(self) -> MockUser:
        return self._me

    async def resolve_peer(self, peer):
        return peer

    async def send_message(self, chat_id=None, text=None, reply_markup=None,
                           reply_to_message_id=None, **kw) -> MockMessage:
        self.calls.append(("send_message", chat_id))
        return self._new_message(chat_id, text=str(text or ""), reply_markup=reply_markup)

    async def send_rich_message(self, chat_id=None, rich_message=None,
                                reply_markup=None, **kw) -> MockMessage:
        self.calls.append(("send_rich_message", chat_id))
        return self._new_message(chat_id, text=str(rich_message), reply_markup=reply_markup)

    async def edit_message_text(self, chat_id=None, message_id=None, text=None,
                                rich_message=None, reply_markup=None, **kw):
        self.calls.append(("edit_message_text", chat_id, message_id))
        msg = self.messages.get(message_id)
        body = str(rich_message if rich_message is not None else (text or ""))
        if msg is not None:
            msg.text = body
            if reply_markup is not None:
                msg.reply_markup = reply_markup
            self.edits.append({"chat_id": chat_id, "message_id": message_id,
                               "text": body, "reply_markup": reply_markup})
            return msg
        fake = MockMessage(int(message_id or 0), MockChat(int(chat_id or 0)), text=body)
        self.edits.append({"chat_id": chat_id, "message_id": message_id,
                           "text": body, "reply_markup": reply_markup})
        return fake

    async def send_photo(self, chat_id, photo, caption: str = "", reply_markup=None, **kw):
        self.calls.append(("send_photo", chat_id, str(photo)))
        return self._new_message(chat_id, caption=str(caption or ""), reply_markup=reply_markup,
                                 kind="photo", media_path=str(photo))

    async def send_video(self, chat_id, video, caption: str = "", thumb=None,
                         reply_markup=None, progress=None, **kw):
        self.calls.append(("send_video", chat_id, str(video)))
        self._simulate_progress(progress, str(video))
        return self._new_message(chat_id, caption=str(caption or ""), reply_markup=reply_markup,
                                 kind="video", media_path=str(video))

    async def send_document(self, chat_id, document, caption: str = "", thumb=None,
                            reply_markup=None, progress=None, **kw):
        self.calls.append(("send_document", chat_id, str(document)))
        self._simulate_progress(progress, str(document))
        return self._new_message(chat_id, caption=str(caption or ""), reply_markup=reply_markup,
                                 kind="document", media_path=str(document))

    @staticmethod
    def _simulate_progress(progress, path: str) -> None:
        if not progress:
            return
        try:
            progress(512 * 1024, 1024 * 1024)
            progress(1024 * 1024, 1024 * 1024)
        except Exception:  # noqa: BLE001
            pass

    async def copy_message(self, chat_id=None, from_chat_id=None, message_id=None, **kw):
        self.calls.append(("copy_message", chat_id, from_chat_id, message_id))
        src = self.messages.get(int(message_id or 0))
        self.copied.append({"to": int(chat_id or 0), "from": int(from_chat_id or 0),
                            "message_id": int(message_id or 0),
                            "path": getattr(src, "media_path", None)})
        return self._new_message(chat_id, text=f"[copy of {from_chat_id}:{message_id}]",
                                 kind=(getattr(src, "kind", "text") if src else "text"),
                                 media_path=getattr(src, "media_path", None))

    async def delete_messages(self, chat_id, message_ids, **kw):
        ids = message_ids if isinstance(message_ids, (list, tuple)) else [message_ids]
        self.calls.append(("delete_messages", chat_id, tuple(ids)))
        self.deleted.append((int(chat_id), tuple(int(i) for i in ids)))
        return True

    async def pin_chat_message(self, chat_id, message_id, **kw):
        self.calls.append(("pin_chat_message", chat_id, message_id))
        self.pinned.append((int(chat_id), int(message_id)))
        return True


class MockUserSession:
    """Fake Telethon adapter for user_session tests and the mock e2e run."""

    def __init__(self, first_channel_id: int = -100777000111):
        self.next_id = first_channel_id
        self.created: list[dict] = []
        self.promoted: list[tuple[int, str]] = []
        self.uploads: list[dict] = []
        self._msg_id = 5000

    async def create_channel(self, title: str, about: str = "") -> dict:
        cid = self.next_id
        self.next_id -= 1
        info = {"id": cid, "title": title, "username": None}
        self.created.append(info)
        return info

    async def promote_bot(self, chat_id: int, bot_username: str) -> None:
        self.promoted.append((int(chat_id), bot_username))

    async def export_invite(self, chat_id: int) -> str:
        return f"https://t.me/+anime{abs(int(chat_id))}"

    async def upload_video(self, chat_id: int, path: str, caption: str = "", thumb: str | None = None):
        self._msg_id += 1
        self.uploads.append({"chat_id": int(chat_id), "path": str(path),
                             "caption": caption, "thumb": thumb, "id": self._msg_id})
        return type("MockSessionMessage", (), {"id": self._msg_id})()

    async def close(self) -> None:
        return None
