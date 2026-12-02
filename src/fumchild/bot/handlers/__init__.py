from aiogram import F, Router
from aiogram.enums import ChatType

from fumchild.bot.handlers.admin import build_admin_router
from fumchild.bot.handlers.common import build_common_router
from fumchild.bot.handlers.inline import build_inline_router
from fumchild.bot.handlers.registration import build_registration_router
from fumchild.bot.handlers.student import build_student_router


def build_root_router() -> Router:
    """Build root router with private-chat sub-routers and global inline query router."""
    root = Router(name="root")
    root.message.filter(F.chat.type == ChatType.PRIVATE)
    root.callback_query.filter(F.message.chat.type == ChatType.PRIVATE)

    root.include_router(build_inline_router())
    root.include_router(build_common_router())
    root.include_router(build_admin_router())
    root.include_router(build_registration_router())
    root.include_router(build_student_router())
    return root
