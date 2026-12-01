import logging

from aiogram import Bot, html
from aiogram.exceptions import TelegramAPIError

from fumchild.bot.keyboards import admin_review_keyboard, reapply_inline_keyboard
from fumchild.config import Settings
from fumchild.db.models import Gender, ParentChildLink, Student, StudentStatus
from fumchild.services.majors import MajorSummary
from fumchild.services.matching import MatchAssignment
from fumchild.services.registration import AdminStats

logger = logging.getLogger(__name__)


def format_gender(gender: Gender) -> str:
    """Return Persian label for a student gender."""
    return "پسر (آقا)" if gender == Gender.MALE else "دختر (خانم)"


def format_status(status: StudentStatus) -> str:
    """Return Persian label for verification status."""
    if status == StudentStatus.APPROVED:
        return "✅ تایید شده"
    if status == StudentStatus.PENDING:
        return "⏳ در انتظار تایید ادمین"
    return "❌ رد شده"


def format_telegram_contact(student: Student) -> str:
    """Format clickable Telegram link and optional @username safely in HTML."""
    name_link = f'<a href="tg://user?id={student.telegram_id}">{html.quote(student.full_name)}</a>'
    if student.telegram_username:
        return f"{name_link} (@{html.quote(student.telegram_username)})"
    return f"{name_link} (آیدی: <code>{student.telegram_id}</code>)"


def format_peer_block(student: Student, *, distance: int, slot: int, role_label: str) -> str:
    """Format details of an assigned parent or child for display in Telegram."""
    major_name = html.quote(student.major.name)
    return (
        f"{slot}. <b>{role_label}:</b> {format_telegram_contact(student)}\n"
        f"   • رشته: <b>{major_name}</b> | ورودی: <b>{student.entry_year}</b>\n"
        f"   • جنسیت: {format_gender(student.gender)} | دو رقم آخر: "
        f"<code>{student.last_two_digits:02d}</code> (فاصله دایره‌ای: {distance})"
    )


def format_student_summary_block(
    *,
    full_name: str,
    student_number: str,
    entry_year: int,
    last_two_digits: int,
    major_name: str,
    gender: Gender,
) -> str:
    """Format student fields for confirmation preview."""
    return (
        f"👤 <b>نام و نام خانوادگی:</b> {html.quote(full_name)}\n"
        f"🎓 <b>شماره دانشجویی:</b> <code>{html.quote(student_number)}</code>\n"
        f"📚 <b>رشته تحصیلی:</b> <b>{html.quote(major_name)}</b>\n"
        f"📅 <b>سال ورود (برآورد از ۳ رقم اول):</b> <b>{entry_year}</b>\n"
        f"🔢 <b>دو رقم آخر:</b> <code>{last_two_digits:02d}</code>\n"
        f"⚧ <b>جنسیت:</b> {format_gender(gender)}"
    )


def format_student_model_summary(student: Student) -> str:
    """Format persisted student summary block."""
    return format_student_summary_block(
        full_name=student.full_name,
        student_number=student.student_number,
        entry_year=student.entry_year,
        last_two_digits=student.last_two_digits,
        major_name=student.major.name,
        gender=student.gender,
    )


def format_admin_card_caption(student: Student) -> str:
    """Format verification photo caption sent to admins."""
    return (
        "🪪 <b>درخواست تایید هویت دانشجو</b>\n\n"
        f"{format_student_model_summary(student)}\n"
        f"📱 <b>تلگرام:</b> {format_telegram_contact(student)}\n"
        f"📌 <b>وضعیت:</b> {format_status(student.status)}"
    )


