from aiogram.fsm.state import StatesGroup, State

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
    edit_anketa = State()
    edit_media = State()
    edit_description = State()


