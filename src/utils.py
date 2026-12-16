import logging
from datetime import datetime, timezone
from html import escape
from typing import Optional

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramForbiddenError
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State
from aiogram.fsm.storage.base import StorageKey
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message, ReplyKeyboardMarkup

from src.db.actionqueries import ActionQueries
from src.db.db_queries import UserQueries, get_profiles_limit
from src.db.models import ReactionType, User
from src.keyboards import check_profiles_kb, likes_prompt_kb, menu_kb
from src.redis_client import r
from src.states import StateMenu
from src.validation.validation import send_media

FREE_LIKES_PER_DAY = 30
LIKE_NOTIFY_COOLDOWN = 300  # сек между уведомлениями о лайках одному пользователю

log = logging.getLogger(__name__)
NOTIFY_ERRORS = (TelegramForbiddenError, TelegramBadRequest)


async def custom_switch(
        self,
        event: Message | CallbackQuery,
        next_state: State,
        text: str,
        reply_markup: Optional[InlineKeyboardMarkup | ReplyKeyboardMarkup] = None,
        **data
):
    if data:
        await self.update_data(**data)
    await self.set_state(next_state)
    target = event if isinstance(event, Message) else event.message
    if target:
        await target.answer(text, reply_markup=reply_markup)
    if isinstance(event, CallbackQuery):
        await event.answer()


FSMContext.switch = custom_switch


async def like_limit_reached(tg_id: int) -> bool:
    """Счётчик лайков за сутки (только для не-премиум). Вызывать перед лайком."""
    key = f"likes:{tg_id}:{datetime.now(timezone.utc):%Y%m%d}"
    n = await r.incr(key)
    if n == 1:
        await r.expire(key, 90_000)
    return n > FREE_LIKES_PER_DAY


async def likes_gate(message: Message, state: FSMContext, me: User) -> bool:
    """True, если есть непросмотренные лайки: показали промпт, ленту не открываем."""
    count = await ActionQueries.count_pending_likes(me.id)
    if not count:
        return False
    await state.set_state(StateMenu.likes_prompt)
    await message.answer(
        f"❤️ Тебя лайкнули: {count}\n"
        "Пока ты не посмотришь, кто это, лента анкет закрыта.",
        reply_markup=likes_prompt_kb,
    )
    return True


async def send_profile(bot: Bot, chat_id: int, user: User, reply_markup=None, extra: str = ""):
    await send_media(bot, chat_id, user.media)
    badge = "💎 " if user.is_premium else ""
    text = f"{badge}{escape(user.name)}, {user.age}, {escape(user.city)}\n{escape(user.description or '')}{extra}"
    await bot.send_message(chat_id, text, reply_markup=reply_markup, parse_mode="HTML")


async def get_feed_ids(tg_id: int) -> list[int]:
    me = await UserQueries.get_profile(tg_id)
    return [u.id for u in await get_profiles_limit(me)] if me else []


async def next_profile(message: Message, state: FSMContext, bot: Bot, tg_id: int):
    queue: list[int] = (await state.get_data()).get("queue", [])
    refilled = False
    while True:
        if not queue:
            if refilled:
                break
            queue, refilled = await get_feed_ids(tg_id), True
            if not queue:
                break
        user = await UserQueries.get_by_id(queue.pop(0))
        if user and user.is_active and not user.is_banned:
            await state.update_data(queue=queue, current_id=user.id)
            await send_profile(bot, tg_id, user, reply_markup=check_profiles_kb)
            return
    await state.update_data(queue=[], current_id=None)
    await state.set_state(StateMenu.menu)
    await message.answer("Пока нет новых анкет, загляни позже", reply_markup=menu_kb)


async def contact_link(bot: Bot, user: User) -> str:
    try:
        username = (await bot.get_chat(user.tg_id)).username
    except TelegramAPIError:
        username = None
    return f"@{username}" if username else f'<a href="tg://user?id={user.tg_id}">{escape(user.name)}</a>'


async def notify_match(bot: Bot, a_id: int, b_id: int):
    a, b = await UserQueries.get_by_id(a_id), await UserQueries.get_by_id(b_id)
    if not a or not b:
        return
    for me, other in ((a, b), (b, a)):
        try:
            extra = f"\n\n💞 Взаимная симпатия! Пиши: {await contact_link(bot, other)}"
            await send_profile(bot, me.tg_id, other, extra=extra)
        except NOTIFY_ERRORS:
            log.info("match notify failed for %s", me.tg_id)


async def notify_like(bot: Bot, state: FSMContext, to_user_id: int, with_message: bool):
    user = await UserQueries.get_by_id(to_user_id)
    if not user or not user.is_active or user.is_banned:
        return
    ctx = FSMContext(storage=state.storage,
                     key=StorageKey(bot_id=bot.id, chat_id=user.tg_id, user_id=user.tg_id))
    # не прерываем регистрацию, редактирование, ввод сообщения и уже открытый список лайков
    if await ctx.get_state() not in (None, StateMenu.menu.state, StateMenu.check_profiles.state):
        return
    # не чаще одного уведомления за cooldown, остальные лайки копятся и видны в likes_gate
    if not await r.set(f"like_notify:{user.tg_id}", 1, nx=True, ex=LIKE_NOTIFY_COOLDOWN):
        return
    count = await ActionQueries.count_pending_likes(to_user_id)
    text = f"❤️ Ты кому-то понравился(ась)! Новых лайков: {count}"
    if with_message:
        text += "\n💌 Среди них есть сообщение"
    try:
        await bot.send_message(user.tg_id, text, reply_markup=likes_prompt_kb)
    except NOTIFY_ERRORS:
        return
    await ctx.set_state(StateMenu.likes_prompt)


async def process_reaction(bot: Bot, state: FSMContext, from_id: int, to_id: int,
                           reaction: ReactionType, text: str | None = None):
    created = await ActionQueries.add_action(from_id, to_id, reaction, text)
    if not created or reaction == ReactionType.DISLIKE:
        return
    if await ActionQueries.has_like(to_id, from_id):
        await notify_match(bot, from_id, to_id)
    else:
        await notify_like(bot, state, to_id, with_message=text is not None)