def format_profile_message(
    student: Student,
    *,
    max_parents: int,
    max_children: int,
) -> str:
    """Format the student's personal profile summary."""
    return (
        "👤 <b>پروفایل دانشجویی شما</b>\n\n"
        f"{format_student_model_summary(student)}\n"
        f"📌 <b>وضعیت حساب:</b> {format_status(student.status)}\n"
        f"👨‍👧 <b>تعداد والدها:</b> {len(student.parent_links)} از {max_parents}\n"
        f"👶 <b>تعداد فرزندان:</b> {len(student.child_links)} از {max_children}"
    )


def format_parents_list_message(student: Student, *, max_parents: int) -> str:
    """Format list of assigned parents for a student."""
    links: list[ParentChildLink] = student.parent_links
    if not links:
        return (
            "👨‍👧 <b>والدهای من</b>\n\n"
            "شما هنوز والدی دریافت نکرده‌اید.\n"
            "اگر دانشجوی سال بالایی هم‌رشته با ظرفیت خالی در سیستم باشد، "
            "با دکمه «درخواست والد جدید» می‌توانید والد دریافت کنید."
        )

    lines = [
        f"👨‍👧 <b>والدهای من ({len(links)} از {max_parents})</b>\n",
        *[
            format_peer_block(
                link.parent,
                distance=link.circular_distance,
                slot=idx,
                role_label="والد",
            )
            for idx, link in enumerate(links, start=1)
        ],
    ]
    if len(links) < max_parents:
        lines.append(
            f"\nمی‌توانید تا {max_parents - len(links)} والد دیگر هم درخواست دهید."
        )
    return "\n\n".join(lines)


def format_children_list_message(student: Student, *, max_children: int) -> str:
    """Format list of assigned children for a student."""
    links: list[ParentChildLink] = student.child_links
    if not links:
        return (
            "👶 <b>فرزندان من</b>\n\n"
            "هنوز فرزندی به شما اختصاص داده نشده است.\n"
            f"ظرفیت فعلی شما: <b>۰ از {max_children}</b> فرزند."
        )

    lines = [
        f"👶 <b>فرزندان من ({len(links)} از {max_children})</b>\n",
        *[
            format_peer_block(
                link.child,
                distance=link.circular_distance,
                slot=idx,
                role_label="فرزند",
            )
            for idx, link in enumerate(links, start=1)
        ],
    ]
    return "\n\n".join(lines)


def format_admin_stats_message(stats: AdminStats) -> str:
    """Format admin dashboard statistics message."""
    return (
        "🛠 <b>پنل مدیریت ربات</b>\n\n"
        f"👥 کل ثبت‌نام‌ها: <b>{stats.total_students}</b>\n"
        f"⏳ در انتظار تایید: <b>{stats.pending_students}</b>\n"
        f"✅ تایید شده: <b>{stats.approved_students}</b>\n"
        f"❌ رد شده: <b>{stats.rejected_students}</b>\n"
        f"🕊 تاییدشده بدون والد: <b>{stats.approved_without_parents}</b>\n"
        f"🔗 کل پیوندهای والد-فرزند: <b>{stats.total_links}</b>\n"
        f"📚 رشته‌های فعال / کل: <b>{stats.active_majors} / {stats.total_majors}</b>"
    )


def format_majors_list_message(summaries: list[MajorSummary]) -> str:
    """Format major management overview message for admins."""
    if not summaries:
        return (
            "📚 <b>مدیریت رشته‌های تحصیلی</b>\n\n"
            "هنوز هیچ رشته‌ای ثبت نشده است.\n"
            "برای تعریف اولین رشته، دکمه «➕ افزودن رشته جدید» را بزنید "
            "یا از دستور <code>/add_major نام رشته</code> استفاده کنید."
        )

    lines = [
        "📚 <b>مدیریت رشته‌های تحصیلی</b>",
        "برای ویرایش، تغییر وضعیت یا حذف هر رشته روی آن کلیک کنید:\n",
    ]
    for idx, summary in enumerate(summaries, start=1):
        status_icon = "✅ فعال" if summary.major.is_active else "⛔️ غیرفعال"
        lines.append(
            f"{idx}. <b>{html.quote(summary.major.name)}</b> — "
            f"{status_icon} ({summary.student_count} دانشجو)"
        )
    return "\n".join(lines)


