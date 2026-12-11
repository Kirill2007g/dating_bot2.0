from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery, ReplyKeyboardRemove

from src.states import StateRegistration, StateEdit, StateMenu
from src.checksclasses.dictionaries import ANKETA_ACTIONS, keyboards, prompts, STATE_TO_FIELD
from src.validation.validation import UserIdMiddleware, AlbumMiddleware, is_valid_description, LoggingMiddleware
from src.db.db_queries import UserQueries
from src.keyboards import menu_kb
router = Router()
router_media = Router()
# router.message.middleware(LoggingMiddleware())
router.message.middleware(UserIdMiddleware())
router_media.message.middleware(AlbumMiddleware())


@router.message(StateMenu.anketa, F.text.in_(ANKETA_ACTIONS.keys()))
async def handle_actions(message: Message, state: FSMContext):
    if message.text is None:
        return
    if message.text == "Заполнить анкету заново":
        await state.set_state(StateRegistration.name)
        await message.answer("Как тебя зовут?", reply_markup=ReplyKeyboardRemove())
        return
    elif message.text == "Изменить 'Медиа'":
        await state.set_state(StateEdit.edit_media)
        await message.answer("Отправь фото или видео до 3х штук", reply_markup=ReplyKeyboardRemove())
        return
    elif message.text == "Изменить 'О себе'":
        await state.set_state(StateEdit.edit_description)
        await message.answer("Отправьте новое описание о себе", reply_markup=ReplyKeyboardRemove())
        return
    state_ = ANKETA_ACTIONS[message.text]
    await message.answer(prompts.get(state_, "Не нашли промпт"))
    if message.from_user is None:
        return
    await state.update_data(tg_id=message.from_user.id, new_state=state_)
    await state.set_state(StateEdit.edit_anketa)
    keyboard_ = keyboards.get(state_, 
    ReplyKeyboardRemove())
    if keyboard_ is not None:
         await message.answer(prompts.get(state_, "Не нашли промпт"), reply_markup=keyboard_)

async def process_anketa_update(state: FSMContext, user_id: int, incoming_value: any, event: Message | CallbackQuery):
    data = await state.get_data()
    new_state = data.get("new_state")
    if not new_state:
        return
    new_field = STATE_TO_FIELD[new_state]
    value = incoming_value.text if isinstance(incoming_value, Message) else incoming_value.data
    await UserQueries.update_value(tg_id=user_id, field=new_field, value=value)
    target = event if isinstance(event, Message) else event.message
    await target.answer("Успешно обновили значение", reply_markup=menu_kb)
    
    await state.set_state(StateMenu.menu)

@router.callback_query(StateEdit.edit_anketa)
async def edit_anketa_callback(callback_query: CallbackQuery, state: FSMContext):
    if callback_query.from_user is None:
        return
    await process_anketa_update(state, callback_query.from_user.id, callback_query, event=callback_query)
    await callback_query.answer() 

@router.message(StateEdit.edit_anketa)
async def edit_anketa_message(message: Message, state: FSMContext):
    if message.from_user is None or message.text is None:
        return
    await process_anketa_update(state, message.from_user.id, message, event=message)

@router_media.message(StateEdit.edit_media, F.photo | F.video | F.video_note)
async def edit_media(message: Message, state: FSMContext, user_media):
    if user_media is None or message.from_user is None:
        return
    await UserQueries.update_media(tg_id=message.from_user.id, media_list=message)
    await message.answer("Успешно обновили значение", reply_markup=menu_kb)
    await state.set_state(StateMenu.menu)

@router.message(StateEdit.edit_description)
async def edit_description(message: Message, state: FSMContext):
    value = await is_valid_description(message)
    await UserQueries.update_value(tg_id=message.from_user.id, field="description", value=value)
    await message.answer("Успешно обновили значение", reply_markup=menu_kb)
    await state.set_state(StateMenu.menu)

@router.message(StateMenu.anketa, F.text == "Назад")
async def cmd_back(message: Message, state: FSMContext):
    await state.set_state(StateMenu.menu)
    await message.answer("Вы вернулись в главное меню.", reply_markup=menu_kb)
    await message.answer(
                "1. Смотреть анкеты\n" 
                "2. Мой профиль\n" 
                "3. Настройки\n" 
                "4. Заполнить анкету заново\n")