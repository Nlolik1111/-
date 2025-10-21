"""Обработка отзывов о партитурах."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery

from bot.database import crud
from bot.database.session import get_session
from bot.services.preferences import PreferenceService

router = Router(name="feedback")
preference_service = PreferenceService()


@router.callback_query(F.data.startswith("feedback:"))
async def handle_feedback(callback: CallbackQuery) -> None:
    parts = callback.data.split(":")
    if len(parts) != 3:
        await callback.answer()
        return
    direction, score_id_raw = parts[1], parts[2]
    try:
        score_id = int(score_id_raw)
    except ValueError:
        await callback.answer()
        return
    rating = 1 if direction == "up" else -1
    async with get_session() as session:
        score = await crud.set_rating(session, score_id, rating)
        if not score:
            await callback.answer("Партитура не найдена", show_alert=True)
            return
        await session.refresh(score, attribute_names=["user"])
        user = score.user
        if rating > 0:
            await preference_service.record_positive_feedback(session, user, score.styles)
            response = "Спасибо! Запомнили, что такой стиль вам нравится."
        else:
            await preference_service.record_negative_feedback(session, user, score.styles)
            response = "Учитываем ваш отзыв и будем избегать таких комбинаций."
    await callback.answer(response, show_alert=False)
    try:
        await callback.message.edit_reply_markup(None)
    except Exception:  # pragma: no cover - кнопки могли быть удалены
        pass


__all__ = ["router"]
