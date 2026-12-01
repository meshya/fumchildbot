from aiogram import F, Router, html
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, ReplyKeyboardRemove
from sqlalchemy.ext.asyncio import AsyncSession

from fumchild.bot.keyboards import (
    BTN_CANCEL,
    cancel_keyboard,
    main_menu_keyboard,
    reapply_inline_keyboard,
    student_actions_keyboard,
)
from fumchild.bot.states import RegistrationStates
from fumchild.bot.texts import (
    HELP_TEXT,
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

    text = (
        "عملیات لغو شد."
        if current_state is not None
        else "در حال حاضر عملیات فعالی برای لغو وجود ندارد."
    )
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
            if is_admin:
                await message.answer(
                    "👋 سلام ادمین گرامی!\n\n"
                    "هنوز هیچ رشته‌ای در ربات تعریف نشده است.\n"
                    "ابتدا از دستور /majors یا /admin رشته‌های تحصیلی را اضافه کنید.",
                )
            else:
                await message.answer(
                    "⏳ هنوز لیست رشته‌های تحصیلی توسط ادمین تنظیم نشده است.\n"
                    "لطفاً کمی بعد دوباره دستور /start را ارسال کنید.",
                )
            return

        await state.set_state(RegistrationStates.student_number)
        await message.answer(WELCOME_TEXT, reply_markup=cancel_keyboard())
        return

    if student.status == StudentStatus.PENDING:
        summary = format_student_model_summary(student)
        await message.answer(
            "⏳ <b>ثبت‌نام شما قبلاً ارسال شده و در انتظار تایید ادمین است.</b>\n\n"
            f"{summary}\n\n"
            "به محض تایید هویت توسط ادمین، از همین طریق به شما اطلاع داده می‌شود.",
            reply_markup=ReplyKeyboardRemove(),
        )
        return

    if student.status == StudentStatus.REJECTED:
        text = (
            "❌ <b>درخواست قبلی شما توسط ادمین رد شده است.</b>\n\n"
            "برای ارسال مجدد اطلاعات و تصویر کارت دانشجویی روی دکمه زیر بزنید:"
        )
        if student.rejection_reason:
            text += f"\n\n📝 <b>توضیح ادمین:</b> {html.quote(student.rejection_reason)}"
        await message.answer(text, reply_markup=reapply_inline_keyboard())
        return

    profile_text = format_profile_message(
        student,
        max_parents=settings.max_parents_per_student,
        max_children=settings.max_children_per_student,
    )
    can_request = len(student.parent_links) < settings.max_parents_per_student
    await message.answer(
        f"سلام {html.quote(student.full_name)}! 👋\n\n{profile_text}",
        reply_markup=main_menu_keyboard(is_admin=is_admin),
    )
    await message.answer(
        "دسترسی سریع:",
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
