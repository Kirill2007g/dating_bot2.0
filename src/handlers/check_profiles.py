from aiogram import Bot, Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from src.states import StateMenu
from src.db.models import ReactionType
from src.db.db_queries import UserQueries
from src.utils import next_profile, process_reaction, like_limit_reached
from src.keyboards import check_profiles_kb, cancel_kb, menu_kb
from src.validation.validation import UserIdMiddleware, clean_text

router = Router()
router.message.middleware(UserIdMiddleware())

LIMIT_TEXT = (
    "Лимит лайков на сегодня исчерпан (30 в сутки) 😔\n"
    "Premium снимает лимит. Можешь продолжить с 👎 или вернуться завтра."
)


@router.message(StateMenu.check_profiles, F.text.in_({"❤️", "👎"}))
async def react(message: Message, state: FSMContext, bot: Bot, tg_user_id: int):
    me = await UserQueries.get_profile(tg_user_id)
    if me is None:
        return
    target = (await state.get_data()).get("current_id")
    if target:
        if message.text == "❤️":
            if not me.is_premium and await like_limit_reached(tg_user_id):
                await message.answer(LIMIT_TEXT)
                return
            reaction = ReactionType.LIKE
        else:
            reaction = ReactionType.DISLIKE
        await process_reaction(bot, state, me.id, target, reaction)
    await next_profile(message, state, bot, tg_user_id)


@router.message(StateMenu.check_profiles, F.text == "💌")
async def ask_message(message: Message, state: FSMContext):
    await state.set_state(StateMenu.waiting_for_message)
    await message.answer("Напиши сообщение (до 500 символов)", reply_markup=cancel_kb)


@router.message(StateMenu.waiting_for_message, F.text)
async def send_with_message(message: Message, state: FSMContext, bot: Bot, tg_user_id: int):
    # 1. Отмена: возвращаемся к той же анкете
    if message.text == "Отмена":
        await state.set_state(StateMenu.check_profiles)
        await message.answer("Ок", reply_markup=check_profiles_kb)
        return

    
    text = await clean_text(message.text)
    if not text or len(text) > 500:
        await message.answer("Сообщение пустое или длиннее 500 символов")
        return

    me = await UserQueries.get_profile(tg_user_id)
    if me is None:
        return
    target = (await state.get_data()).get("current_id")

    
    await state.set_state(StateMenu.check_profiles)

    
    if not me.is_premium and await like_limit_reached(tg_user_id):
        await message.answer(LIMIT_TEXT, reply_markup=check_profiles_kb)
        return

    
    if target:
        await process_reaction(bot, state, me.id, target, ReactionType.LIKE_AND_MESSAGE, text)
        await message.answer("Лайк с сообщением отправлен 💌")
    await next_profile(message, state, bot, tg_user_id)


@router.message(StateMenu.check_profiles, F.text == "💤")
async def sleep(message: Message, state: FSMContext):
    await state.set_state(StateMenu.menu)
    await message.answer("Вы вернулись в главное меню.", reply_markup=menu_kb)