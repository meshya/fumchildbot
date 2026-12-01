from aiogram.fsm.state import State, StatesGroup


class RegistrationStates(StatesGroup):
    """Finite state machine steps for student registration."""

    student_number = State()
    full_name = State()
    major = State()
    gender = State()
    card_photo = State()
    confirm = State()


class AdminStates(StatesGroup):
    """Finite state machine steps for admin panel interactions."""

    waiting_student_lookup = State()
    waiting_new_major_name = State()
    waiting_major_rename = State()
