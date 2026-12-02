from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, User
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from fumchild.services.registration import sync_telegram_username


class DatabaseMiddleware(BaseMiddleware):
    """Provide an async SQLAlchemy session per update and keep username fresh."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        async with self._session_factory() as session:
            data["session"] = session
            event_user: User | None = data.get("event_from_user") or getattr(
                event, "from_user", None
            )
            if event_user is not None:
                await sync_telegram_username(
                    session,
                    telegram_id=event_user.id,
                    username=event_user.username,
                )
            return await handler(event, data)
