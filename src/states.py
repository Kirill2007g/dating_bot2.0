from aiogram.fsm.state import State, StatesGroup


class StateRegistration(StatesGroup):
    confirmation_registration = State()
    name = State()
    age = State()
    gender = State()
    city = State()
    description = State()
    looking_for = State()
    media = State()
    confirm = State()


class StateMenu(StatesGroup):
    menu = State()
    show_profile = State()
    check_profiles = State()
    settings = State()
    anketa = State()
    waiting_for_message = State()
    check_likes = State()
    likes_prompt = State()
    report_reason = State()
    confirm_delete = State()


class StateEdit(StatesGroup):
    edit_name = State()
    edit_age = State()
    edit_gender = State()
    edit_city = State()
    edit_description = State()
    edit_looking_for = State()
    edit_media = State()