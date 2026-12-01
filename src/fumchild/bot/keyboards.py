from aiogram.types import InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder

from fumchild.bot.callbacks import (
    AdminMajorCallback,
    AdminPanelCallback,
    AdminReviewCallback,
    ConfirmRegistrationCallback,
    GenderCallback,
    MajorSelectCallback,
    StartRegistrationCallback,
    StudentMenuCallback,
)
from fumchild.bot.texts import (
    BTN_ADMIN_APPROVE,
    BTN_ADMIN_BACK_TO_MAJORS,
    BTN_ADMIN_BACK_TO_PANEL,
    BTN_ADMIN_LOOKUP,
    BTN_ADMIN_MAJOR_ACTIVATE,
    BTN_ADMIN_MAJOR_ADD,
    BTN_ADMIN_MAJOR_DEACTIVATE,
    BTN_ADMIN_MAJOR_DELETE,
    BTN_ADMIN_MAJOR_ITEM_PATTERN,
    BTN_ADMIN_MAJOR_RENAME,
    BTN_ADMIN_MAJORS_PATTERN,
    BTN_ADMIN_PANEL,
    BTN_ADMIN_PENDING_PATTERN,
    BTN_ADMIN_REFRESH,
    BTN_ADMIN_REJECT,
    BTN_CANCEL,
    BTN_CONFIRM_CANCEL,
    BTN_CONFIRM_RESTART,
    BTN_CONFIRM_SUBMIT,
    BTN_GENDER_FEMALE,
    BTN_GENDER_MALE,
    BTN_MY_CHILDREN,
    BTN_MY_PARENTS,
    BTN_MY_PROFILE,
    BTN_NAV_NEXT,
    BTN_NAV_PREV,
    BTN_REAPPLY,
    BTN_REQUEST_PARENT,
    MAJOR_STATUS_ACTIVE_ICON,
    MAJOR_STATUS_INACTIVE_ICON,
)
from fumchild.db.models import Gender, Major
from fumchild.services.majors import MajorSummary


def main_menu_keyboard(*, is_admin: bool = False) -> ReplyKeyboardMarkup:
    """Build persistent bottom keyboard for approved students (and admins)."""
    builder = ReplyKeyboardBuilder()
    builder.add(
        KeyboardButton(text=BTN_MY_PARENTS),
        KeyboardButton(text=BTN_MY_CHILDREN),
        KeyboardButton(text=BTN_REQUEST_PARENT),
        KeyboardButton(text=BTN_MY_PROFILE),
    )
    if is_admin:
        builder.add(KeyboardButton(text=BTN_ADMIN_PANEL))
        builder.adjust(2, 2, 1)
    else:
        builder.adjust(2, 2)
    return builder.as_markup(resize_keyboard=True)


def cancel_keyboard() -> ReplyKeyboardMarkup:
    """Build single-button cancel reply keyboard for multi-step flows."""
    builder = ReplyKeyboardBuilder()
    builder.add(KeyboardButton(text=BTN_CANCEL))
    return builder.as_markup(resize_keyboard=True, one_time_keyboard=True)


def major_selection_inline_keyboard(majors: list[Major]) -> InlineKeyboardMarkup:
    """Build inline selection keyboard for active academic majors."""
    builder = InlineKeyboardBuilder()
    for major in majors:
        builder.button(
            text=major.name,
            callback_data=MajorSelectCallback(major_id=major.id),
        )
    builder.adjust(1)
    return builder.as_markup()


def gender_inline_keyboard() -> InlineKeyboardMarkup:
    """Build inline gender selection buttons."""
    builder = InlineKeyboardBuilder()
    builder.button(text=BTN_GENDER_MALE, callback_data=GenderCallback(value=Gender.MALE.value))
    builder.button(
        text=BTN_GENDER_FEMALE, callback_data=GenderCallback(value=Gender.FEMALE.value)
    )
    builder.adjust(2)
    return builder.as_markup()


def confirm_registration_keyboard() -> InlineKeyboardMarkup:
    """Build confirmation buttons before submitting registration to admins."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text=BTN_CONFIRM_SUBMIT,
        callback_data=ConfirmRegistrationCallback(action="submit"),
    )
    builder.button(
        text=BTN_CONFIRM_RESTART,
        callback_data=ConfirmRegistrationCallback(action="restart"),
    )
    builder.button(
        text=BTN_CONFIRM_CANCEL,
        callback_data=ConfirmRegistrationCallback(action="cancel"),
    )
    builder.adjust(1, 2)
    return builder.as_markup()


def reapply_inline_keyboard() -> InlineKeyboardMarkup:
    """Build re-registration trigger button for rejected users."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text=BTN_REAPPLY,
        callback_data=StartRegistrationCallback(action="begin"),
    )
    return builder.as_markup()


