from src.db.db_queries import UserQueries, get_all_seen_ids, get_profiles_limit, add_to_seen_ids_table
from src.validation.validation import build_media_group, media_list
from src.db.actionqueries import ActionQueries
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State
from typing import Optional, Any
from aiogram.types import InlineKeyboardMarkup, ReplyKeyboardMarkup
from src.keyboards import check_profiles_kb
from src.states import StateMenu



async def custom_switch(
        self,
        event: Message | CallbackQuery,
        next_state: State,
        text: str,
        reply_markup: Optional[InlineKeyboardMarkup | ReplyKeyboardMarkup] = None,
        **data
        ):
    
    await self.clear()
    if data:
        await self.update_data(**data)

    await self.set_state(next_state)
    target = event if isinstance(event, Message) else event.message
    if target:
        await target.answer(text, reply_markup=reply_markup)
    if isinstance(event, CallbackQuery):
        await event.answer()
FSMContext.switch = custom_switch


async def get_ten_profiles(tg_id) -> list:
    user_profile = await UserQueries.get_profile(tg_id=tg_id)
    if user_profile is None:
        return []
    user_aclt = await UserQueries.get_profile_aclt(user_profile.tg_id)
    if user_aclt is None:
        return []
    fields = {key: value for key, value in user_aclt.items()}
    seen_ids = await get_all_seen_ids(user_tg_id=tg_id)
    profiles = await get_profiles_limit(**fields, seen_ids=seen_ids)
    if not profiles:
        return []
    valid_profiles = [user for user in profiles if user is not None]
    return valid_profiles

async def add_reaction(from_user_id, to_user_id, reaction, message: str | None = None):
    if message is None:
        await ActionQueries.add_action(from_user_id=from_user_id, to_user_id=to_user_id, reaction_type=reaction)
    if message:
        await ActionQueries.add_action(from_user_id=from_user_id, to_user_id=to_user_id, reaction_type=reaction, message=message)
    await add_to_seen_ids_table(user_tg_id=from_user_id, viewed_profile_id=to_user_id)


async def get_profiles_show_profiles(message: Message, state:FSMContext, tg_user_id: int, profiles: list, to_user_id: int, change_state: bool = False, update_data: bool = False):
    # profiles = await get_ten_profiles(tg_id=tg_user_id)
    if not profiles:
        await message.answer("Пока нет доступных анкет, попробуйте позже")
        if change_state:
            await state.set_state(StateMenu.menu)
            return
        return
    
    user = profiles[0]
    user_media = user.media if hasattr(user, 'media') else None
    if user_media:
        media_list_ = await media_list(user_media)
        media_group = build_media_group(media_list_)
        if media_group:
            await message.answer_media_group(media_group)
            await message.answer(f"{user.name}, {user.age}, {user.city}\n{user.description}", reply_markup=check_profiles_kb)
            profiles.pop(0)
    user_id = await UserQueries.get_user_id(tg_id=tg_user_id)
    if update_data:
        await state.update_data(profiles=profiles, from_user_id=user_id, to_user_id=to_user_id, tg_id=tg_user_id)
    await add_to_seen_ids_table(user_tg_id=tg_user_id, viewed_profile_id=to_user_id)
    
    

async def get_to_userid(tg_user_id: int) -> tuple[int, list]:
    profiles = await get_ten_profiles(tg_id=tg_user_id)
    if not profiles:
        return False

    user = profiles[0]
    to_user_id = user.id
    return to_user_id, profiles

async def add_reaction_get_profile(message: Message, state: FSMContext, reaction_type: str, tg_id: int, to_user_id: int, profiles: list, message_for_user: Optional[str] = None):
    data = await state.get_data()
    # profiles = data.get("profiles", [])
    from_user_id = data.get("from_user_id")
    # to_user_id = data.get("to_user_id")
    tg_id = data.get("tg_id")

    if reaction_type == "like_and_message":
        await add_reaction(
            
            from_user_id=from_user_id,
            to_user_id=to_user_id,
            reaction=reaction_type,
            message=message_for_user
        )
    else:
        await add_reaction(
        from_user_id=from_user_id,
        to_user_id=to_user_id,
        reaction=reaction_type,
    )
    await get_profiles_show_profiles(message=message, state=state, tg_user_id=tg_id, to_user_id=to_user_id, profiles=profiles)
    