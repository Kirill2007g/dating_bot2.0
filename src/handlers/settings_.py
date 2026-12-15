from datetime import datetime, timedelta

from aiogram.fsm.context import FSMContext
from aiogram import Router, F
from aiogram.types import LabeledPrice, Message, PreCheckoutQuery
from src.db.db_queries import UserQueries
from src.states import StateMenu
from src.db.database import AsyncSession
from src.validation.validation import UserIdMiddleware
from aiogram.filters import Command
from aiogram.types import ReplyKeyboardRemove
from aiogram import Bot
from src.config import settings
from src.redis_client import r
from src.keyboards import settings_keyboard, premium_kb, confirm_delete_kb, menu_kb

router = Router()
router.message.middleware(UserIdMiddleware())

@router.message(StateMenu.settings, F.text == "Купить Премиум")
async def settings_premium(message, state: FSMContext):
    text = ("Активируй Premium и будь в топе ✨""\n"
                        "\n"
                         "Выделяйся среди других:\n"
                         "📈 Больше показов анкеты\n"
                         "🚀 Больше лайков\n"
                         "👀 Твои лайки видят первыми\n"
                         "⭐️ Твоя анкета выше остальных\n"
                         "\n"
                         "Больше внимания. Больше взаимных. Больше знакомств 💫\n"
                         "\n"
                         "Выбери срок действия Premium:\n"
                         "\n"
                         "• 2 дня • ⭐ 150\n"
                         "\n"
                         "• 10 дней • ⭐ 350\n"
                         "\n"\
                         "• 30 дней • ⭐ 500\n"
                         "\n"
                         "• 90 дней • ⭐ 1000\n"
                         "\n"
                         "*Оплачивая Premium, ты принимаешь <a href='https://telegra.ph/PREMIUM-TERMS-OF-SERVICE-12-09'>условия покупки</a>")
    await message.answer(
        text,
        reply_markup=premium_kb,
        parse_mode="HTML",
        disable_web_page_preview=True
    )

PREMIUM_PLANS = {
    "Тест • ⭐️ 1": (1, 1),
    "2 дня • ⭐ 150": (2, 150),
    "10 дней • ⭐ 350": (10, 350),
    "30 дней • ⭐ 500": (30, 500),
    "90 дней • ⭐ 1000": (90, 1000),
}
VALID_PLANS = {(days, stars) for days, stars in PREMIUM_PLANS.values()}


@router.message(StateMenu.settings, F.text.in_(PREMIUM_PLANS.keys()))
async def send_stars_invoice(message: Message):
    days, stars = PREMIUM_PLANS[message.text]
    await message.answer_invoice(
        title=f"Premium на {days} дн.",
        description="Активация Premium-статуса.",
        payload=f"premium:{days}:{stars}",
        provider_token="",
        currency="XTR",
        prices=[LabeledPrice(label=f"Premium ({days} дн.)", amount=stars)],
    )


@router.pre_checkout_query()
async def process_pre_checkout(pre_checkout_query: PreCheckoutQuery):
    try:
        _, days, stars = pre_checkout_query.invoice_payload.split(":")
        valid = (int(days), int(stars)) in VALID_PLANS and pre_checkout_query.total_amount == int(stars)
    except ValueError:
        valid = False
    if valid:
        await pre_checkout_query.answer(ok=True)
    else:
        await pre_checkout_query.answer(ok=False, error_message="Тариф недоступен")


@router.message(F.successful_payment)
async def process_successful_payment(message: Message, bot: Bot):
    payment = message.successful_payment
    _, days, stars = payment.invoice_payload.split(":")

    until = await UserQueries.grant_premium(
        tg_id=message.from_user.id,
        days=int(days),
        charge_id=payment.telegram_payment_charge_id,
        stars=int(stars),
    )
    if until is None:
        await message.answer("Платёж уже обработан или профиль не найден.")
        return

    await message.answer(
        f"Поздравляем! Ваш Premium-статус активирован на {days} дней.\n"
        f"Действует до: {until.strftime('%d.%m.%Y %H:%M')} UTC",
        reply_markup=settings_keyboard(True),
    )
    try:
        await bot.send_message(settings.admin_id,
        f"💰 Premium: tg_id {message.from_user.id}, {days} дн., ⭐{stars}")
    except Exception:
        pass

@router.message(StateMenu.settings, F.text == "Написать в поддержку")
async def settings_support(message, state: FSMContext):
    await message.answer(
        "Если у вас возникли вопросы или проблемы, вы можете связаться с нашей поддержкой. "
        "Пожалуйста, опишите вашу проблему или вопрос, и мы постараемся помочь вам как можно скорее.\n"
        "\n"
        "Вы можете написать на:\n")
    await message.answer(
        "Telegram: @YourSupportUsername\n"
        "Email: supportdatingapp@gmail.com\n")
    

@router.message(StateMenu.settings, F.text == "Назад")
async def settings_back(message, state: FSMContext):
    await state.set_state(StateMenu.menu)
    await message.answer("Вы вернулись в главное меню.", reply_markup=menu_kb)
    await message.answer(
                "1. Смотреть анкеты\n" 
                "2. Мой профиль\n" 
                "3. Настройки\n" 
                "4. Заполнить анкету заново\n")

@router.message(StateMenu.settings, F.text.in_({"⏸ Скрыть анкету", "▶️ Показать анкету"}))
async def toggle_active(message: Message, tg_user_id: int):
    active = message.text.startswith("▶️")
    await UserQueries.set_active(tg_user_id, active)
    await message.answer(
        "Анкета снова в выдаче ✅" if active
        else "Анкета скрыта: тебя не показывают другим. Накопленные лайки сохранятся.",
        reply_markup=settings_keyboard(active))


@router.message(StateMenu.settings, F.text == "🗑 Удалить анкету")
@router.message(Command("delete"))
async def ask_delete(message: Message, state: FSMContext, tg_user_id: int):
    if await UserQueries.get_user_id(tg_user_id) is None:
        await message.answer("У тебя нет анкеты.")
        return
    await state.set_state(StateMenu.confirm_delete)
    await message.answer("Удалить анкету навсегда? Лайки, матчи и Premium-статус пропадут, "
                         "восстановить нельзя.", reply_markup=confirm_delete_kb)


@router.message(StateMenu.confirm_delete, F.text == "Да, удалить")
async def do_delete(message: Message, state: FSMContext, tg_user_id: int):
    await UserQueries.delete_self(tg_id=tg_user_id)
    await r.delete(f"seen:{tg_user_id}")
    await state.clear()
    await message.answer("Анкета удалена. Чтобы создать новую, нажми /start",
                         reply_markup=ReplyKeyboardRemove())


@router.message(StateMenu.confirm_delete)
async def cancel_delete(message: Message, state: FSMContext):
    await state.set_state(StateMenu.menu)
    await message.answer("Удаление отменено", reply_markup=menu_kb)