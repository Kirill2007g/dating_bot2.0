from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, ReplyKeyboardRemove

from src.db.db_queries import UserQueries
from src.keyboards import anketa_kb, menu_kb, settings_keyboard
from src.states import StateMenu
from src.utils import likes_gate, next_profile, send_profile
from src.validation.validation import UserIdMiddleware

router = Router()
router.message.middleware(UserIdMiddleware())


@router.message(StateMenu.menu, ~F.text.startswith("/"))  # команды не глотаем
async def menu(message: Message, state: FSMContext, tg_user_id: int, bot: Bot):
    if not message.text:
        return
    me = await UserQueries.get_profile(tg_user_id)
    if me is None:
        await state.clear()
        await message.answer("Анкеты нет, нажми /start", reply_markup=ReplyKeyboardRemove())
        return

    if message.text == "Смотреть анкеты":
        if not me.is_active:
            await message.answer("Твоя анкета скрыта. Включи её в «Настройках», чтобы смотреть других.")
            return
        if not me.is_premium and await likes_gate(message, state, me):
            return
        await state.set_state(StateMenu.check_profiles)
        await state.update_data(queue=[])
        await next_profile(message, state, bot, tg_user_id)

    elif message.text == "Мой профиль":
        status = f"\n\n💎 Premium до {me.premium_until:%d.%m.%Y}" if me.is_premium else ""
        status += "\n⏸ Анкета скрыта" if not me.is_active else ""
        await send_profile(bot, tg_user_id, me, reply_markup=menu_kb, extra=status)

    elif message.text == "Настройки":
        await state.set_state(StateMenu.settings)
        await message.answer("Настройки:", reply_markup=settings_keyboard(me.is_active))

    elif message.text == "Изменить анкету":
        await message.answer("Выберите одно из:", reply_markup=anketa_kb)
        await state.set_state(StateMenu.anketa)

    else:
        await message.answer("Выбери действие кнопкой 👇", reply_markup=menu_kb)