def format_major_detail_message(summary: MajorSummary) -> str:
    """Format single major detail card for admin actions."""
    status_text = "✅ فعال (قابل انتخاب در ثبت‌نام)" if summary.major.is_active else "⛔️ غیرفعال"
    return (
        "📚 <b>جزئیات رشته تحصیلی</b>\n\n"
        f"• <b>نام رشته:</b> {html.quote(summary.major.name)}\n"
        f"• <b>وضعیت:</b> {status_text}\n"
        f"• <b>تعداد دانشجویان ثبت‌شده:</b> {summary.student_count}"
    )


def format_admin_lookup_message(
    student: Student,
    *,
    max_parents: int,
    max_children: int,
) -> str:
    """Format detailed student report for admin lookup."""
    parents_str = (
        "\n".join(
            f"  • {html.quote(link.parent.full_name)} "
            f"(<code>{html.quote(link.parent.student_number)}</code>, "
            f"فاصله {link.circular_distance})"
            for link in student.parent_links
        )
        or "  — ندارد"
    )
    children_str = (
        "\n".join(
            f"  • {html.quote(link.child.full_name)} "
            f"(<code>{html.quote(link.child.student_number)}</code>, "
            f"فاصله {link.circular_distance})"
            for link in student.child_links
        )
        or "  — ندارد"
    )
    return (
        "🔎 <b>نتیجه جستجوی دانشجو</b>\n\n"
        f"{format_student_model_summary(student)}\n"
        f"📱 <b>تلگرام:</b> {format_telegram_contact(student)}\n"
        f"📌 <b>وضعیت:</b> {format_status(student.status)}\n\n"
        f"👨‍👧 <b>والدها ({len(student.parent_links)}/{max_parents}):</b>\n{parents_str}\n\n"
        f"👶 <b>فرزندان ({len(student.child_links)}/{max_children}):</b>\n{children_str}"
    )


WELCOME_TEXT = (
    "🎓 <b>سلام! به ربات والد و فرزند دانشجویی خوش آمدید.</b>\n\n"
    "در این ربات هر دانشجو با دانشجویان سال بالایی <b>هم‌رشته</b> خود هم‌مسیر می‌شود:\n"
    "• هر دانشجو می‌تواند تا <b>۳ والد</b> داشته باشد و برای دانشجویان ورودی جدیدتر "
    "تا <b>۳ فرزند</b> بپذیرد.\n"
    "• انتخاب والد فقط بین دانشجویان <b>هم‌رشته</b> و بر اساس نزدیک‌ترین "
    "<b>دو رقم آخر شماره دانشجویی</b> به صورت دایره‌ای "
    "(مثلاً <code>99</code> به <code>00</code> نزدیک‌تر از <code>97</code> است) انجام می‌شود.\n\n"
    "برای شروع ثبت‌نام، لطفاً <b>شماره دانشجویی</b> خود را ارسال کنید:"
)

HELP_TEXT = (
    "ℹ️ <b>راهنمای ربات والد و فرزند</b>\n\n"
    "۱. هنگام ثبت‌نام باید شماره دانشجویی، نام و نام خانوادگی، رشته تحصیلی، جنسیت و "
    "عکس کارت دانشجویی خود را ارسال کنید.\n"
    "۲. پس از تایید هویت توسط ادمین، در صورت وجود دانشجوی سال بالایی هم‌رشته با ظرفیت خالی، "
    "اولین <b>والد</b> به صورت خودکار به شما معرفی می‌شود.\n"
    "۳. اگر هنوز والدی برایتان یافت نشد یا مایل به داشتن والدهای بیشتر هستید، می‌توانید از دکمه "
    "«➕ درخواست والد جدید» استفاده کنید (سقف: ۳ والد).\n"
    "۴. شما نیز می‌توانید سرپرست حداکثر ۳ دانشجوی ورودی جدیدتر هم‌رشته (فرزند) باشید.\n\n"
    "دستورهای مفید:\n"
    "• /start — شروع یا منوی اصلی\n"
    "• /parents — مشاهده والدهای من\n"
    "• /children — مشاهده فرزندان من\n"
    "• /request_parent — درخواست والد جدید\n"
    "• /profile — پروفایل من\n"
    "• /cancel — لغو عملیات فعلی"
)


