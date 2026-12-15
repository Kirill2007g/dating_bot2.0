from html import escape
from aiogram import Bot, Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from src.states import StateMenu
from src.db.models import ReactionType
from src.db.db_queries import UserQueries
from src.db.actionqueries import ActionQueries
from src.keyboards import likes_kb, likes_prompt_kb, menu_kb
from src.utils import send_profile, process_reaction
from src.validation.validation import UserIdMiddleware

router = Router()
router.message.middleware(UserIdMiddleware())


async def show_next_like(message: Message, state: FSMContext, bot: Bot, tg_id: int):
    me = await UserQueries.get_user_id(tg_id)
    action = await ActionQueries.get_next_pending_like(me) if me else None
    if action is None:
        await state.set_state(StateMenu.menu)
        await message.answer("Лайков больше нет. Жми «Смотреть анкеты» 🔥", reply_markup=menu_kb)
        return
    await state.set_state(StateMenu.check_likes)
    await state.update_data(current_id=action.from_user_id)
    extra = f"\n\n💌 {escape(action.message)}" if action.message else ""
    await send_profile(bot, tg_id, action.from_user, reply_markup=likes_kb, extra=extra)


@router.message(StateMenu.likes_prompt, F.text == "👀 Показать")
async def likes_show(message: Message, state: FSMContext, bot: Bot, tg_user_id: int):
    await show_next_like(message, state, bot, tg_user_id)


@router.message(StateMenu.likes_prompt, F.text == "🙈 Не сейчас")
async def likes_later(message: Message, state: FSMContext):
    await state.set_state(StateMenu.menu)
    await message.answer("Ок, лайки сохранены. Лента откроется, когда посмотришь их 😉",
                         reply_markup=menu_kb)


@router.message(StateMenu.likes_prompt)
async def likes_prompt_other(message: Message):
    await message.answer("Выбери кнопкой 👇", reply_markup=likes_prompt_kb)


@router.message(StateMenu.check_likes, F.text.in_({"❤️", "👎"}))
async def like_reaction(message: Message, state: FSMContext, bot: Bot, tg_user_id: int):
    liker = (await state.get_data()).get("current_id")
    me = await UserQueries.get_user_id(tg_user_id)
    if liker and me:
        reaction = ReactionType.LIKE if message.text == "❤️" else ReactionType.DISLIKE
        await process_reaction(bot, state, me, liker, reaction)   # ❤️ в ответ = матч
    await show_next_like(message, state, bot, tg_user_id)


@router.message(StateMenu.check_likes, F.text == "💤")
async def likes_sleep(message: Message, state: FSMContext):
    await state.set_state(StateMenu.menu)
    await message.answer("Вы вернулись в главное меню.", reply_markup=menu_kb)