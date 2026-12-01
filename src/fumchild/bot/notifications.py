import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from fumchild.bot.keyboards import admin_review_keyboard, reapply_inline_keyboard
from fumchild.bot.texts import (
    MSG_NOTIFY_CHILD_NEW_PARENT_TITLE,
    MSG_NOTIFY_PARENT_NEW_CHILD_TITLE,
    format_admin_card_caption,
    format_child_assignment_notification,
    format_parent_assignment_notification,
    format_rejection_notification,
)
from fumchild.config import Settings
from fumchild.db.models import Student
from fumchild.services.matching import MatchAssignment

logger = logging.getLogger(__name__)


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
    child_title: str = MSG_NOTIFY_CHILD_NEW_PARENT_TITLE,
    parent_title: str = MSG_NOTIFY_PARENT_NEW_CHILD_TITLE,
) -> None:
    """Safely notify both parent and child about a newly formed mentorship link."""
    if notify_child:
        child_msg = format_child_assignment_notification(assignment, title=child_title)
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
        parent_msg = format_parent_assignment_notification(assignment, title=parent_title)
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
    try:
        await bot.send_message(
            chat_id=student.telegram_id,
            text=format_rejection_notification(student),
            reply_markup=reapply_inline_keyboard(),
        )
    except TelegramAPIError as exc:
        logger.warning("Failed to notify rejected student %s: %s", student.telegram_id, exc)
