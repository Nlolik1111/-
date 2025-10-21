"""Обработчик профиля пользователя."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.types import Message

from bot.database import crud
from bot.database.session import get_session
from bot.keyboards.main import main_menu_keyboard
from bot.utils.formatting import format_quote_block

router = Router(name="profile")


@router.message(F.text == "🧾 Профиль")
async def show_profile(message: Message) -> None:
    if not message.from_user:
        return
    async with get_session() as session:
        user = await crud.ensure_user(session, message.from_user)
        await crud.ensure_daily_reset(session, user)
        requests_left = max(0, user.daily_request_limit - user.requests_made)
        subscription_status = "✅ Активна" if user.is_subscribed else "❌ Отсутствует"
        expiry = (
            user.subscription_expires_at.strftime("%d.%m.%Y") if user.subscription_expires_at else "—"
        )
        profile_lines = [
            f"Имя пользователя: {message.from_user.username or '—'}",
            f"ID: {message.from_user.id}",
            f"Запросов в день: {user.daily_request_limit}",
            f"Осталось сегодня: {requests_left}",
            f"Подписка: {subscription_status}",
            f"До: {expiry}",
        ]
        text = "📇 *Ваш профиль*\n" + format_quote_block(profile_lines)
        await message.answer(text, parse_mode="Markdown", reply_markup=main_menu_keyboard())


__all__ = ["router"]
