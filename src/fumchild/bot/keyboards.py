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
from fumchild.db.models import Gender, Major
from fumchild.services.majors import MajorSummary

BTN_MY_PARENTS = "👨‍👧 والدهای من"
BTN_MY_CHILDREN = "👶 فرزندان من"
BTN_REQUEST_PARENT = "➕ درخواست والد جدید"
BTN_MY_PROFILE = "👤 پروفایل من"
BTN_ADMIN_PANEL = "🛠 پنل ادمین"
BTN_CANCEL = "❌ انصراف"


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
    builder.button(text="👨 پسر (آقا)", callback_data=GenderCallback(value=Gender.MALE.value))
    builder.button(text="👩 دختر (خانم)", callback_data=GenderCallback(value=Gender.FEMALE.value))
    builder.adjust(2)
    return builder.as_markup()


def confirm_registration_keyboard() -> InlineKeyboardMarkup:
    """Build confirmation buttons before submitting registration to admins."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text="✅ تایید و ارسال برای ادمین",
        callback_data=ConfirmRegistrationCallback(action="submit"),
    )
    builder.button(
        text="🔄 ویرایش / شروع مجدد",
        callback_data=ConfirmRegistrationCallback(action="restart"),
    )
    builder.button(
        text="❌ انصراف",
        callback_data=ConfirmRegistrationCallback(action="cancel"),
    )
    builder.adjust(1, 2)
    return builder.as_markup()


def reapply_inline_keyboard() -> InlineKeyboardMarkup:
    """Build re-registration trigger button for rejected users."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text="🔄 ثبت‌نام مجدد",
        callback_data=StartRegistrationCallback(action="begin"),
    )
    return builder.as_markup()


def student_actions_keyboard(*, can_request_parent: bool) -> InlineKeyboardMarkup:
    """Build inline quick actions shown below parent list or dashboard."""
    builder = InlineKeyboardBuilder()
    if can_request_parent:
        builder.button(
            text="➕ درخواست والد جدید",
            callback_data=StudentMenuCallback(action="request_parent"),
        )
    builder.button(
        text="👨‍👧 والدهای من",
        callback_data=StudentMenuCallback(action="parents"),
    )
    builder.button(
        text="👶 فرزندان من",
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
        text="✅ تایید هویت",
        callback_data=AdminReviewCallback(action="approve", student_id=student_id),
    )
    builder.button(
        text="❌ رد درخواست",
        callback_data=AdminReviewCallback(action="reject", student_id=student_id),
    )
    builder.adjust(2)
    return builder.as_markup()


def admin_panel_keyboard(*, pending_count: int, major_count: int) -> InlineKeyboardMarkup:
    """Build main admin panel inline keyboard."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text=f"📋 صف انتظار تایید ({pending_count})",
        callback_data=AdminPanelCallback(action="pending", offset=0),
    )
    builder.button(
        text=f"📚 مدیریت رشته‌ها ({major_count})",
        callback_data=AdminMajorCallback(action="list"),
    )
    builder.button(
        text="🔍 جستجو با شماره دانشجویی",
        callback_data=AdminPanelCallback(action="lookup"),
    )
    builder.button(
        text="🔄 بروزرسانی آمار",
        callback_data=AdminPanelCallback(action="refresh"),
    )
    builder.adjust(1)
    return builder.as_markup()


def admin_majors_list_keyboard(summaries: list[MajorSummary]) -> InlineKeyboardMarkup:
    """Build inline list of majors plus add/back buttons for admins."""
    builder = InlineKeyboardBuilder()
    for summary in summaries:
        icon = "✅" if summary.major.is_active else "⛔️"
        builder.button(
            text=f"{icon} {summary.major.name} ({summary.student_count})",
            callback_data=AdminMajorCallback(action="view", major_id=summary.major.id),
        )
    builder.button(
        text="➕ افزودن رشته جدید",
        callback_data=AdminMajorCallback(action="add"),
    )
    builder.button(
        text="⬅️ بازگشت به پنل ادمین",
        callback_data=AdminPanelCallback(action="home"),
    )
    builder.adjust(1)
    return builder.as_markup()


def admin_major_detail_keyboard(summary: MajorSummary) -> InlineKeyboardMarkup:
    """Build edit/toggle/delete actions for a single major."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text="✏️ تغییر نام رشته",
        callback_data=AdminMajorCallback(action="rename", major_id=summary.major.id),
    )
    toggle_label = "⛔️ غیرفعال کردن" if summary.major.is_active else "✅ فعال کردن"
    builder.button(
        text=toggle_label,
        callback_data=AdminMajorCallback(action="toggle", major_id=summary.major.id),
    )
    if summary.student_count == 0:
        builder.button(
            text="🗑 حذف رشته",
            callback_data=AdminMajorCallback(action="delete", major_id=summary.major.id),
        )
    builder.button(
        text="⬅️ بازگشت به لیست رشته‌ها",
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
        text="✅ تایید هویت",
        callback_data=AdminReviewCallback(action="approve", student_id=student_id),
    )
    builder.button(
        text="❌ رد درخواست",
        callback_data=AdminReviewCallback(action="reject", student_id=student_id),
    )
    nav_count = 0
    if offset > 0:
        builder.button(
            text="⬅️ قبلی",
            callback_data=AdminPanelCallback(action="pending", offset=offset - 1),
        )
        nav_count += 1
    if offset + 1 < total:
        builder.button(
            text="بعدی ➡️",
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
