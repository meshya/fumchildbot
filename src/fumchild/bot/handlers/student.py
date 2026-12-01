from aiogram import F, Router, html
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from fumchild.bot.callbacks import StudentMenuCallback
from fumchild.bot.keyboards import (
    BTN_MY_CHILDREN,
    BTN_MY_PARENTS,
    BTN_MY_PROFILE,
    BTN_REQUEST_PARENT,
    main_menu_keyboard,
    reapply_inline_keyboard,
    student_actions_keyboard,
)
from fumchild.bot.texts import (
    format_children_list_message,
    format_parents_list_message,
    format_peer_block,
    format_profile_message,
    notify_new_assignment,
)
from fumchild.config import Settings
from fumchild.db.models import Student, StudentStatus
from fumchild.services.matching import ParentRequestStatus
from fumchild.services.registration import (
    get_student_by_telegram_id,
    request_additional_parent,
)


async def _ensure_approved_student(
    session: AsyncSession,
    telegram_id: int,
) -> tuple[Student | None, str | None, bool]:
    student = await get_student_by_telegram_id(session, telegram_id, with_relations=True)
    if student is None:
        return None, "شما هنوز ثبت‌نام نکرده‌اید. برای شروع دستور /start را ارسال کنید.", False
    if student.status == StudentStatus.PENDING:
        return None, "⏳ حساب شما هنوز در انتظار تایید ادمین است.", False
    if student.status == StudentStatus.REJECTED:
        return (
            None,
            "❌ درخواست ثبت‌نام قبلی شما رد شده است. برای ثبت‌نام مجدد اقدام کنید.",
            True,
        )
    return student, None, False


async def _send_student_parents(
    target: Message,
    student: Student,
    settings: Settings,
) -> None:
    text = format_parents_list_message(
        student,
        max_parents=settings.max_parents_per_student,
    )
    can_request = len(student.parent_links) < settings.max_parents_per_student
    await target.answer(
        text,
        reply_markup=student_actions_keyboard(can_request_parent=can_request),
    )


async def _send_student_children(
    target: Message,
    student: Student,
    settings: Settings,
) -> None:
    text = format_children_list_message(
        student,
        max_children=settings.max_children_per_student,
    )
    can_request = len(student.parent_links) < settings.max_parents_per_student
    await target.answer(
        text,
        reply_markup=student_actions_keyboard(can_request_parent=can_request),
    )


async def _handle_request_parent_action(
    target: Message,
    *,
    user_id: int,
    session: AsyncSession,
    settings: Settings,
) -> None:
    result = await request_additional_parent(
        session,
        telegram_id=user_id,
        max_parents=settings.max_parents_per_student,
        max_children=settings.max_children_per_student,
    )

    if result.status == ParentRequestStatus.STUDENT_NOT_FOUND:
        await target.answer("شما هنوز ثبت‌نام نکرده‌اید. برای شروع /start را بزنید.")
        return

    if result.status == ParentRequestStatus.NOT_APPROVED:
        await target.answer("⏳ برای درخواست والد، ابتدا باید هویت شما توسط ادمین تایید شود.")
        return

    if result.status == ParentRequestStatus.MAX_PARENTS_REACHED:
        await target.answer(
            f"✅ شما به حداکثر تعداد مجاز والد ({settings.max_parents_per_student} والد) رسیده‌اید."
        )
        return

    if result.status == ParentRequestStatus.NO_ELIGIBLE_PARENT:
        await target.answer(
            "😔 در حال حاضر دانشجوی سال بالایی هم‌رشته با ظرفیت خالی برای شما یافت نشد.\n"
            "به محض ثبت‌نام دانشجویان سال بالایی بیشتر در رشته شما، دوباره می‌توانید درخواست دهید."
        )
        return

    assignment = result.assignment
    if assignment is None:
        return

    parent_block = format_peer_block(
        assignment.parent,
        distance=assignment.circular_distance,
        slot=assignment.parent_slot,
        role_label="والد جدید",
    )
    await target.answer(
        f"🎉 <b>والد جدید به شما اختصاص یافت!</b> "
        f"({result.current_parent_count} از {settings.max_parents_per_student})\n\n"
        f"{parent_block}\n\n"
        "می‌توانید از طریق لینک بالا با ایشان ارتباط بگیرید.",
        reply_markup=student_actions_keyboard(
            can_request_parent=result.current_parent_count < settings.max_parents_per_student
        ),
    )
    await notify_new_assignment(
        target.bot,
        assignment,
        notify_child=False,
        notify_parent=True,
    )


