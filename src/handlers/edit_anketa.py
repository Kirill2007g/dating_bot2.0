from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, ReplyKeyboardRemove

from src.db.db_queries import UserQueries
from src.keyboards import anketa_kb, cancel_kb, choose_gender, choose_looking_for, menu_kb
from src.states import StateEdit, StateMenu, StateRegistration
from src.validation.validation import (MAX_AGE, MAX_MEDIA, MIN_AGE, AlbumMiddleware,
                                       IsValidAge, IsValidCity, IsValidName,
                                       UserIdMiddleware, is_valid_description)

router = Router()
router_media = Router()
router.message.middleware(UserIdMiddleware())
router_media.message.middleware(AlbumMiddleware())

EDIT_ENTRY = {
    "Изменить 'Имя'": (StateEdit.edit_name, "Как тебя зовут?", None),
    "Изменить 'Возраст'": (StateEdit.edit_age, f"Сколько тебе лет? (от {MIN_AGE})", None),
    "Изменить 'Пол'": (StateEdit.edit_gender, "Укажи пол", choose_gender),
    "Изменить 'Город'": (StateEdit.edit_city, "В каком ты городе?", None),
    "Изменить 'О себе'": (StateEdit.edit_description, "Расскажи о себе", None),
    "Изменить 'Кого вы ищете'": (StateEdit.edit_looking_for, "Кого ты ищешь?", choose_looking_for),
    "Изменить 'Медиа'": (StateEdit.edit_media, f"Пришли фото или видео до {MAX_MEDIA} штук", None),
}
INVALID = {
    StateEdit.edit_name.state: "Имя: только буквы, до 20 символов",
    StateEdit.edit_age.state: f"Возраст: число от {MIN_AGE} до {MAX_AGE}",
    StateEdit.edit_city.state: "Не нашёл такой город, проверь написание",
    StateEdit.edit_gender.state: "Выбери вариант кнопкой или нажми «Отмена»",
    StateEdit.edit_looking_for.state: "Выбери вариант кнопкой или нажми «Отмена»",
    StateEdit.edit_media.state: f"Отправь фото/видео до {MAX_MEDIA} штук или нажми «Отмена»",
}


async def done(target: Message, state: FSMContext):
    await state.set_state(StateMenu.menu)
    await target.answer("Успешно обновили значение", reply_markup=menu_kb)


@router.message(StateMenu.anketa, F.text == "Назад")
async def cmd_back(message: Message, state: FSMContext):
    await state.set_state(StateMenu.menu)
    await message.answer("Вы вернулись в главное меню.", reply_markup=menu_kb)


@router.message(StateMenu.anketa, F.text == "Заполнить анкету заново")
async def restart_registration(message: Message, state: FSMContext):
    await state.set_state(StateRegistration.name)
    await message.answer("Как тебя зовут?", reply_markup=ReplyKeyboardRemove())


@router.message(StateMenu.anketa, F.text.in_(set(EDIT_ENTRY)))
async def start_edit(message: Message, state: FSMContext):
    new_state, prompt, inline = EDIT_ENTRY[message.text]
    await state.set_state(new_state)
    if inline:
        await message.answer("Выбери вариант или нажми «Отмена»", reply_markup=cancel_kb)
        await message.answer(prompt, reply_markup=inline)
    else:
        await message.answer(prompt, reply_markup=cancel_kb)


@router.message(StateMenu.anketa)
async def anketa_other(message: Message):
    await message.answer("Выбери кнопкой 👇", reply_markup=anketa_kb)


@router.message(StateFilter(*StateEdit.__all_states__), F.text == "Отмена")
async def cancel_edit(message: Message, state: FSMContext):
    await state.set_state(StateMenu.menu)
    await message.answer("Отменено", reply_markup=menu_kb)


@router.message(StateEdit.edit_name, IsValidName())
async def edit_name(message: Message, state: FSMContext, tg_user_id: int):
    await UserQueries.update_value(tg_user_id, "name", message.text)
    await done(message, state)


@router.message(StateEdit.edit_age, IsValidAge())
async def edit_age(message: Message, state: FSMContext, tg_user_id: int):
    await UserQueries.update_value(tg_user_id, "age", int(message.text))
    await done(message, state)


@router.message(StateEdit.edit_city, IsValidCity())
async def edit_city(message: Message, state: FSMContext, tg_user_id: int, city_name: str):
    await UserQueries.update_value(tg_user_id, "city", city_name)
    await done(message, state)


@router.message(StateEdit.edit_description)
async def edit_description(message: Message, state: FSMContext, tg_user_id: int):
    value = await is_valid_description(message)
    if not value:
        return
    await UserQueries.update_value(tg_user_id, "description", value)
    await done(message, state)


@router.callback_query(StateEdit.edit_gender, F.data.in_({"gender_male", "gender_female"}))
async def edit_gender(callback_query: CallbackQuery, state: FSMContext):
    await UserQueries.update_value(callback_query.from_user.id, "gender", callback_query.data)
    await callback_query.answer()
    if callback_query.message:
        await done(callback_query.message, state)


@router.callback_query(StateEdit.edit_looking_for,
                       F.data.in_({"looking_for_male", "looking_for_female", "looking_for_any"}))
async def edit_looking_for(callback_query: CallbackQuery, state: FSMContext):
    await UserQueries.update_value(callback_query.from_user.id, "looking_for", callback_query.data)
    await callback_query.answer()
    if callback_query.message:
        await done(callback_query.message, state)


@router_media.message(StateEdit.edit_media, F.photo | F.video | F.video_note)
async def edit_media(message: Message, state: FSMContext, user_media):
    if not user_media or message.from_user is None:
        return
    if len(user_media) > MAX_MEDIA:
        await message.answer(f"Можно не больше {MAX_MEDIA} файлов, отправь заново")
        return
    await UserQueries.update_media(message.from_user.id, user_media)
    await done(message, state)


@router.message(StateFilter(*INVALID))
async def edit_invalid(message: Message, state: FSMContext):
    await message.answer(INVALID[await state.get_state()])