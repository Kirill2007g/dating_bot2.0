import asyncio
import logging
import traceback
from html import escape

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.types import ErrorEvent

import src.utils  # noqa: F401  (патчит FSMContext.switch)
from src.config import settings
from src.db.db_queries import UserQueries
from src.handlers import (admin, check_profiles, edit_anketa, fallback, likes,
                          menu, registration, reports, settings_)
from src.middlewares import BanMiddleware, ThrottleMiddleware
from src.redis_client import r

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger(__name__)

bot = Bot(token=settings.bot_token.get_secret_value())
dp = Dispatcher(storage=RedisStorage.from_url(settings.redis_url))

for obs in (dp.message, dp.callback_query, dp.pre_checkout_query):
    obs.outer_middleware(BanMiddleware())
dp.message.outer_middleware(ThrottleMiddleware())
dp.callback_query.outer_middleware(ThrottleMiddleware())

dp.include_router(admin.router)
dp.include_router(settings_.router)
dp.include_router(registration.router)
dp.include_router(likes.router)
dp.include_router(reports.router)
dp.include_router(check_profiles.router)
dp.include_router(edit_anketa.router_media)
dp.include_router(edit_anketa.router)
dp.include_router(menu.router)
dp.include_router(fallback.router)  # строго последним


@dp.errors()
async def on_error(event: ErrorEvent):
    exc = event.exception
    log.exception("Unhandled error", exc_info=exc)
    if await r.set(f"err:{type(exc).__name__}", 1, nx=True, ex=60):
        tb = "".join(traceback.format_exception(exc))[-3000:]
        try:
            await bot.send_message(
                settings.admin_id,
                f"⚠️ <b>{escape(type(exc).__name__)}</b>\n<pre>{escape(tb)}</pre>",
                parse_mode="HTML",
            )
        except Exception:
            log.exception("admin notify failed")
    return True


async def on_startup():
    banned = await UserQueries.banned_tg_ids()
    if banned:
        await r.sadd("banned", *banned)
    log.info("Bot started")


async def main():
    dp.startup.register(on_startup)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())