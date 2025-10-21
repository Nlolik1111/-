"""Точка входа для Telegram-бота."""

from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties

from bot.config import get_settings
from bot.database.session import Base, engine
from bot.handlers import get_routers


async def init_db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    settings = get_settings()
    await init_db()
    bot = Bot(token=settings.bot_token, default=DefaultBotProperties(parse_mode="Markdown"))
    dp = Dispatcher()
    dp.include_routers(*get_routers())
    logging.info("Бот запущен. Ожидание событий...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
