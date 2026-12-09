from aiogram import Router, F
from src.db.db_queries import UserQueries, add_to_seen_ids_table
from src.states import StateMenu
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from src.keyboards import check_profiles_kb
from src.utils import add_reaction, get_next_profile, get_ten_profiles, add_reaction_get_profile
from src.validation.validation import UserIdMiddleware, build_media_group, media_list

router = Router()

router.message.middleware(UserIdMiddleware())





@router.message(StateMenu.check_profiles, F.text == "❤️")
async def cmd_like(message: Message, state: FSMContext, tg_user_id: int):
    await add_reaction_get_profile(message=message, state=state, tg_id=tg_user_id, reaction_type="like")


@router.message(StateMenu.check_profiles, F.text == "👎")
async def cmd_dislike(message: Message, state: FSMContext, tg_user_id: int):
    await add_reaction_get_profile(message=message, state=state, tg_id=tg_user_id, reaction_type="dislike")


@router.message(StateMenu.check_profiles, F.text == "💌")
async def cmd_like_and_message(message: Message, state: FSMContext, tg_user_id: int):
    await message.answer("Введите сообщение, которое вы хотите отправить пользователю:")
    await add_reaction_get_profile(message=message, state=state, tg_id=tg_user_id, reaction_type="like_and_message", message_for_user=message.text)

