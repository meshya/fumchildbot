from aiogram import F, Router, html
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, ReplyKeyboardRemove
from sqlalchemy.ext.asyncio import AsyncSession

from fumchild.bot.keyboards import (
    cancel_keyboard,
    main_menu_keyboard,
    reapply_inline_keyboard,
    student_actions_keyboard,
)
from fumchild.bot.states import RegistrationStates
from fumchild.bot.texts import (
    BTN_CANCEL,
    HELP_TEXT,
    MSG_CANCELLED,
    MSG_GREETING_DASHBOARD_PATTERN,
    MSG_NO_MAJORS_ADMIN,
    MSG_NO_MAJORS_USER,
    MSG_NOTHING_TO_CANCEL,
    MSG_QUICK_ACTIONS,
    MSG_REG_PENDING_SUMMARY_PATTERN,
    MSG_REG_REJECTED_SUMMARY,
    MSG_REG_REJECTION_REASON_PATTERN,
    WELCOME_TEXT,
    format_profile_message,
    format_student_model_summary,
)
from fumchild.config import Settings
from fumchild.db.models import StudentStatus
from fumchild.services.majors import list_active_majors
from fumchild.services.registration import get_student_by_telegram_id


async def handle_cancel(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    settings: Settings,
) -> None:
    """Cancel any active FSM flow and return the user to an idle state."""
    current_state = await state.get_state()
    await state.clear()

    user_id = message.from_user.id if message.from_user else 0
    student = await get_student_by_telegram_id(session, user_id)
    is_admin = user_id in settings.admin_ids

    if student is not None and student.status == StudentStatus.APPROVED:
        reply_markup = main_menu_keyboard(is_admin=is_admin)
    else:
        reply_markup = ReplyKeyboardRemove()

    text = MSG_CANCELLED if current_state is not None else MSG_NOTHING_TO_CANCEL
    await message.answer(text, reply_markup=reply_markup)


async def handle_help(message: Message) -> None:
    """Display bot rules and available commands."""
    await message.answer(HELP_TEXT)


async def handle_start(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    settings: Settings,
) -> None:
    """Entry point for /start across unregistered, pending, rejected, and approved users."""
    await state.clear()
    if message.from_user is None:
        return

    user_id = message.from_user.id
    is_admin = user_id in settings.admin_ids
    student = await get_student_by_telegram_id(session, user_id, with_relations=True)

    if student is None:
        active_majors = await list_active_majors(session)
        if not active_majors:
            await message.answer(MSG_NO_MAJORS_ADMIN if is_admin else MSG_NO_MAJORS_USER)
            return

        await state.set_state(RegistrationStates.student_number)
        await message.answer(WELCOME_TEXT, reply_markup=cancel_keyboard())
        return

    if student.status == StudentStatus.PENDING:
        summary = format_student_model_summary(student)
        await message.answer(
            MSG_REG_PENDING_SUMMARY_PATTERN.format(summary=summary),
            reply_markup=ReplyKeyboardRemove(),
        )
        return

    if student.status == StudentStatus.REJECTED:
        text = MSG_REG_REJECTED_SUMMARY
        if student.rejection_reason:
            text += MSG_REG_REJECTION_REASON_PATTERN.format(
                reason=html.quote(student.rejection_reason)
            )
        await message.answer(text, reply_markup=reapply_inline_keyboard())
        return

    profile_text = format_profile_message(
        student,
        max_parents=settings.max_parents_per_student,
        max_children=settings.max_children_per_student,
    )
    can_request = len(student.parent_links) < settings.max_parents_per_student
    await message.answer(
        MSG_GREETING_DASHBOARD_PATTERN.format(
            full_name=html.quote(student.full_name),
            profile_text=profile_text,
        ),
        reply_markup=main_menu_keyboard(is_admin=is_admin),
    )
    await message.answer(
        MSG_QUICK_ACTIONS,
        reply_markup=student_actions_keyboard(can_request_parent=can_request),
    )


def build_common_router() -> Router:
    """Create fresh router for common commands (/start, /help, /cancel)."""
    router = Router(name="common")
    router.message.register(handle_cancel, Command("cancel"))
    router.message.register(handle_cancel, F.text == BTN_CANCEL)
    router.message.register(handle_help, Command("help"))
    router.message.register(handle_start, CommandStart())
    return router
