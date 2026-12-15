from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message
from src.redis_client import r


class BanMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        user = data.get("event_from_user")
        if user and await r.sismember("banned", user.id):
            if isinstance(event, Message) and await r.set(f"ban_note:{user.id}", 1, nx=True, ex=3600):
                await event.answer("Доступ к боту ограничен.")
            return
        return await handler(event, data)


class ThrottleMiddleware(BaseMiddleware):
    def __init__(self, interval_ms: int = 600):
        self.interval_ms = interval_ms

    async def __call__(self, handler, event, data):
        user = data.get("event_from_user")
        if user is None or (isinstance(event, Message) and (
                event.media_group_id or event.successful_payment
                or event.photo or event.video or event.video_note)):
            return await handler(event, data)
        if not await r.set(f"thr:{user.id}", 1, nx=True, px=self.interval_ms):
            if isinstance(event, CallbackQuery):
                await event.answer()
            return
        return await handler(event, data)