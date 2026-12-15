from aiogram import Bot, Router, F
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from src.config import settings
from src.redis_client import r
from src.states import StateMenu
from src.db.models import ReactionType
from src.db.db_queries import UserQueries
from src.db.report_queries import ReportQueries, REPORT_BAN_THRESHOLD
from src.keyboards import report_kb, check_profiles_kb, likes_kb
from src.utils import next_profile, process_reaction
from src.handlers.likes import show_next_like
from src.validation.validation import UserIdMiddleware

router = Router()
router.message.middleware(UserIdMiddleware())
REASONS = ["🔞 Неприличное", "🤖 Спам / реклама", "🎭 Фейк", "👶 Несовершеннолетний", "Другое"]


@router.message(F.text == "🚩", StateFilter(StateMenu.check_profiles, StateMenu.check_likes))
async def start_report(message: Message, state: FSMContext):
    await state.update_data(report_back=await state.get_state())
    await state.set_state(StateMenu.report_reason)
    await message.answer("Что не так с анкетой?", reply_markup=report_kb)


@router.message(StateMenu.report_reason, F.text.in_(REASONS + ["Отмена"]))
async def finish_report(message: Message, state: FSMContext, bot: Bot, tg_user_id: int):
    data = await state.get_data()
    back, target = data.get("report_back"), data.get("current_id")
    await state.set_state(back)
    in_feed = back == StateMenu.check_profiles.state

    if message.text == "Отмена":
        await message.answer("Ок", reply_markup=check_profiles_kb if in_feed else likes_kb)
        return

    me = await UserQueries.get_user_id(tg_user_id)
    if me and target:
        count = await ReportQueries.add(me, target, message.text)
        await process_reaction(bot, state, me, target, ReactionType.DISLIKE)  # больше не покажем
        if count is not None:
            offender = await UserQueries.get_by_id(target)
            note = f"🚩 Жалоба №{count} на tg_id {offender.tg_id}: {message.text}"
            if count >= REPORT_BAN_THRESHOLD and not offender.is_banned:
                await UserQueries.set_banned(offender.tg_id, True)
                await r.sadd("banned", offender.tg_id)
                note += f"\n⛔ Автобан. Снять: /unban {offender.tg_id}"
            else:
                note += f"\nЗабанить: /ban {offender.tg_id}"
            await bot.send_message(settings.admin_id, note)

    await message.answer("Спасибо, жалоба отправлена 🙏")
    if in_feed:
        await next_profile(message, state, bot, tg_user_id)
    else:
        await show_next_like(message, state, bot, tg_user_id)


@router.message(StateMenu.report_reason)
async def report_other(message: Message):
    await message.answer("Выбери причину кнопкой 👇", reply_markup=report_kb)