import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, BotCommandScopeAllPrivateChats, BotCommandScopeChat
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from fumchild.bot.handlers import build_root_router
from fumchild.bot.middlewares import DatabaseMiddleware
from fumchild.config import Settings
from fumchild.db.session import create_db_engine, create_session_factory

logger = logging.getLogger(__name__)


def create_bot(settings: Settings) -> Bot:
    """Create configured aiogram Bot instance."""
    return Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )


def create_dispatcher(
    *,
    settings: Settings,
    session_factory: async_sessionmaker[AsyncSession],
) -> Dispatcher:
    """Create Dispatcher with FSM storage, DB middleware, and routers."""
    dp = Dispatcher(
        storage=MemoryStorage(),
        settings=settings,
        session_factory=session_factory,
    )
    db_middleware = DatabaseMiddleware(session_factory)
    dp.message.outer_middleware(db_middleware)
    dp.callback_query.outer_middleware(db_middleware)
    dp.include_router(build_root_router())
    return dp


async def _configure_bot_profile(bot: Bot, settings: Settings) -> None:
    """Sync bot name, short description, and description with Telegram if changed."""
    if not settings.sync_bot_profile:
        return

    try:
        current_name = await bot.get_my_name()
        if settings.bot_name and current_name.name != settings.bot_name:
            await bot.set_my_name(name=settings.bot_name)
    except TelegramAPIError as exc:
        logger.warning("Failed to sync bot name: %s", exc)

    try:
        current_short = await bot.get_my_short_description()
        if (
            settings.bot_short_description
            and current_short.short_description != settings.bot_short_description
        ):
            await bot.set_my_short_description(short_description=settings.bot_short_description)
    except TelegramAPIError as exc:
        logger.warning("Failed to sync bot short description: %s", exc)

    try:
        current_desc = await bot.get_my_description()
        if settings.bot_description and current_desc.description != settings.bot_description:
            await bot.set_my_description(description=settings.bot_description)
    except TelegramAPIError as exc:
        logger.warning("Failed to sync bot description: %s", exc)


async def _configure_bot_commands(bot: Bot, settings: Settings) -> None:
    user_commands = [
        BotCommand(command="start", description="شروع / منوی اصلی"),
        BotCommand(command="parents", description="مشاهده والدهای من"),
        BotCommand(command="children", description="مشاهده فرزندان من"),
        BotCommand(command="request_parent", description="درخواست والد جدید"),
        BotCommand(command="profile", description="پروفایل من"),
        BotCommand(command="help", description="راهنما"),
        BotCommand(command="cancel", description="لغو عملیات فعلی"),
    ]
    try:
        await bot.set_my_commands(
            commands=user_commands,
            scope=BotCommandScopeAllPrivateChats(),
        )
    except TelegramAPIError as exc:
        logger.warning("Failed to set default bot commands: %s", exc)

    admin_commands = [
        *user_commands,
        BotCommand(command="admin", description="پنل مدیریت"),
        BotCommand(command="majors", description="مدیریت رشته‌های تحصیلی"),
        BotCommand(command="add_major", description="افزودن رشته جدید"),
    ]
    for admin_id in settings.admin_ids:
        try:
            await bot.set_my_commands(
                commands=admin_commands,
                scope=BotCommandScopeChat(chat_id=admin_id),
            )
        except TelegramAPIError as exc:
            logger.debug("Could not set admin commands for %s: %s", admin_id, exc)


async def configure_bot_metadata(bot: Bot, settings: Settings) -> None:
    """Apply bot profile metadata (name, descriptions) and command menus on startup."""
    await _configure_bot_profile(bot, settings)
    await _configure_bot_commands(bot, settings)


async def run_bot(settings: Settings) -> None:
    """Run bot polling loop and cleanly dispose resources on shutdown."""
    engine: AsyncEngine = create_db_engine(settings.database_url)
    session_factory = create_session_factory(engine)
    bot = create_bot(settings)
    dp = create_dispatcher(settings=settings, session_factory=session_factory)

    async def on_startup(bot: Bot) -> None:
        await configure_bot_metadata(bot, settings)
        logger.info("Bot startup completed (admins=%s)", settings.admin_ids)

    async def on_shutdown(bot: Bot) -> None:
        await engine.dispose()
        logger.info("Database engine disposed.")

    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)

    try:
        await bot.delete_webhook(drop_pending_updates=False)
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await bot.session.close()
