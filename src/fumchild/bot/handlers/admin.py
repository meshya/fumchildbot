import contextlib
import logging

from aiogram import F, Router, html
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, ReplyKeyboardRemove
from sqlalchemy.ext.asyncio import AsyncSession

from fumchild.bot.callbacks import (
    AdminMajorCallback,
    AdminPanelCallback,
    AdminReviewCallback,
)
from fumchild.bot.filters import AdminFilter
from fumchild.bot.keyboards import (
    admin_major_detail_keyboard,
    admin_majors_list_keyboard,
    admin_panel_keyboard,
    admin_pending_nav_keyboard,
    cancel_keyboard,
    main_menu_keyboard,
)
from fumchild.bot.notifications import notify_new_assignment, notify_student_rejected
from fumchild.bot.states import AdminStates
from fumchild.bot.texts import (
    BTN_ADMIN_PANEL,
    MSG_ADM_ADD_MAJOR_BTN_PROMPT,
    MSG_ADM_ADD_MAJOR_PROMPT,
    MSG_ADM_ALREADY_REVIEWED_ALERT,
    MSG_ADM_APPROVED_ALERT,
    MSG_ADM_APPROVED_NO_PARENT,
    MSG_ADM_APPROVED_STUDENT_HEADER,
    MSG_ADM_APPROVED_WITH_PARENT_PATTERN,
    MSG_ADM_CARD_ALREADY_REVIEWED_PATTERN,
    MSG_ADM_CARD_APPROVED_PATTERN,
    MSG_ADM_CARD_REJECTED_PATTERN,
    MSG_ADM_ERR_MAJOR_DUPLICATE,
    MSG_ADM_ERR_MAJOR_DUPLICATE_RETRY,
    MSG_ADM_ERR_MAJOR_NAME_LENGTH,
    MSG_ADM_ERR_MAJOR_NAME_LENGTH_RETRY,
    MSG_ADM_ERR_MAJOR_RENAME_DUPLICATE,
    MSG_ADM_LOOKUP_INVALID_ID,
    MSG_ADM_LOOKUP_NOT_FOUND_PATTERN,
    MSG_ADM_LOOKUP_PROMPT,
    MSG_ADM_MAJOR_ACTIVATED_ALERT,
    MSG_ADM_MAJOR_ADDED_CMD_PATTERN,
    MSG_ADM_MAJOR_ADDED_PATTERN,
    MSG_ADM_MAJOR_DEACTIVATED_ALERT,
    MSG_ADM_MAJOR_DELETED_ALERT,
    MSG_ADM_MAJOR_DELETED_NO_LONGER_EXISTS,
    MSG_ADM_MAJOR_IN_USE_ALERT,
    MSG_ADM_MAJOR_NOT_FOUND_ALERT,
    MSG_ADM_MAJOR_RENAME_PROMPT_PATTERN,
    MSG_ADM_MAJOR_RENAME_STATE_LOST,
    MSG_ADM_MAJOR_RENAMED,
    MSG_ADM_MATCH_NOTE_ASSIGNED_PATTERN,
    MSG_ADM_MATCH_NOTE_WAITING,
    MSG_ADM_MATCH_NOTE_WAITING_CHILDREN_PATTERN,
    MSG_ADM_NO_PENDING_ALERT,
    MSG_ADM_PENDING_ITEM_CAPTION_PATTERN,
    MSG_ADM_REJECTED_ALERT,
    MSG_ADM_STATS_REFRESHED_ALERT,
    MSG_ADM_STUDENT_NOT_FOUND_ALERT,
    MSG_NOTIFY_CHILD_FIRST_PARENT_TITLE,
    MSG_NOTIFY_PARENT_WAITING_CHILD_TITLE,
    ROLE_LABEL_FIRST_PARENT,
    format_admin_card_caption,
    format_admin_lookup_message,
    format_admin_stats_message,
    format_major_detail_message,
    format_majors_list_message,
    format_peer_block,
)
from fumchild.config import Settings
from fumchild.db.models import StudentStatus
from fumchild.services.majors import (
    DuplicateMajorError,
    InvalidMajorNameError,
    MajorInUseError,
    MajorNotFoundError,
    create_major,
    delete_major,
    get_major_summary,
    list_majors_with_counts,
    rename_major,
    toggle_major_active,
)
from fumchild.services.registration import (
    ReviewOutcome,
    approve_student,
    get_admin_stats,
    get_pending_students,
    get_student_by_student_number,
    get_student_by_telegram_id,
    reject_student,
)
from fumchild.services.student_id import InvalidStudentNumberError, parse_student_number

