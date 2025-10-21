"""Определения клавиатур."""

from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.button(text="🎼 Создать партитуру")
    builder.row(
        KeyboardButton(text="🧾 Профиль"),
        KeyboardButton(text="⚙️ Настройки"),
    )
    builder.row(KeyboardButton(text="⭐ Подписка"))
    builder.adjust(1)
    return builder.as_markup(resize_keyboard=True)


def feedback_keyboard(score_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="👍", callback_data=f"feedback:up:{score_id}")
    builder.button(text="👎", callback_data=f"feedback:down:{score_id}")
    builder.adjust(2)
    return builder.as_markup()


def difficulty_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="🎵 Новичок", callback_data="score:difficulty:novice")
    builder.button(text="🎶 Опытный", callback_data="score:difficulty:experienced")
    builder.button(text="🎼 Продвинутый", callback_data="score:difficulty:advanced")
    builder.adjust(1)
    return builder.as_markup()


def composer_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="Бетховен", callback_data="score:composer:beethoven")
    builder.button(text="Моцарт", callback_data="score:composer:mozart")
    builder.button(text="Шопен", callback_data="score:composer:chopin")
    builder.button(text="Дебюсси", callback_data="score:composer:debussy")
    builder.adjust(2)
    return builder.as_markup()


def subscription_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="Оформить подписку", callback_data="subscription:checkout")
    builder.adjust(1)
    return builder.as_markup()


def subscription_plan_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="1 месяц — 100⭐", callback_data="subscription:plan:1m")
    builder.button(text="3 месяца — 250⭐", callback_data="subscription:plan:3m")
    builder.button(text="12 месяцев — 1000⭐", callback_data="subscription:plan:12m")
    builder.button(text="↩️ Назад", callback_data="subscription:back")
    builder.adjust(1)
    return builder.as_markup()


def settings_keyboard(preferences) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=f"Темп: {preferences.tempo}", callback_data="settings:tempo")
    builder.button(text=f"Интенсивность: {preferences.intensity}", callback_data="settings:intensity")
    builder.button(text=f"Длина: {preferences.length}", callback_data="settings:length")
    builder.button(text=f"Настроение: {preferences.mood}", callback_data="settings:mood")
    builder.button(text="Изменить любимые стили", callback_data="settings:favorites")
    builder.button(text="Изменить стоп-стили", callback_data="settings:disliked")
    builder.adjust(1)
    return builder.as_markup()


__all__ = [
    "main_menu_keyboard",
    "feedback_keyboard",
    "difficulty_keyboard",
    "composer_keyboard",
    "subscription_keyboard",
    "subscription_plan_keyboard",
    "settings_keyboard",
]
