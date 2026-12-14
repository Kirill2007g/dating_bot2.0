from aiogram import F, Router, Bot
from aiogram.fsm.context import FSMContext
from aiogram.types import Message


from src.validation.validation import (
    UserIdMiddleware,
    build_media_group,
    media_list,
    LoggingMiddleware
)
from src.db.db_queries import (
    add_to_seen_ids_table,
    UserQueries,
)
from src.keyboards import (
    anketa_kb,
    check_profiles_kb,
    menu_kb,
    settings_kb,

)

from src.states import StateMenu
from src.utils import next_profile
router = Router()
router.message.middleware(UserIdMiddleware())
# router.message.middleware(LoggingMiddleware())


@router.message(StateMenu.menu)
async def menu(message: Message, state: FSMContext, tg_user_id: int, bot: Bot):
    if not message.text:
        return


    if message.text == "Смотреть анкеты":
        await state.set_state(StateMenu.check_profiles)
        await state.update_data(queue=[])
        await next_profile(message, state, bot, tg_user_id)  


    if message.text == "Мой профиль":
        if message.from_user is None:
            return
        profile_text = await UserQueries.get_show_form(tg_user_id)
        profile_media = await UserQueries.get_profile_media(tg_user_id)
        if profile_media:
            _media_list = await media_list(profile_media)
            media_group = build_media_group(_media_list)
            if media_group:
                await message.answer_media_group(media_group)
        if profile_text is not None:
            name, age, city, description = profile_text
            await message.answer(f"{name}, {age}, {city}\n{description}", reply_markup=menu_kb)


    if message.text == "Настройки":
        await message.answer(
        "1. Купить Премиум\n"
        "2. Написать в поддержку\n"
        "3. Назад\n", reply_markup=settings_kb)
        await state.set_state(StateMenu.settings)


    if message.text == "Заполнить анкету заново":
        await message.answer("Выберите одно из:", reply_markup=anketa_kb)
        await state.set_state(StateMenu.anketa)


