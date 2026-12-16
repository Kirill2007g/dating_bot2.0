import asyncio
import json
import re
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware, Bot
from aiogram.filters import BaseFilter
from aiogram.types import InputMediaPhoto, InputMediaVideo, Message, TelegramObject

from src.db.db_queries import check_city_in_db, save_in_city_mapping
from src.redis_client import r
from src.validation.text_filters import LINK_PATTERNS, SOCIAL_PATTERNS
from src.validation.validation_queries import validate_city_geopy

MAX_MEDIA = 3
MIN_AGE, MAX_AGE = 18, 99
CITY_TTL = 60 * 60 * 24 * 30
CITY_RE = re.compile(r"[^\W\d_]+(?:[ \-][^\W\d_]+)*")
ALL_PATTERNS = (*LINK_PATTERNS, *SOCIAL_PATTERNS)


class IsValidName(BaseFilter):
    async def __call__(self, message: Message) -> bool:
        text = message.text
        return bool(text) and text.isalpha() and len(text) <= 20


class IsValidAge(BaseFilter):
    async def __call__(self, message: Message) -> bool:
        text = message.text
        return bool(text) and text.isdecimal() and MIN_AGE <= int(text) <= MAX_AGE


async def resolve_city(text: str) -> str | None:
    """Возвращает нормализованное название города или None.
    Redis -> Postgres (city_mapping) -> Nominatim."""
    city = text.strip()
    if not city or len(city) > 100 or not CITY_RE.fullmatch(city):
        return None
    key = f"city:{city.lower()}"

    cached = await r.get(key)
    if cached:
        return json.loads(cached)["resolved_name"]

    name = await check_city_in_db(city)
    if not name:
        location = await validate_city_geopy(city)
        if not location:
            return None
        name = location.raw.get("name") or location.address.split(",")[0]
        await save_in_city_mapping(city, name)

    await r.set(key, json.dumps({"resolved_name": name}), ex=CITY_TTL)
    return name


class IsValidCity(BaseFilter):
    """Возвращает {"city_name": ...}, aiogram передаст это в хендлер как kwarg."""
    async def __call__(self, message: Message):
        if not message.text:
            return False
        name = await resolve_city(message.text)
        return {"city_name": name} if name else False


async def clean_text(text: str) -> str:
    for pattern in ALL_PATTERNS:
        text = pattern.sub("", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


async def is_valid_description(message: Message) -> bool | str:
    if not message.text:
        await message.answer("Напиши описание текстом")
        return False
    description = await clean_text(message.text)
    if not description:
        await message.answer("После удаления ссылок и соцсетей текст пустой, напиши о себе")
        return False
    if len(description) > 1000:
        await message.answer("Вы превысили лимит в 1000 символов")
        return False
    return description


def _normalize(item) -> tuple[str, str]:
    if isinstance(item, dict):
        kind, file_id = item.get("type") or item.get("media_type"), item["file_id"]
    else:
        kind, file_id = item.media_type, item.file_id
    kind = str(getattr(kind, "value", kind)).lower()
    return ("circle" if kind == "video_note" else kind), file_id


async def send_media(bot: Bot, chat_id: int, items: list) -> None:
    """Фото/видео: одно отдельным сообщением, 2+ альбомом. Кружки всегда отдельно
    (в альбомах они не поддерживаются, а альбом из 1 элемента Telegram отклоняет)."""
    normalized = [_normalize(i) for i in items]
    album = [(k, f) for k, f in normalized if k in ("photo", "video")][:10]
    if len(album) == 1:
        kind, file_id = album[0]
        await (bot.send_photo if kind == "photo" else bot.send_video)(chat_id, file_id)
    elif album:
        await bot.send_media_group(chat_id, [
            InputMediaPhoto(media=f) if k == "photo" else InputMediaVideo(media=f)
            for k, f in album
        ])
    for kind, file_id in normalized:
        if kind == "circle":
            await bot.send_video_note(chat_id, file_id)


class AlbumMiddleware(BaseMiddleware):
    def __init__(self, latency: float = 0.2):
        self.latency = latency
        self.album_data: dict[str, list[Message]] = {}

    async def __call__(
        self,
        handler: Callable[[Message, dict[str, Any]], Awaitable[Any]],
        event: Message,
        data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message):
            return await handler(event, data)

        if not event.media_group_id:
            if event.photo or event.video or event.video_note:
                data["user_media"] = self._extract_media([event])
            return await handler(event, data)

        try:
            self.album_data[event.media_group_id].append(event)
            return
        except KeyError:
            self.album_data[event.media_group_id] = [event]
            await asyncio.sleep(self.latency)
            album_messages = self.album_data.pop(event.media_group_id)
            data["user_media"] = self._extract_media(album_messages)
        return await handler(event, data)

    @staticmethod
    def _extract_media(messages: list[Message]) -> list[dict]:
        user_media = []
        for msg in messages:
            if msg.photo:
                user_media.append({"media_type": "PHOTO", "file_id": msg.photo[-1].file_id})
            elif msg.video:
                user_media.append({"media_type": "VIDEO", "file_id": msg.video.file_id})
            elif msg.video_note:
                user_media.append({"media_type": "VIDEO_NOTE", "file_id": msg.video_note.file_id})
        return user_media


class UserIdMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if user is None:
            return
        data["tg_user_id"] = user.id
        return await handler(event, data)