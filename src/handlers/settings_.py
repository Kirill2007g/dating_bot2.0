from datetime import datetime, timedelta

from aiogram.fsm.context import FSMContext
from aiogram import Router, F
from aiogram.types import LabeledPrice, Message, PreCheckoutQuery
from src.db.db_queries import UserQueries
from src.states import StateMenu
from src.keyboards import settings_kb, get_premium_kb, PREMIUM_PLANS
from src.db.database import AsyncSession
from src.validation.validation import UserIdMiddleware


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
        reply_markup=get_premium_kb(),
        parse_mode="HTML",
        disable_web_page_preview=True
    )

@router.message(F.text.in_(PREMIUM_PLANS.keys()))
async def send_stars_invoice(message: Message):
    days, stars = PREMIUM_PLANS[message.text]

    await message.answer_invoice(
        title=f"Premium на {days} дн.",
        description="Активация Premium-статусу.",
        payload=f"premium_days:{days}",
        provider_token="",  
        currency="XTR",     
        prices=[LabeledPrice(label=f"Premium ({days} дн.)", amount=stars)],
    )


@router.pre_checkout_query()
async def process_pre_checkout(pre_checkout_query: PreCheckoutQuery):
    await pre_checkout_query.answer(ok=True)

@router.message(F.successful_payment)
async def process_successful_payment(message: Message, session: AsyncSession, tg_user_id: int):
    payment = message.successful_payment
    payload = payment.invouce_payload

    if payload.startswith("premium_days:"):
        days = int(payload.split(":")[1])

        user = await UserQueries.get_profile(tg_id=tg_user_id)

        now = datetime.utcnow()

        if user.premium_until and user.premium_until > now:
            user.premium_until += timedelta(days=days)
        else:
            user.premium_until = now + timedelta(days=days)

        await session.commit()
        await message.answer(f"Поздравляем! Ваш Premium-статус активирован на {days} дней.\n"
                             f"Действует до: {user.premium_until.strftime('%d.%m.%Y %H:%M')}", reply_markup=settings_kb)
    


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
    await message.answer(
        "1. Купить Премиум\n"
        "2. Написать в поддержку\n"
        "3. Назад\n", reply_markup=settings_kb)