logger = logging.getLogger(__name__)


async def _safe_edit_caption(message: Message, caption: str) -> None:
    try:
        await message.edit_caption(caption=caption, reply_markup=None)
    except TelegramAPIError as exc:
        logger.debug("Could not edit admin review caption: %s", exc)


async def _admin_reply_markup_after_fsm(
    session: AsyncSession,
    user_id: int,
):
    student = await get_student_by_telegram_id(session, user_id)
    if student is not None and student.status == StudentStatus.APPROVED:
        return main_menu_keyboard(is_admin=True)
    return ReplyKeyboardRemove()


async def _notify_approved_student(
    bot,
    settings: Settings,
    result,
) -> None:
    student = result.student
    if student is None:
        return

    is_admin = student.telegram_id in settings.admin_ids
    approved_text = MSG_ADM_APPROVED_STUDENT_HEADER
    if result.parent_assignment is not None:
        parent_block = format_peer_block(
            result.parent_assignment.parent,
            distance=result.parent_assignment.circular_distance,
            slot=result.parent_assignment.parent_slot,
            role_label=ROLE_LABEL_FIRST_PARENT,
        )
        approved_text += MSG_ADM_APPROVED_WITH_PARENT_PATTERN.format(parent_block=parent_block)
    else:
        approved_text += MSG_ADM_APPROVED_NO_PARENT

    try:
        await bot.send_message(
            chat_id=student.telegram_id,
            text=approved_text,
            reply_markup=main_menu_keyboard(is_admin=is_admin),
        )
    except TelegramAPIError as exc:
        logger.warning("Failed to notify approved student %s: %s", student.telegram_id, exc)

    if result.parent_assignment is not None:
        await notify_new_assignment(
            bot,
            result.parent_assignment,
            notify_child=False,
            notify_parent=True,
        )

    for child_assignment in result.child_assignments:
        await notify_new_assignment(
            bot,
            child_assignment,
            notify_child=True,
            notify_parent=True,
            child_title=MSG_NOTIFY_CHILD_FIRST_PARENT_TITLE,
            parent_title=MSG_NOTIFY_PARENT_WAITING_CHILD_TITLE,
        )


