from html import escape

from aiogram import Bot, F, Router
from aiogram.filters import CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, ReplyKeyboardRemove

from src.db.db_queries import UserQueries
from src.keyboards import (choose_gender, choose_looking_for, confirm_kb,
                           menu_kb, skip_kb, start_markup)
from src.states import StateMenu, StateRegistration
from src.utils import likes_gate, send_profile
from src.validation.validation import (MAX_AGE, MAX_MEDIA, MIN_AGE, AlbumMiddleware,
                                       IsValidAge, IsValidCity, IsValidName,
                                       UserIdMiddleware, is_valid_description, send_media)

router = Router()
router.message.middleware(AlbumMiddleware())
router.message.middleware(UserIdMiddleware())

INVALID = {
    StateRegistration.name.state: "Имя: только буквы, до 20 символов",
    StateRegistration.age.state: f"Возраст: число от {MIN_AGE} до {MAX_AGE}",
    StateRegistration.city.state: "Не нашёл такой город, проверь написание",
}


@router.message(CommandStart())
async def command_start_handler(message: Message, state: FSMContext, bot: Bot, tg_user_id: int):
    me = await UserQueries.get_profile(tg_user_id)
    if me:
        await state.set_state(StateMenu.menu)
        await message.answer("Так выглядит твоя анкета!")
        await send_profile(bot, message.chat.id, me, reply_markup=menu_kb)
        if not me.is_premium:
            await likes_gate(message, state, me)
        return
    await state.clear()
    await message.answer("Привет, я бот для поиска пары!", reply_markup=start_markup)
    await state.set_state(StateRegistration.confirmation_registration)


@router.message(StateRegistration.confirmation_registration)
async def start_registration(message: Message, state: FSMContext):
    if message.text == "Заполнить анкету":
        await message.answer("Как тебя зовут?", reply_markup=ReplyKeyboardRemove())
        await state.set_state(StateRegistration.name)
    else:
        await message.answer("Нажми «Заполнить анкету» 👇", reply_markup=start_markup)


@router.message(StateRegistration.name, IsValidName())
async def reg_name(message: Message, state: FSMContext, tg_user_id: int):
    await state.switch(message, next_state=StateRegistration.age,
                       text=f"Сколько тебе лет? (от {MIN_AGE})",
                       tg_id=tg_user_id, name=message.text)


@router.message(StateRegistration.age, IsValidAge())
async def reg_age(message: Message, state: FSMContext, tg_user_id: int):
    await state.switch(message, next_state=StateRegistration.gender, text="Теперь выберем пол",
                       reply_markup=choose_gender, tg_id=tg_user_id, age=int(message.text))


@router.callback_query(StateRegistration.gender, F.data.in_({"gender_male", "gender_female"}))
async def reg_gender(callback_query: CallbackQuery, state: FSMContext):
    await state.switch(callback_query, next_state=StateRegistration.city,
                       text="Теперь напиши свой город",
                       tg_id=callback_query.from_user.id, gender=callback_query.data)


@router.message(StateRegistration.gender)
async def gender_wrong_input(message: Message):
    await message.answer("Выбери кнопкой, какой у тебя пол", reply_markup=choose_gender)


@router.message(StateRegistration.city, IsValidCity())
async def reg_city(message: Message, state: FSMContext, tg_user_id: int, city_name: str):
    await state.switch(message, next_state=StateRegistration.description,
                       text="Теперь напиши о себе (или нажми «Пропустить»)",
                       reply_markup=skip_kb, tg_id=tg_user_id, city=city_name)


@router.message(StateRegistration.description)
async def reg_description(message: Message, state: FSMContext, tg_user_id: int):
    if message.text == "Пропустить":
        description = None
    else:
        description = await is_valid_description(message)
        if not description:
            return
    await message.answer("Принято", reply_markup=ReplyKeyboardRemove())
    await state.switch(message, next_state=StateRegistration.looking_for, text="Кого ты ищешь?",
                       reply_markup=choose_looking_for, tg_id=tg_user_id, description=description)


@router.callback_query(StateRegistration.looking_for,
                       F.data.in_({"looking_for_male", "looking_for_female", "looking_for_any"}))
async def reg_looking_for(callback_query: CallbackQuery, state: FSMContext):
    await state.switch(callback_query, next_state=StateRegistration.media,
                       text=f"Пришли фото/видео до {MAX_MEDIA} штук",
                       tg_id=callback_query.from_user.id, looking_for=callback_query.data)


@router.message(StateRegistration.looking_for)
async def looking_for_wrong_input(message: Message):
    await message.answer("Выбери кнопкой, кого ты ищешь", reply_markup=choose_looking_for)


@router.message(StateRegistration.media, F.photo | F.video | F.video_note)
async def reg_media(message: Message, state: FSMContext, bot: Bot, user_media):
    if not user_media:
        return
    if len(user_media) > MAX_MEDIA:
        await message.answer(f"Можно не больше {MAX_MEDIA} файлов, отправь заново")
        return
    await state.update_data(tg_id=message.from_user.id, user_media_list=user_media)
    data = await state.get_data()
    await message.answer("Вот как выглядит твоя анкета!", reply_markup=ReplyKeyboardRemove())
    await send_media(bot, message.chat.id, user_media)
    await message.answer(
        f"{escape(data['name'])}, {data['age']}, {escape(data['city'])}\n"
        f"{escape(data.get('description') or '')}",
        parse_mode="HTML",
    )
    await message.answer("Все верно?", reply_markup=confirm_kb)
    await state.set_state(StateRegistration.confirm)


@router.message(StateRegistration.media)
async def media_wrong_input(message: Message):
    await message.answer(f"Отправь фото/видео до {MAX_MEDIA} штук")


@router.message(StateRegistration.confirm, F.text.in_({"Да", "Нет"}))
async def reg_confirm(message: Message, state: FSMContext):
    if message.text == "Нет":
        await state.set_state(StateRegistration.name)
        await message.answer("Хорошо, заполним заново. Как тебя зовут?",
                             reply_markup=ReplyKeyboardRemove())
        return
    ok = await UserQueries.save_user_in_db(fsm_data=await state.get_data())
    if not ok:
        await message.answer("Не удалось сохранить анкету, попробуй ещё раз позже")
        return
    await state.set_state(StateMenu.menu)
    await message.answer("Отлично, анкета сохранена!", reply_markup=menu_kb)


@router.message(StateRegistration.confirm)
async def confirm_wrong_input(message: Message):
    await message.answer("Ответь кнопкой: Да или Нет", reply_markup=confirm_kb)


@router.message(StateFilter(*INVALID))
async def invalid_input(message: Message, state: FSMContext):
    await message.answer(INVALID[await state.get_state()])