import asyncio

from fumchild.bot.app import run_bot
from fumchild.config import get_settings
from fumchild.logging_setup import configure_logging


def main() -> None:
    """CLI entrypoint for launching the FUM Child Telegram bot."""
    settings = get_settings()
    configure_logging(settings.log_level)
    asyncio.run(run_bot(settings))


if __name__ == "__main__":
    main()
