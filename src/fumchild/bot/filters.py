from aiogram.filters import BaseFilter
from aiogram.types import TelegramObject

from fumchild.config import Settings


class AdminFilter(BaseFilter):
    """Allow access only to Telegram users configured in ``Settings.admin_ids``."""

    async def __call__(self, event: TelegramObject, settings: Settings) -> bool:
        from_user = getattr(event, "from_user", None)
        return from_user is not None and from_user.id in settings.admin_ids
