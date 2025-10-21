"""Логика работы с пользовательскими предпочтениями."""

from __future__ import annotations

from typing import Iterable

from bot.database import crud, models


class PreferenceService:
    """Обновление и анализ предпочтений пользователя."""

    async def record_negative_feedback(self, session, user: models.User, styles: Iterable[str]) -> None:
        await crud.append_disliked_styles(session, user, styles)

    async def record_positive_feedback(self, session, user: models.User, styles: Iterable[str]) -> None:
        await crud.append_favorite_styles(session, user, styles)

    def build_generation_request(
        self,
        user: models.User,
        *,
        prompt: str,
        title: str,
        authors: list[str],
        styles: list[str],
        difficulty: str,
        composer: str,
        is_premium: bool,
    ):
        preferences = user.preferences
        return {
            "prompt": prompt,
            "title": title,
            "authors": authors,
            "styles": styles,
            "preferred_tempo": preferences.tempo,
            "intensity": preferences.intensity,
            "length": preferences.length,
            "mood": preferences.mood,
            "disliked_styles": preferences.disliked_styles,
            "favorite_styles": preferences.favorite_styles,
            "difficulty": difficulty,
            "composer_profile": composer,
            "is_premium": is_premium,
        }


__all__ = ["PreferenceService"]
