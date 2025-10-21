"""Определения моделей базы данных."""

from __future__ import annotations

import datetime as dt
from typing import Optional

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from bot.database.session import Base


class User(Base):
    """Пользователь Telegram."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    username: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    first_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    last_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    captcha_attempts: Mapped[int] = mapped_column(Integer, default=0)
    blocked_until: Mapped[Optional[dt.datetime]] = mapped_column(DateTime, nullable=True)
    daily_request_limit: Mapped[int] = mapped_column(Integer, default=5)
    requests_made: Mapped[int] = mapped_column(Integer, default=0)
    requests_reset_at: Mapped[dt.datetime] = mapped_column(DateTime, default=lambda: dt.datetime.utcnow())
    subscription_expires_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=lambda: dt.datetime.utcnow())
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, default=lambda: dt.datetime.utcnow(), onupdate=lambda: dt.datetime.utcnow())

    preferences: Mapped["UserPreference"] = relationship(
        "UserPreference",
        back_populates="user",
        uselist=False,
        lazy="selectin",  # <-- добавь это
    )
    score_requests: Mapped[list["ScoreRequest"]] = relationship("ScoreRequest", back_populates="user")

    @property
    def is_subscribed(self) -> bool:
        """Проверяет, действует ли подписка."""

        if self.subscription_expires_at is None:
            return False
        return self.subscription_expires_at >= dt.datetime.utcnow()

    def __repr__(self) -> str:  # pragma: no cover - отладочная информация
        return f"User(id={self.id!r}, telegram_id={self.telegram_id!r})"


class UserPreference(Base):
    """Музыкальные предпочтения пользователя."""

    __tablename__ = "user_preferences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    favorite_styles: Mapped[list[str]] = mapped_column(JSON, default=list)
    disliked_styles: Mapped[list[str]] = mapped_column(JSON, default=list)
    tempo: Mapped[str] = mapped_column(String(50), default="moderato")
    intensity: Mapped[str] = mapped_column(String(50), default="сбалансированная")
    length: Mapped[str] = mapped_column(String(50), default="средняя (3-4 мин)")
    mood: Mapped[str] = mapped_column(String(50), default="выразительная")
    custom_settings: Mapped[dict] = mapped_column(JSON, default=dict)

    user: Mapped[User] = relationship("User", back_populates="preferences")


class ScoreRequest(Base):
    """История запросов на генерацию партитуры."""

    __tablename__ = "score_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    prompt: Mapped[str] = mapped_column(String, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    authors: Mapped[list[str]] = mapped_column(JSON, default=list)
    styles: Mapped[list[str]] = mapped_column(JSON, default=list)
    midi_path: Mapped[str] = mapped_column(String, nullable=False)
    musicxml_path: Mapped[str] = mapped_column(String, nullable=False)
    pdf_path: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=lambda: dt.datetime.utcnow())
    rating: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    user: Mapped[User] = relationship("User", back_populates="score_requests")


__all__ = ["User", "UserPreference", "ScoreRequest"]
