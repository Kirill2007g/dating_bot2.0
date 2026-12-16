import asyncio
import sys

from sqlalchemy import text

from src.db import models  # noqa: F401
from src.db.database import Base, engine


async def init_db(reset: bool = False):
    async with engine.begin() as conn:
        if reset:
            await conn.execute(text("DROP TABLE IF EXISTS user_media CASCADE"))
            await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    print("Таблицы созданы" + (" (с полным сбросом)" if reset else ""))


if __name__ == "__main__":
    asyncio.run(init_db(reset="--reset" in sys.argv))