async def handle_profile(
    message: Message,
    session: AsyncSession,
    settings: Settings,
) -> None:
    """Display the student's profile and keyboard."""
    if message.from_user is None:
        return
    student, err, is_rejected = await _ensure_approved_student(session, message.from_user.id)
    if student is None:
        await message.answer(
            err or "",
            reply_markup=reapply_inline_keyboard() if is_rejected else None,
        )
        return

    is_admin = message.from_user.id in settings.admin_ids
    await message.answer(
        format_profile_message(
            student,
            max_parents=settings.max_parents_per_student,
            max_children=settings.max_children_per_student,
        ),
        reply_markup=main_menu_keyboard(is_admin=is_admin),
    )


async def handle_my_parents_msg(
    message: Message,
    session: AsyncSession,
    settings: Settings,
) -> None:
    """Show the student's assigned parents."""
    if message.from_user is None:
        return
    student, err, is_rejected = await _ensure_approved_student(session, message.from_user.id)
    if student is None:
        await message.answer(
            err or "",
            reply_markup=reapply_inline_keyboard() if is_rejected else None,
        )
        return
    await _send_student_parents(message, student, settings)


async def handle_my_children_msg(
    message: Message,
    session: AsyncSession,
    settings: Settings,
) -> None:
    """Show the student's assigned children."""
    if message.from_user is None:
        return
    student, err, is_rejected = await _ensure_approved_student(session, message.from_user.id)
    if student is None:
        await message.answer(
            err or "",
            reply_markup=reapply_inline_keyboard() if is_rejected else None,
        )
        return
    await _send_student_children(message, student, settings)


async def handle_request_parent_msg(
    message: Message,
    session: AsyncSession,
    settings: Settings,
) -> None:
    """Handle student request for an additional parent."""
    if message.from_user is None:
        return
    await _handle_request_parent_action(
        message,
        user_id=message.from_user.id,
        session=session,
        settings=settings,
    )


async def handle_student_menu_callback(
    callback: CallbackQuery,
    callback_data: StudentMenuCallback,
    session: AsyncSession,
    settings: Settings,
) -> None:
    """Handle inline quick actions from student dashboard."""
    await callback.answer()
    if callback.message is None or not isinstance(callback.message, Message):
        return

    user_id = callback.from_user.id
    if callback_data.action == "request_parent":
        await _handle_request_parent_action(
            callback.message,
            user_id=user_id,
            session=session,
            settings=settings,
        )
        return

    student, err, is_rejected = await _ensure_approved_student(session, user_id)
    if student is None:
        await callback.message.answer(
            err or "",
            reply_markup=reapply_inline_keyboard() if is_rejected else None,
        )
        return

    if callback_data.action == "parents":
        await _send_student_parents(callback.message, student, settings)
    elif callback_data.action == "children":
        await _send_student_children(callback.message, student, settings)
    elif callback_data.action == "profile":
        await callback.message.answer(
            format_profile_message(
                student,
                max_parents=settings.max_parents_per_student,
                max_children=settings.max_children_per_student,
            )
        )


async def handle_fallback(
    message: Message,
    session: AsyncSession,
    settings: Settings,
) -> None:
    """Provide helpful guidance for unhandled messages outside active FSM states."""
    if message.from_user is None:
        return
    student = await get_student_by_telegram_id(session, message.from_user.id)
    if student is None:
        await message.answer("برای ثبت‌نام و شروع کار با ربات، دستور /start را ارسال کنید.")
    elif student.status == StudentStatus.PENDING:
        await message.answer("⏳ ثبت‌نام شما در حال بررسی توسط ادمین است.")
    elif student.status == StudentStatus.REJECTED:
        await message.answer(
            "❌ درخواست قبلی شما رد شده است. برای ثبت‌نام مجدد /start را ارسال کنید."
        )
    else:
        is_admin = message.from_user.id in settings.admin_ids
        await message.answer(
            f"سلام {html.quote(student.full_name)}! "
            "لطفاً از دکمه‌های منو یا دستور /help استفاده کنید.",
            reply_markup=main_menu_keyboard(is_admin=is_admin),
        )


def build_student_router() -> Router:
    """Create fresh router for approved student actions and fallback."""
    router = Router(name="student")
    router.message.register(handle_profile, Command("menu"))
    router.message.register(handle_profile, Command("profile"))
    router.message.register(handle_profile, F.text == BTN_MY_PROFILE)
    router.message.register(handle_my_parents_msg, Command("parents"))
    router.message.register(handle_my_parents_msg, F.text == BTN_MY_PARENTS)
    router.message.register(handle_my_children_msg, Command("children"))
    router.message.register(handle_my_children_msg, F.text == BTN_MY_CHILDREN)
    router.message.register(handle_request_parent_msg, Command("request_parent"))
    router.message.register(handle_request_parent_msg, F.text == BTN_REQUEST_PARENT)
    router.callback_query.register(handle_student_menu_callback, StudentMenuCallback.filter())
    router.message.register(handle_fallback)
    return router
