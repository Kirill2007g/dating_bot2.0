import asyncio
import json
from pathlib import Path

from aiogram import Bot
from aiogram.exceptions import TelegramRetryAfter
from aiogram.types import FSInputFile

from src.config import settings

EXTS = {".jpg", ".jpeg", ".png", ".jfif"}


async def main():
    bot = Bot(token=settings.bot_token.get_secret_value())
    pool: dict[str, list[str]] = {"male": [], "female": []}

    for gender in pool:
        files = [p for p in sorted(Path("photos", gender).iterdir()) if p.suffix.lower() in EXTS]
        for i, path in enumerate(files, 1):
            while True:
                try:
                    # admin must have pressed /start in the bot before
                    msg = await bot.send_photo(settings.admin_id, FSInputFile(path))
                    break
                except TelegramRetryAfter as e:
                    await asyncio.sleep(e.retry_after + 1)
            pool[gender].append(msg.photo[-1].file_id)
            print(f"{gender} {i}/{len(files)}")
            await asyncio.sleep(1.1)  # per-chat rate limit

    Path("media_pool.json").write_text(json.dumps(pool, indent=2))
    await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())