def student_actions_keyboard(*, can_request_parent: bool) -> InlineKeyboardMarkup:
    """Build inline quick actions shown below parent list or dashboard."""
    builder = InlineKeyboardBuilder()
    if can_request_parent:
        builder.button(
            text=BTN_REQUEST_PARENT,
            callback_data=StudentMenuCallback(action="request_parent"),
        )
    builder.button(
        text=BTN_MY_PARENTS,
        callback_data=StudentMenuCallback(action="parents"),
    )
    builder.button(
        text=BTN_MY_CHILDREN,
        callback_data=StudentMenuCallback(action="children"),
    )
    if can_request_parent:
        builder.adjust(1, 2)
    else:
        builder.adjust(2)
    return builder.as_markup()


def admin_review_keyboard(student_id: int) -> InlineKeyboardMarkup:
    """Build approve/reject inline buttons for admin verification messages."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text=BTN_ADMIN_APPROVE,
        callback_data=AdminReviewCallback(action="approve", student_id=student_id),
    )
    builder.button(
        text=BTN_ADMIN_REJECT,
        callback_data=AdminReviewCallback(action="reject", student_id=student_id),
    )
    builder.adjust(2)
    return builder.as_markup()


def admin_panel_keyboard(*, pending_count: int, major_count: int) -> InlineKeyboardMarkup:
    """Build main admin panel inline keyboard."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text=BTN_ADMIN_PENDING_PATTERN.format(pending_count=pending_count),
        callback_data=AdminPanelCallback(action="pending", offset=0),
    )
    builder.button(
        text=BTN_ADMIN_MAJORS_PATTERN.format(major_count=major_count),
        callback_data=AdminMajorCallback(action="list"),
    )
    builder.button(
        text=BTN_ADMIN_LOOKUP,
        callback_data=AdminPanelCallback(action="lookup"),
    )
    builder.button(
        text=BTN_ADMIN_REFRESH,
        callback_data=AdminPanelCallback(action="refresh"),
    )
    builder.adjust(1)
    return builder.as_markup()


def admin_majors_list_keyboard(summaries: list[MajorSummary]) -> InlineKeyboardMarkup:
    """Build inline list of majors plus add/back buttons for admins."""
    builder = InlineKeyboardBuilder()
    for summary in summaries:
        icon = MAJOR_STATUS_ACTIVE_ICON if summary.major.is_active else MAJOR_STATUS_INACTIVE_ICON
        builder.button(
            text=BTN_ADMIN_MAJOR_ITEM_PATTERN.format(
                icon=icon,
                name=summary.major.name,
                student_count=summary.student_count,
            ),
            callback_data=AdminMajorCallback(action="view", major_id=summary.major.id),
        )
    builder.button(
        text=BTN_ADMIN_MAJOR_ADD,
        callback_data=AdminMajorCallback(action="add"),
    )
    builder.button(
        text=BTN_ADMIN_BACK_TO_PANEL,
        callback_data=AdminPanelCallback(action="home"),
    )
    builder.adjust(1)
    return builder.as_markup()


def admin_major_detail_keyboard(summary: MajorSummary) -> InlineKeyboardMarkup:
    """Build edit/toggle/delete actions for a single major."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text=BTN_ADMIN_MAJOR_RENAME,
        callback_data=AdminMajorCallback(action="rename", major_id=summary.major.id),
    )
    toggle_label = (
        BTN_ADMIN_MAJOR_DEACTIVATE if summary.major.is_active else BTN_ADMIN_MAJOR_ACTIVATE
    )
    builder.button(
        text=toggle_label,
        callback_data=AdminMajorCallback(action="toggle", major_id=summary.major.id),
    )
    if summary.student_count == 0:
        builder.button(
            text=BTN_ADMIN_MAJOR_DELETE,
            callback_data=AdminMajorCallback(action="delete", major_id=summary.major.id),
        )
    builder.button(
        text=BTN_ADMIN_BACK_TO_MAJORS,
        callback_data=AdminMajorCallback(action="list"),
    )
    builder.adjust(1)
    return builder.as_markup()


def admin_pending_nav_keyboard(
    *,
    student_id: int,
    offset: int,
    total: int,
) -> InlineKeyboardMarkup:
    """Build review + pagination inline buttons for pending queue inspection."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text=BTN_ADMIN_APPROVE,
        callback_data=AdminReviewCallback(action="approve", student_id=student_id),
    )
    builder.button(
        text=BTN_ADMIN_REJECT,
        callback_data=AdminReviewCallback(action="reject", student_id=student_id),
    )
    nav_count = 0
    if offset > 0:
        builder.button(
            text=BTN_NAV_PREV,
            callback_data=AdminPanelCallback(action="pending", offset=offset - 1),
        )
        nav_count += 1
    if offset + 1 < total:
        builder.button(
            text=BTN_NAV_NEXT,
            callback_data=AdminPanelCallback(action="pending", offset=offset + 1),
        )
        nav_count += 1

    if nav_count == 2:
        builder.adjust(2, 2)
    elif nav_count == 1:
        builder.adjust(2, 1)
    else:
        builder.adjust(2)
    return builder.as_markup()
