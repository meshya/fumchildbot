from aiogram import Router
from aiogram.enums import ParseMode
from aiogram.types import (
    InlineQuery,
    InlineQueryResultArticle,
    InlineQueryResultsButton,
    InputTextMessageContent,
)
from sqlalchemy.ext.asyncio import AsyncSession

from fumchild.bot.texts import (
    INLINE_BTN_PENDING,
    INLINE_BTN_REGISTER,
    INLINE_BTN_REJECTED,
    INLINE_FAMILY_RESULT_ID,
    format_inline_family_description,
    format_inline_family_message,
    format_inline_family_title,
)
from fumchild.db.models import StudentStatus
from fumchild.services.registration import get_student_family


async def handle_inline_query(
    inline_query: InlineQuery,
    session: AsyncSession,
) -> None:
    """Return a single inline text message with the user's parents, siblings, and children."""
    family = await get_student_family(session, inline_query.from_user.id)

    if family is None:
        await inline_query.answer(
            results=[],
            cache_time=0,
            is_personal=True,
            button=InlineQueryResultsButton(text=INLINE_BTN_REGISTER, start_parameter="start"),
        )
        return

    if family.student.status == StudentStatus.PENDING:
        await inline_query.answer(
            results=[],
            cache_time=0,
            is_personal=True,
            button=InlineQueryResultsButton(text=INLINE_BTN_PENDING, start_parameter="start"),
        )
        return

    if family.student.status == StudentStatus.REJECTED:
        await inline_query.answer(
            results=[],
            cache_time=0,
            is_personal=True,
            button=InlineQueryResultsButton(text=INLINE_BTN_REJECTED, start_parameter="start"),
        )
        return

    result = InlineQueryResultArticle(
        id=INLINE_FAMILY_RESULT_ID,
        title=format_inline_family_title(family),
        description=format_inline_family_description(family),
        input_message_content=InputTextMessageContent(
            message_text=format_inline_family_message(family),
            parse_mode=ParseMode.HTML,
        ),
    )
    await inline_query.answer(
        results=[result],
        cache_time=0,
        is_personal=True,
    )


def build_inline_router() -> Router:
    """Create fresh router for Telegram inline queries."""
    router = Router(name="inline")
    router.inline_query.register(handle_inline_query)
    return router
