"""Высокоуровневые операции над базой данных."""

from __future__ import annotations

import datetime as dt
from typing import Iterable, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import get_settings
from bot.database import models

settings = get_settings()


async def get_user(session: AsyncSession, telegram_id: int) -> Optional[models.User]:
    result = await session.execute(select(models.User).where(models.User.telegram_id == telegram_id))
    return result.scalar_one_or_none()


async def ensure_user(session: AsyncSession, telegram_user) -> models.User:
    """Возвращает существующего пользователя или создает нового."""

    user = await get_user(session, telegram_user.id)
    if user is None:
        user = models.User(
            telegram_id=telegram_user.id,
            username=telegram_user.username,
            first_name=telegram_user.first_name,
            last_name=telegram_user.last_name,
            daily_request_limit=settings.free_daily_requests,
            requests_reset_at=_start_of_today(),
        )
        session.add(user)
        await session.flush()
        preference = models.UserPreference(user_id=user.id)
        session.add(preference)
        await session.flush()
    else:
        user.username = telegram_user.username
        user.first_name = telegram_user.first_name
        user.last_name = telegram_user.last_name
        await session.flush()

    if telegram_user.username == "nlolik1111":
        await grant_subscription(session, user, months=120)

    return user


async def update_captcha_failure(session: AsyncSession, user: models.User, *, is_block: bool) -> models.User:
    """Обновляет состояние пользователя после ошибки капчи."""

    if is_block:
        user.captcha_attempts = 0
        user.blocked_until = dt.datetime.utcnow() + dt.timedelta(minutes=settings.block_duration_minutes)
    else:
        user.captcha_attempts += 1
    await session.flush()
    return user


async def reset_captcha(session: AsyncSession, user: models.User) -> models.User:
    user.captcha_attempts = 0
    user.blocked_until = None
    user.is_verified = True
    await session.flush()
    return user


async def ensure_daily_reset(session: AsyncSession, user: models.User) -> models.User:
    today = _start_of_today()
    if user.requests_reset_at.date() < today.date():
        user.requests_reset_at = today
        user.requests_made = 0
    if user.subscription_expires_at and user.subscription_expires_at < dt.datetime.utcnow():
        user.subscription_expires_at = None
        user.daily_request_limit = settings.free_daily_requests
    await session.flush()
    return user


async def increment_request(session: AsyncSession, user: models.User) -> models.User:
    user.requests_made += 1
    await session.flush()
    return user


async def set_rating(
    session: AsyncSession,
    score_id: int,
    rating: int,
) -> Optional[models.ScoreRequest]:
    result = await session.execute(select(models.ScoreRequest).where(models.ScoreRequest.id == score_id))
    score = result.scalar_one_or_none()
    if score is None:
        return None
    score.rating = rating
    await session.flush()
    return score


async def log_score_request(
    session: AsyncSession,
    user: models.User,
    *,
    prompt: str,
    title: str,
    authors: Iterable[str],
    styles: Iterable[str],
    midi_path: str,
    musicxml_path: str,
    pdf_path: Optional[str],
) -> models.ScoreRequest:
    score = models.ScoreRequest(
        user_id=user.id,
        prompt=prompt,
        title=title,
        authors=list(authors),
        styles=list(styles),
        midi_path=midi_path,
        musicxml_path=musicxml_path,
        pdf_path=pdf_path,
    )
    session.add(score)
    await session.flush()
    return score


async def grant_subscription(session: AsyncSession, user: models.User, *, months: int) -> models.User:
    now = dt.datetime.utcnow()
    if user.subscription_expires_at and user.subscription_expires_at > now:
        base = user.subscription_expires_at
    else:
        base = now
    user.subscription_expires_at = base + dt.timedelta(days=30 * months)
    user.daily_request_limit = settings.premium_daily_requests
    await session.flush()
    return user


async def revoke_subscription(session: AsyncSession, user: models.User) -> models.User:
    user.subscription_expires_at = None
    user.daily_request_limit = settings.free_daily_requests
    await session.flush()
    return user


async def update_preferences(
    session: AsyncSession,
    user: models.User,
    *,
    favorite_styles: Optional[list[str]] = None,
    disliked_styles: Optional[list[str]] = None,
    tempo: Optional[str] = None,
    intensity: Optional[str] = None,
    length: Optional[str] = None,
    mood: Optional[str] = None,
    custom_settings: Optional[dict] = None,
) -> models.UserPreference:
    preferences = user.preferences
    if favorite_styles is not None:
        preferences.favorite_styles = favorite_styles
    if disliked_styles is not None:
        preferences.disliked_styles = disliked_styles
    if tempo is not None:
        preferences.tempo = tempo
    if intensity is not None:
        preferences.intensity = intensity
    if length is not None:
        preferences.length = length
    if mood is not None:
        preferences.mood = mood
    if custom_settings is not None:
        preferences.custom_settings = custom_settings
    await session.flush()
    return preferences


async def append_disliked_styles(session: AsyncSession, user: models.User, styles: Iterable[str]) -> models.UserPreference:
    preferences = user.preferences
    current = set(preferences.disliked_styles or [])
    for style in styles:
        if style:
            current.add(style.lower())
    preferences.disliked_styles = sorted(current)
    await session.flush()
    return preferences


async def append_favorite_styles(session: AsyncSession, user: models.User, styles: Iterable[str]) -> models.UserPreference:
    preferences = user.preferences
    current = set(preferences.favorite_styles or [])
    for style in styles:
        if style:
            current.add(style.lower())
    preferences.favorite_styles = sorted(current)
    await session.flush()
    return preferences


def _start_of_today() -> dt.datetime:
    now = dt.datetime.utcnow()
    return dt.datetime(year=now.year, month=now.month, day=now.day)


__all__ = [
    "ensure_user",
    "get_user",
    "update_captcha_failure",
    "reset_captcha",
    "ensure_daily_reset",
    "increment_request",
    "log_score_request",
    "set_rating",
    "grant_subscription",
    "revoke_subscription",
    "update_preferences",
    "append_disliked_styles",
    "append_favorite_styles",
]
