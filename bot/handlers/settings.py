"""Настройки предпочтений пользователя."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot.database import crud
from bot.database.session import get_session
from bot.keyboards.main import main_menu_keyboard, settings_keyboard

router = Router(name="settings")


tempo_cycle = ["adagio", "andante", "moderato", "allegro", "presto"]
intensity_cycle = ["мягкая", "сбалансированная", "выразительная", "энергичная"]
length_cycle = ["короткая (1-2 мин)", "средняя (3-4 мин)", "протяженная (5+ мин)"]
mood_cycle = ["спокойная", "драматичная", "эпическая", "радостная"]


class SettingsStates(StatesGroup):
    waiting_favorites = State()
    waiting_disliked = State()


def _next_value(current: str, variants: list[str]) -> str:
    if current not in variants:
        return variants[0]
    idx = variants.index(current)
    return variants[(idx + 1) % len(variants)]


def _settings_text(preferences) -> str:
    favorite = ", ".join(preferences.favorite_styles) if preferences.favorite_styles else "—"
    disliked = ", ".join(preferences.disliked_styles) if preferences.disliked_styles else "—"
    return (
        "🎛 *Музыкальные настройки*\n"
        f"> Темп: {preferences.tempo}\n"
        f"> Интенсивность: {preferences.intensity}\n"
        f"> Длина: {preferences.length}\n"
        f"> Настроение: {preferences.mood}\n"
        f"> Любимые стили: {favorite}\n"
        f"> Стоп-стили: {disliked}"
    )


async def _render_settings(message: Message, user, *, edit: bool = False) -> None:
    text = _settings_text(user.preferences)
    if edit:
        await message.edit_text(text, parse_mode="Markdown", reply_markup=settings_keyboard(user.preferences))
    else:
        await message.answer(text, parse_mode="Markdown", reply_markup=settings_keyboard(user.preferences))


@router.message(F.text == "⚙️ Настройки")
async def open_settings(message: Message, state: FSMContext) -> None:
    await state.clear()
    if not message.from_user:
        return
    async with get_session() as session:
        user = await crud.ensure_user(session, message.from_user)
        await _render_settings(message, user)


@router.callback_query(F.data == "settings:tempo")
async def change_tempo(callback: CallbackQuery) -> None:
    await callback.answer()
    if not callback.from_user:
        return
    async with get_session() as session:
        user = await crud.ensure_user(session, callback.from_user)
        new_value = _next_value(user.preferences.tempo, tempo_cycle)
        await crud.update_preferences(session, user, tempo=new_value)
        await _render_settings(callback.message, user, edit=True)


@router.callback_query(F.data == "settings:intensity")
async def change_intensity(callback: CallbackQuery) -> None:
    await callback.answer()
    if not callback.from_user:
        return
    async with get_session() as session:
        user = await crud.ensure_user(session, callback.from_user)
        new_value = _next_value(user.preferences.intensity, intensity_cycle)
        await crud.update_preferences(session, user, intensity=new_value)
        await _render_settings(callback.message, user, edit=True)


@router.callback_query(F.data == "settings:length")
async def change_length(callback: CallbackQuery) -> None:
    await callback.answer()
    if not callback.from_user:
        return
    async with get_session() as session:
        user = await crud.ensure_user(session, callback.from_user)
        new_value = _next_value(user.preferences.length, length_cycle)
        await crud.update_preferences(session, user, length=new_value)
        await _render_settings(callback.message, user, edit=True)


@router.callback_query(F.data == "settings:mood")
async def change_mood(callback: CallbackQuery) -> None:
    await callback.answer()
    if not callback.from_user:
        return
    async with get_session() as session:
        user = await crud.ensure_user(session, callback.from_user)
        new_value = _next_value(user.preferences.mood, mood_cycle)
        await crud.update_preferences(session, user, mood=new_value)
        await _render_settings(callback.message, user, edit=True)


@router.callback_query(F.data == "settings:favorites")
async def ask_favorites(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    if not callback.from_user:
        return
    await state.set_state(SettingsStates.waiting_favorites)
    await callback.message.answer(
        "Напишите любимые стили через запятую.",
        reply_markup=main_menu_keyboard(),
    )


@router.callback_query(F.data == "settings:disliked")
async def ask_disliked(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    if not callback.from_user:
        return
    await state.set_state(SettingsStates.waiting_disliked)
    await callback.message.answer(
        "Напишите стили, которые стоит избегать, через запятую.",
        reply_markup=main_menu_keyboard(),
    )


@router.message(SettingsStates.waiting_favorites)
async def save_favorites(message: Message, state: FSMContext) -> None:
    values = [part.strip() for part in (message.text or "").split(",") if part.strip()]
    if not message.from_user:
        return
    async with get_session() as session:
        user = await crud.ensure_user(session, message.from_user)
        await crud.update_preferences(session, user, favorite_styles=values)
        await message.answer("Любимые стили обновлены.", reply_markup=main_menu_keyboard())
        await _render_settings(message, user)
    await state.clear()


@router.message(SettingsStates.waiting_disliked)
async def save_disliked(message: Message, state: FSMContext) -> None:
    values = [part.strip() for part in (message.text or "").split(",") if part.strip()]
    if not message.from_user:
        return
    async with get_session() as session:
        user = await crud.ensure_user(session, message.from_user)
        await crud.update_preferences(session, user, disliked_styles=values)
        await message.answer("Стоп-стили обновлены.", reply_markup=main_menu_keyboard())
        await _render_settings(message, user)
    await state.clear()


__all__ = ["router", "SettingsStates"]
