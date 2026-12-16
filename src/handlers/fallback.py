from aiogram import F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, ReplyKeyboardRemove

from src.db.db_queries import UserQueries
from src.keyboards import menu_kb
from src.states import StateMenu

router = Router()

HELP = (
    "Я бот для знакомств.\n"
    "/start — меню или создание анкеты\n"
    "/delete — удалить анкету\n"
    "/paysupport — вопросы по оплате"
)


@router.message(Command("help"))
async def help_cmd(message: Message):
    await message.answer(HELP)


@router.message(StateFilter(None))
async def no_state(message: Message, state: FSMContext):
    if message.from_user and await UserQueries.get_user_id(message.from_user.id):
        await state.set_state(StateMenu.menu)
        await message.answer("Главное меню", reply_markup=menu_kb)
    else:
        await message.answer("Нажми /start, чтобы создать анкету", reply_markup=ReplyKeyboardRemove())


@router.message(F.text)
async def unknown(message: Message):
    await message.answer("Не понял 🤔 Используй кнопки или /help")