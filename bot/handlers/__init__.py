"""Регистрация всех роутеров."""

from __future__ import annotations

from aiogram import Router

from . import feedback, profile, score, settings, start, subscription

__all__ = [
    "start",
    "score",
    "profile",
    "subscription",
    "settings",
    "feedback",
    "get_routers",
]


def get_routers() -> list[Router]:
    return [
        start.router,
        score.router,
        profile.router,
        subscription.router,
        settings.router,
        feedback.router,
    ]