async def send_admin_verification_cards(
    bot: Bot,
    settings: Settings,
    student: Student,
) -> int:
    """Send student card photo with approve/reject buttons to all configured admins."""
    caption = format_admin_card_caption(student)
    markup = admin_review_keyboard(student.id)
    sent = 0
    for admin_id in settings.admin_ids:
        try:
            await bot.send_photo(
                chat_id=admin_id,
                photo=student.card_photo_file_id,
                caption=caption,
                reply_markup=markup,
            )
            sent += 1
        except TelegramAPIError as exc:
            logger.warning("Failed to send verification card to admin %s: %s", admin_id, exc)
    return sent


async def notify_new_assignment(
    bot: Bot,
    assignment: MatchAssignment,
    *,
    notify_child: bool = True,
    notify_parent: bool = True,
    child_title: str = "🎉 یک والد جدید به شما اختصاص یافت!",
    parent_title: str = "👶 یک فرزند جدید به شما اختصاص یافت!",
) -> None:
    """Safely notify both parent and child about a newly formed mentorship link."""
    if notify_child:
        parent_block = format_peer_block(
            assignment.parent,
            distance=assignment.circular_distance,
            slot=assignment.parent_slot,
            role_label="والد",
        )
        child_msg = (
            f"<b>{child_title}</b>\n\n"
            f"{parent_block}\n\n"
            "می‌توانید از طریق لینک بالا به ایشان پیام دهید."
        )
        try:
            await bot.send_message(chat_id=assignment.child.telegram_id, text=child_msg)
        except TelegramAPIError as exc:
            logger.warning(
                "Failed to notify child %s about assignment %s: %s",
                assignment.child.telegram_id,
                assignment.link_id,
                exc,
            )

    if notify_parent:
        child_block = format_peer_block(
            assignment.child,
            distance=assignment.circular_distance,
            slot=assignment.child_slot,
            role_label="فرزند",
        )
        parent_msg = (
            f"<b>{parent_title}</b>\n\n"
            f"{child_block}\n\n"
            "می‌توانید از طریق لینک بالا به ایشان خوش‌آمد بگویید."
        )
        try:
            await bot.send_message(chat_id=assignment.parent.telegram_id, text=parent_msg)
        except TelegramAPIError as exc:
            logger.warning(
                "Failed to notify parent %s about assignment %s: %s",
                assignment.parent.telegram_id,
                assignment.link_id,
                exc,
            )


async def notify_student_rejected(bot: Bot, student: Student) -> None:
    """Safely notify a student that their registration was rejected."""
    text = (
        "❌ <b>متاسفانه درخواست ثبت‌نام شما توسط ادمین تایید نشد.</b>\n\n"
        "لطفاً از خوانا بودن تصویر کارت دانشجویی و صحت شماره دانشجویی اطمینان حاصل کرده و "
        "دوباره ثبت‌نام کنید."
    )
    if student.rejection_reason:
        text += f"\n\n📝 <b>توضیح ادمین:</b> {html.quote(student.rejection_reason)}"
    try:
        await bot.send_message(
            chat_id=student.telegram_id,
            text=text,
            reply_markup=reapply_inline_keyboard(),
        )
    except TelegramAPIError as exc:
        logger.warning("Failed to notify rejected student %s: %s", student.telegram_id, exc)
