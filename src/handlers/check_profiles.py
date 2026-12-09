from aiogram import Router, F
from src.states import StateMenu
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from src.utils import add_reaction_get_profile
from src.keyboards import menu_kb
from src.validation.validation import UserIdMiddleware

router = Router()

router.message.middleware(UserIdMiddleware())





@router.message(StateMenu.check_profiles, F.text == "❤️")
async def cmd_like(message: Message, state: FSMContext, tg_user_id: int):
    await add_reaction_get_profile(
        message=message,
        state=state,
        tg_id=tg_user_id,
        reaction_type="like")


@router.message(StateMenu.check_profiles, F.text == "👎")
async def cmd_dislike(message: Message, state: FSMContext, tg_user_id: int):
    await add_reaction_get_profile(
        message=message,
        state=state,
        tg_id=tg_user_id,
        reaction_type="dislike")


@router.message(StateMenu.check_profiles, F.text == "💌")
async def cmd_like_and_message(message: Message, state: FSMContext, tg_user_id: int):
    await state.set_state(StateMenu.waiting_for_message)
    await message.answer("Введите сообщение, которое вы хотите отправить пользователю:")
    

@router.message(StateMenu.waiting_for_message, F.text)
async def process_message(message: Message, state: FSMContext, tg_user_id: int):
    await state.set_state(StateMenu.check_profiles)
    await message.answer("Ваше сообщение отправлено вместе с лайком!")
    await add_reaction_get_profile(
        message=message,
        state=state,
        tg_id=tg_user_id,
        reaction_type="like_and_message",
        message_for_user=message.text)

@router.message(StateMenu.check_profiles, F.text == "💤")
async def cmd_sleep(message: Message, state: FSMContext, tg_user_id: int):
    await state.set_state(StateMenu.menu)
    await message.answer("Вы вернулись в главное меню.", reply_markup=menu_kb)
    await message.answer(
            "1. Смотреть анкеты\n" 
            "2. Мой профиль\n" 
            "3. Настройки\n" 
            "4. Заполнить анкету заново\n")