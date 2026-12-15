from datetime import datetime, timedelta, timezone
from aiogram import Router, F
from aiogram.filters import Command, CommandObject
from aiogram.types import Message
from sqlalchemy import func, select
from src.config import settings
from src.redis_client import r
from src.db.database import async_session
from src.db.models import Action, Report, User
from src.db.db_queries import UserQueries

router = Router()
router.message.filter(F.from_user.id == settings.admin_id)


async def _target(message: Message, command: CommandObject) -> int | None:
    if not command.args or not command.args.strip().isdigit():
        await message.answer(f"Использование: /{command.command} <tg_id>")
        return None
    return int(command.args)


@router.message(Command("ban"))
async def ban(message: Message, command: CommandObject):
    if (tg := await _target(message, command)) is None:
        return
    ok = await UserQueries.set_banned(tg, True)
    await r.sadd("banned", tg)
    await message.answer("Забанен" if ok else "Профиля нет, добавлен только в бан-лист")


@router.message(Command("unban"))
async def unban(message: Message, command: CommandObject):
    if (tg := await _target(message, command)) is None:
        return
    await UserQueries.set_banned(tg, False)
    await r.srem("banned", tg)
    await message.answer("Разбанен")


@router.message(Command("stats"))
async def stats(message: Message):
    now = datetime.now(timezone.utc)
    day = now - timedelta(days=1)
    async with async_session() as s:
        count = lambda q: s.scalar(q)
        total = await count(select(func.count()).select_from(User))
        new24 = await count(select(func.count()).select_from(Action).where(Action.created_at > day))
        prem = await count(select(func.count()).select_from(User).where(User.premium_until > now))
        banned = await count(select(func.count()).select_from(User).where(User.is_banned.is_(True)))
        reports = await count(select(func.count()).select_from(Report).where(Report.created_at > day))
    await message.answer(f"Пользователей: {total}\nPremium: {prem}\nЗабанено: {banned}\n"
                         f"Реакций за 24ч: {new24}\nЖалоб за 24ч: {reports}")