async def handle_admin_panel(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    """Display admin statistics and management actions."""
    await state.clear()
    stats = await get_admin_stats(session)
    await message.answer(
        format_admin_stats_message(stats),
        reply_markup=admin_panel_keyboard(
            pending_count=stats.pending_students,
            major_count=stats.total_majors,
        ),
    )


async def handle_admin_refresh_or_home(
    callback: CallbackQuery,
    callback_data: AdminPanelCallback,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    """Refresh or return to admin dashboard statistics in-place."""
    await state.clear()
    stats = await get_admin_stats(session)
    await callback.answer(
        MSG_ADM_STATS_REFRESHED_ALERT if callback_data.action == "refresh" else None
    )
    if isinstance(callback.message, Message):
        with contextlib.suppress(TelegramAPIError):
            await callback.message.edit_text(
                format_admin_stats_message(stats),
                reply_markup=admin_panel_keyboard(
                    pending_count=stats.pending_students,
                    major_count=stats.total_majors,
                ),
            )


async def handle_majors_command(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    """Open academic majors management view directly via /majors."""
    await state.clear()
    summaries = await list_majors_with_counts(session)
    await message.answer(
        format_majors_list_message(summaries),
        reply_markup=admin_majors_list_keyboard(summaries),
    )


async def handle_add_major_command(
    message: Message,
    command: CommandObject,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    """Add a major via `/add_major <name>` or enter prompt mode if no name given."""
    await state.clear()
    raw_name = (command.args or "").strip()
    if not raw_name:
        await state.set_state(AdminStates.waiting_new_major_name)
        await message.answer(
            MSG_ADM_ADD_MAJOR_PROMPT,
            reply_markup=cancel_keyboard(),
        )
        return

    try:
        major = await create_major(session, name=raw_name)
    except InvalidMajorNameError:
        await message.answer(MSG_ADM_ERR_MAJOR_NAME_LENGTH)
        return
    except DuplicateMajorError:
        await message.answer(MSG_ADM_ERR_MAJOR_DUPLICATE)
        return

    summaries = await list_majors_with_counts(session)
    await message.answer(
        MSG_ADM_MAJOR_ADDED_CMD_PATTERN.format(
            major_name=html.quote(major.name),
            majors_list=format_majors_list_message(summaries),
        ),
        reply_markup=admin_majors_list_keyboard(summaries),
    )


async def handle_majors_list_callback(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    """Render majors list inside the admin panel message."""
    await state.clear()
    summaries = await list_majors_with_counts(session)
    await callback.answer()
    if isinstance(callback.message, Message):
        with contextlib.suppress(TelegramAPIError):
            await callback.message.edit_text(
                format_majors_list_message(summaries),
                reply_markup=admin_majors_list_keyboard(summaries),
            )


async def handle_major_add_prompt(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """Prompt admin to enter a new major name."""
    await callback.answer()
    await state.set_state(AdminStates.waiting_new_major_name)
    if isinstance(callback.message, Message):
        await callback.message.answer(
            MSG_ADM_ADD_MAJOR_BTN_PROMPT,
            reply_markup=cancel_keyboard(),
        )


async def handle_major_add_input(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    """Create a new major from admin text input."""
    if message.text is None or message.from_user is None:
        return
    try:
        major = await create_major(session, name=message.text)
    except InvalidMajorNameError:
        await message.answer(MSG_ADM_ERR_MAJOR_NAME_LENGTH_RETRY)
        return
    except DuplicateMajorError:
        await message.answer(MSG_ADM_ERR_MAJOR_DUPLICATE_RETRY)
        return

    await state.clear()
    menu_markup = await _admin_reply_markup_after_fsm(session, message.from_user.id)
    await message.answer(
        MSG_ADM_MAJOR_ADDED_PATTERN.format(major_name=html.quote(major.name)),
        reply_markup=menu_markup,
    )

    summaries = await list_majors_with_counts(session)
    await message.answer(
        format_majors_list_message(summaries),
        reply_markup=admin_majors_list_keyboard(summaries),
    )


async def handle_major_detail(
    callback: CallbackQuery,
    callback_data: AdminMajorCallback,
    session: AsyncSession,
) -> None:
    """Show details and management buttons for a selected major."""
    summary = await get_major_summary(session, callback_data.major_id)
    if summary is None:
        await callback.answer(MSG_ADM_MAJOR_NOT_FOUND_ALERT, show_alert=True)
        return
    await callback.answer()
    if isinstance(callback.message, Message):
        with contextlib.suppress(TelegramAPIError):
            await callback.message.edit_text(
                format_major_detail_message(summary),
                reply_markup=admin_major_detail_keyboard(summary),
            )


async def handle_major_rename_prompt(
    callback: CallbackQuery,
    callback_data: AdminMajorCallback,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    """Prompt admin to enter a new name for the selected major."""
    summary = await get_major_summary(session, callback_data.major_id)
    if summary is None:
        await callback.answer(MSG_ADM_MAJOR_NOT_FOUND_ALERT, show_alert=True)
        return

    await callback.answer()
    await state.set_state(AdminStates.waiting_major_rename)
    await state.update_data(rename_major_id=summary.major.id)
    if isinstance(callback.message, Message):
        await callback.message.answer(
            MSG_ADM_MAJOR_RENAME_PROMPT_PATTERN.format(major_name=html.quote(summary.major.name)),
            reply_markup=cancel_keyboard(),
        )


async def handle_major_rename_input(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    """Rename the selected major from admin input."""
    if message.text is None or message.from_user is None:
        return
    data = await state.get_data()
    major_id = data.get("rename_major_id")
    if not isinstance(major_id, int):
        await state.clear()
        await message.answer(MSG_ADM_MAJOR_RENAME_STATE_LOST)
        return

    try:
        await rename_major(session, major_id=major_id, new_name=message.text)
    except InvalidMajorNameError:
        await message.answer(MSG_ADM_ERR_MAJOR_NAME_LENGTH_RETRY)
        return
    except DuplicateMajorError:
        await message.answer(MSG_ADM_ERR_MAJOR_RENAME_DUPLICATE)
        return
    except MajorNotFoundError:
        await state.clear()
        await message.answer(MSG_ADM_MAJOR_DELETED_NO_LONGER_EXISTS)
        return

    await state.clear()
    menu_markup = await _admin_reply_markup_after_fsm(session, message.from_user.id)
    await message.answer(MSG_ADM_MAJOR_RENAMED, reply_markup=menu_markup)

    summary = await get_major_summary(session, major_id)
    if summary is not None:
        await message.answer(
            format_major_detail_message(summary),
            reply_markup=admin_major_detail_keyboard(summary),
        )


async def handle_major_toggle(
    callback: CallbackQuery,
    callback_data: AdminMajorCallback,
    session: AsyncSession,
) -> None:
    """Activate or deactivate a major."""
    try:
        major = await toggle_major_active(session, major_id=callback_data.major_id)
    except MajorNotFoundError:
        await callback.answer(MSG_ADM_MAJOR_NOT_FOUND_ALERT, show_alert=True)
        return

    status_msg = (
        MSG_ADM_MAJOR_ACTIVATED_ALERT if major.is_active else MSG_ADM_MAJOR_DEACTIVATED_ALERT
    )
    await callback.answer(status_msg)
    summary = await get_major_summary(session, major.id)
    if summary is not None and isinstance(callback.message, Message):
        with contextlib.suppress(TelegramAPIError):
            await callback.message.edit_text(
                format_major_detail_message(summary),
                reply_markup=admin_major_detail_keyboard(summary),
            )


async def handle_major_delete(
    callback: CallbackQuery,
    callback_data: AdminMajorCallback,
    session: AsyncSession,
) -> None:
    """Delete an unused major or warn if students belong to it."""
    try:
        await delete_major(session, major_id=callback_data.major_id)
    except MajorNotFoundError:
        await callback.answer(MSG_ADM_MAJOR_NOT_FOUND_ALERT, show_alert=True)
        return
    except MajorInUseError:
        await callback.answer(MSG_ADM_MAJOR_IN_USE_ALERT, show_alert=True)
        return

    await callback.answer(MSG_ADM_MAJOR_DELETED_ALERT)
    summaries = await list_majors_with_counts(session)
    if isinstance(callback.message, Message):
        with contextlib.suppress(TelegramAPIError):
            await callback.message.edit_text(
                format_majors_list_message(summaries),
                reply_markup=admin_majors_list_keyboard(summaries),
            )


async def handle_admin_pending_queue(
    callback: CallbackQuery,
    callback_data: AdminPanelCallback,
    session: AsyncSession,
) -> None:
    """Send a pending student verification card with pagination controls."""
    offset = max(callback_data.offset, 0)
    items, total = await get_pending_students(session, offset=offset, limit=1)
    if total == 0:
        await callback.answer(MSG_ADM_NO_PENDING_ALERT, show_alert=True)
        return

    if not items and offset > 0:
        offset = max(total - 1, 0)
        items, total = await get_pending_students(session, offset=offset, limit=1)

    await callback.answer()
    if not items or not isinstance(callback.message, Message):
        return

    student = items[0]
    caption = MSG_ADM_PENDING_ITEM_CAPTION_PATTERN.format(
        card_caption=format_admin_card_caption(student),
        index=offset + 1,
        total=total,
    )
    await callback.message.answer_photo(
        photo=student.card_photo_file_id,
        caption=caption,
        reply_markup=admin_pending_nav_keyboard(
            student_id=student.id,
            offset=offset,
            total=total,
        ),
    )


async def handle_admin_lookup_prompt(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """Prompt admin to enter a student number to look up."""
    await callback.answer()
    await state.set_state(AdminStates.waiting_student_lookup)
    if isinstance(callback.message, Message):
        await callback.message.answer(
            MSG_ADM_LOOKUP_PROMPT,
            reply_markup=cancel_keyboard(),
        )


async def handle_admin_lookup_input(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    settings: Settings,
) -> None:
    """Find student by student number and show full mentorship details."""
    if message.text is None or message.from_user is None:
        return
    try:
        parsed = parse_student_number(
            message.text,
            min_length=settings.min_student_id_length,
            max_length=settings.max_student_id_length,
        )
    except InvalidStudentNumberError:
        await message.answer(MSG_ADM_LOOKUP_INVALID_ID)
        return

    student = await get_student_by_student_number(session, parsed.student_number)
    await state.clear()
    menu_markup = await _admin_reply_markup_after_fsm(session, message.from_user.id)

    if student is None:
        await message.answer(
            MSG_ADM_LOOKUP_NOT_FOUND_PATTERN.format(student_number=parsed.student_number),
            reply_markup=menu_markup,
        )
        return

    await message.answer(
        format_admin_lookup_message(
            student,
            max_parents=settings.max_parents_per_student,
            max_children=settings.max_children_per_student,
        ),
        reply_markup=menu_markup,
    )


async def handle_admin_approve(
    callback: CallbackQuery,
    callback_data: AdminReviewCallback,
    session: AsyncSession,
    settings: Settings,
) -> None:
    """Approve a pending student registration and trigger parent/child matching."""
    result = await approve_student(
        session,
        student_id=callback_data.student_id,
        admin_telegram_id=callback.from_user.id,
        max_parents=settings.max_parents_per_student,
        max_children=settings.max_children_per_student,
    )

    if result.outcome == ReviewOutcome.NOT_FOUND:
        await callback.answer(MSG_ADM_STUDENT_NOT_FOUND_ALERT, show_alert=True)
        return

    if result.outcome == ReviewOutcome.ALREADY_REVIEWED:
        await callback.answer(MSG_ADM_ALREADY_REVIEWED_ALERT, show_alert=True)
        if isinstance(callback.message, Message) and result.student is not None:
            await _safe_edit_caption(
                callback.message,
                MSG_ADM_CARD_ALREADY_REVIEWED_PATTERN.format(
                    card_caption=format_admin_card_caption(result.student)
                ),
            )
        return

    student = result.student
    assert student is not None
    admin_label = html.quote(callback.from_user.full_name)

    match_note = MSG_ADM_MATCH_NOTE_WAITING
    if result.parent_assignment is not None:
        match_note = MSG_ADM_MATCH_NOTE_ASSIGNED_PATTERN.format(
            parent_name=html.quote(result.parent_assignment.parent.full_name),
            distance=result.parent_assignment.circular_distance,
        )
    if result.child_assignments:
        match_note += MSG_ADM_MATCH_NOTE_WAITING_CHILDREN_PATTERN.format(
            count=len(result.child_assignments)
        )

    await callback.answer(MSG_ADM_APPROVED_ALERT)
    if isinstance(callback.message, Message):
        await _safe_edit_caption(
            callback.message,
            MSG_ADM_CARD_APPROVED_PATTERN.format(
                card_caption=format_admin_card_caption(student),
                admin_label=admin_label,
                note=match_note,
            ),
        )

    if callback.bot is not None:
        await _notify_approved_student(callback.bot, settings, result)


async def handle_admin_reject(
    callback: CallbackQuery,
    callback_data: AdminReviewCallback,
    session: AsyncSession,
) -> None:
    """Reject a pending student registration and notify them to re-apply."""
    result = await reject_student(
        session,
        student_id=callback_data.student_id,
        admin_telegram_id=callback.from_user.id,
    )

    if result.outcome == ReviewOutcome.NOT_FOUND:
        await callback.answer(MSG_ADM_STUDENT_NOT_FOUND_ALERT, show_alert=True)
        return

    if result.outcome == ReviewOutcome.ALREADY_REVIEWED:
        await callback.answer(MSG_ADM_ALREADY_REVIEWED_ALERT, show_alert=True)
        if isinstance(callback.message, Message) and result.student is not None:
            await _safe_edit_caption(
                callback.message,
                MSG_ADM_CARD_ALREADY_REVIEWED_PATTERN.format(
                    card_caption=format_admin_card_caption(result.student)
                ),
            )
        return

    student = result.student
    assert student is not None
    admin_label = html.quote(callback.from_user.full_name)

    await callback.answer(MSG_ADM_REJECTED_ALERT)
    if isinstance(callback.message, Message):
        await _safe_edit_caption(
            callback.message,
            MSG_ADM_CARD_REJECTED_PATTERN.format(
                card_caption=format_admin_card_caption(student),
                admin_label=admin_label,
            ),
        )

    if callback.bot is not None:
        await notify_student_rejected(callback.bot, student)


def build_admin_router() -> Router:
    """Create fresh router for admin-only commands and review callbacks."""
    router = Router(name="admin")
    router.message.filter(AdminFilter())
    router.callback_query.filter(AdminFilter())

    router.message.register(handle_admin_panel, Command("admin"))
    router.message.register(handle_admin_panel, F.text == BTN_ADMIN_PANEL)
    router.callback_query.register(
        handle_admin_refresh_or_home,
        AdminPanelCallback.filter(F.action.in_({"refresh", "home"})),
    )
    router.message.register(handle_majors_command, Command("majors"))
    router.message.register(handle_add_major_command, Command("add_major"))
    router.callback_query.register(
        handle_majors_list_callback, AdminMajorCallback.filter(F.action == "list")
    )
    router.callback_query.register(
        handle_major_add_prompt, AdminMajorCallback.filter(F.action == "add")
    )
    router.message.register(handle_major_add_input, AdminStates.waiting_new_major_name, F.text)
    router.callback_query.register(
        handle_major_detail, AdminMajorCallback.filter(F.action == "view")
    )
    router.callback_query.register(
        handle_major_rename_prompt, AdminMajorCallback.filter(F.action == "rename")
    )
    router.message.register(handle_major_rename_input, AdminStates.waiting_major_rename, F.text)
    router.callback_query.register(
        handle_major_toggle, AdminMajorCallback.filter(F.action == "toggle")
    )
    router.callback_query.register(
        handle_major_delete, AdminMajorCallback.filter(F.action == "delete")
    )
    router.callback_query.register(
        handle_admin_pending_queue, AdminPanelCallback.filter(F.action == "pending")
    )
    router.callback_query.register(
        handle_admin_lookup_prompt, AdminPanelCallback.filter(F.action == "lookup")
    )
    router.message.register(
        handle_admin_lookup_input, AdminStates.waiting_student_lookup, F.text
    )
    router.callback_query.register(
        handle_admin_approve, AdminReviewCallback.filter(F.action == "approve")
    )
    router.callback_query.register(
        handle_admin_reject, AdminReviewCallback.filter(F.action == "reject")
    )
    return router
