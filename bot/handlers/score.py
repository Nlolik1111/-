"""Обработчики генерации партитур."""

from __future__ import annotations

import asyncio
import re
from typing import List

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import BufferedInputFile, CallbackQuery, Message

from bot.config import get_settings
from bot.database import crud
from bot.database.session import get_session
from bot.keyboards.main import (
    composer_keyboard,
    difficulty_keyboard,
    feedback_keyboard,
    main_menu_keyboard,
)
from bot.services.preferences import PreferenceService
from bot.services.score_generation import (
    COMPOSER_LABELS,
    DIFFICULTY_LABELS,
    ScoreGenerationRequest,
    ScoreGenerationService,
)
from bot.utils.formatting import build_progress_bar

router = Router(name="score")


class ScoreStates(StatesGroup):
    waiting_prompt = State()
    waiting_difficulty = State()
    waiting_composer = State()
    waiting_title = State()
    waiting_authors = State()
    waiting_styles = State()


settings = get_settings()
preference_service = PreferenceService()
score_service = ScoreGenerationService(settings.data_dir)

progress_phrases = [
    (10, "Собираю вдохновение..."),
    (35, "Создаю основные мотивы"),
    (55, "Пишу фортепианную партию"),
    (75, "Шлифую гармонию"),
    (90, "Еще немного"),
    (100, "Финализирую партитуру"),
]


@router.message(F.text == "🎼 Создать партитуру")
async def initiate_score_creation(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    async with get_session() as session:
        user = await crud.ensure_user(session, message.from_user)
        await crud.ensure_daily_reset(session, user)
        if not user.is_verified:
            await message.answer("Сначала пройдите проверку /start.")
            return
        if user.requests_made >= user.daily_request_limit:
            await message.answer(
                "🚦 Лимит генераций на сегодня исчерпан. Попробуйте позже или оформите подписку для увеличения лимита.",
                reply_markup=main_menu_keyboard(),
            )
            return
        await state.set_state(ScoreStates.waiting_prompt)
        await state.update_data(user_id=user.id)
        await message.answer(
            "🎹 *Опишите атмосферу будущей пьесы.*\n"
            "Добавьте эмоции, сюжет, настроение — все, что поможет ИИ сочинить музыку.",
            parse_mode="Markdown",
        )


@router.message(ScoreStates.waiting_prompt)
async def receive_prompt(message: Message, state: FSMContext) -> None:
    prompt = (message.text or "").strip()
    if not prompt:
        await message.answer("Пожалуйста, опишите музыкальную идею словами.")
        return
    await state.update_data(prompt=prompt)
    await state.set_state(ScoreStates.waiting_difficulty)
    await message.answer(
        "🎚 *Выберите сложность исполнения.*",
        parse_mode="Markdown",
        reply_markup=difficulty_keyboard(),
    )


@router.message(ScoreStates.waiting_difficulty)
async def wait_for_difficulty(message: Message) -> None:
    await message.answer("Пожалуйста, выберите сложность с помощью кнопок ниже.")


@router.callback_query(ScoreStates.waiting_difficulty, F.data.startswith("score:difficulty:"))
async def choose_difficulty(callback: CallbackQuery, state: FSMContext) -> None:
    _, _, difficulty = callback.data.partition("score:difficulty:")
    if difficulty not in DIFFICULTY_LABELS:
        await callback.answer("Неизвестный уровень сложности.", show_alert=True)
        return
    await state.update_data(difficulty=difficulty)
    label = DIFFICULTY_LABELS[difficulty]
    if callback.message:
        await callback.message.edit_text(
            f"Сложность: *{label}*",
            parse_mode="Markdown",
        )
        await callback.message.answer(
            "🎼 *Выберите композиторский уровень вдохновения.*",
            parse_mode="Markdown",
            reply_markup=composer_keyboard(),
        )
    await state.set_state(ScoreStates.waiting_composer)
    await callback.answer()


@router.message(ScoreStates.waiting_composer)
async def wait_for_composer(message: Message) -> None:
    await message.answer("Выберите стиль композитора через кнопки под сообщением.")


@router.callback_query(ScoreStates.waiting_composer, F.data.startswith("score:composer:"))
async def choose_composer(callback: CallbackQuery, state: FSMContext) -> None:
    _, _, composer = callback.data.partition("score:composer:")
    if composer not in COMPOSER_LABELS:
        await callback.answer("Неизвестный композитор.", show_alert=True)
        return
    await state.update_data(composer=composer)
    if callback.message:
        await callback.message.edit_text(
            f"Композитор: *{COMPOSER_LABELS[composer]}*",
            parse_mode="Markdown",
        )
        await callback.message.answer(
            "✨ *Как назовем произведение?*",
            parse_mode="Markdown",
        )
    await state.set_state(ScoreStates.waiting_title)
    await callback.answer()


@router.message(ScoreStates.waiting_title)
async def receive_title(message: Message, state: FSMContext) -> None:
    title = (message.text or "").strip()
    if not title:
        await message.answer("Название не может быть пустым. Попробуйте снова.")
        return
    await state.update_data(title=title)
    await state.set_state(ScoreStates.waiting_authors)
    await message.answer(
        "🖋 *Укажите авторов через запятую.* Если авторов нет, напишите `-`.",
        parse_mode="Markdown",
    )


@router.message(ScoreStates.waiting_authors)
async def receive_authors(message: Message, state: FSMContext) -> None:
    raw = (message.text or "").strip()
    authors: List[str]
    if raw == "-":
        authors = []
    else:
        authors = [part.strip() for part in raw.split(",") if part.strip()]
    await state.update_data(authors=authors)
    await state.set_state(ScoreStates.waiting_styles)
    await message.answer(
        "🎨 *Опишите стили или референсы через запятую.* Напишите в любом формате, например: `что-то вроде Вивальди`, `эпично, с кульминацией`.",
        parse_mode="Markdown",
    )


@router.message(ScoreStates.waiting_styles)
async def receive_styles(message: Message, state: FSMContext) -> None:
    raw = (message.text or "").strip()
    styles = [part.strip() for part in raw.split(",") if part.strip()]
    await state.update_data(styles=styles or ["не указан"])
    data = await state.get_data()
    await state.clear()
    difficulty = data.get("difficulty", "novice")
    composer = data.get("composer", "beethoven")

    async with get_session() as session:
        user = await crud.ensure_user(session, message.from_user)
        await crud.ensure_daily_reset(session, user)
        if user.requests_made >= user.daily_request_limit:
            await message.answer(
                "🚦 Лимит генераций на сегодня исчерпан. Попробуйте позже или оформите подписку для увеличения лимита.",
                reply_markup=main_menu_keyboard(),
            )
            return
        await crud.increment_request(session, user)
        await session.refresh(user, attribute_names=["preferences"])
        await user.awaitable_attrs.preferences
        generation_payload = preference_service.build_generation_request(
            user,
            prompt=data["prompt"],
            title=data["title"],
            authors=data.get("authors", []),
            styles=data["styles"],
            difficulty=difficulty,
            composer=composer,
            is_premium=user.is_subscribed,
        )
        request_model = ScoreGenerationRequest(**generation_payload)
        progress_message = await message.answer("Запускаю творческий процесс...")
        generation_task = asyncio.create_task(score_service.generate(request_model))
        try:
            for percent, phrase in progress_phrases:
                if generation_task.done():
                    break
                bar = build_progress_bar(percent)
                await progress_message.edit_text(
                    f"{bar} {percent}%\n_{phrase}_",
                    parse_mode="Markdown",
                )
                await asyncio.sleep(0.9 if not user.is_subscribed else 0.45)
            result = await generation_task
        except Exception as exc:  # pragma: no cover - логирование в будущем
            await progress_message.edit_text(
                "⚠️ Произошла ошибка генерации. Попробуйте повторить запрос позже.",
            )
            raise
        midi_path, musicxml_path, pdf_path = score_service.persist_result(user.id, result)
        await progress_message.edit_text(
            f"{build_progress_bar(100)} 100%\n_Музыка готова!_",
            parse_mode="Markdown",
        )
        score = await crud.log_score_request(
            session,
            user,
            prompt=data["prompt"],
            title=data["title"],
            authors=data.get("authors", []),
            styles=data["styles"],
            midi_path=midi_path,
            musicxml_path=musicxml_path,
            pdf_path=pdf_path,
        )
    tempo_line = f"Темп: {result.tempo_bpm} BPM"
    key_line = f"Лад: {result.key_signature}"
    difficulty_label = result.difficulty_label
    composer_label = result.composer_label
    caption = (
        f"*{data['title']}*\n"
        f"{tempo_line}\n{key_line}\n"
        f"Сложность: {difficulty_label}\n"
        f"Стиль: {composer_label}\n"
        f"Структура: {result.structure_summary}"
    )
    safe_title = re.sub(r"[^a-zA-Z0-9а-яА-Я]+", "_", data["title"]).strip("_") or "score"
    audio = BufferedInputFile(result.midi_bytes, filename=f"{safe_title}.mid")
    await message.answer_audio(audio, caption=caption, parse_mode="Markdown")
    pdf = BufferedInputFile(result.pdf_bytes, filename=f"{safe_title}.pdf")
    caption_notes = (
        f"Ноты *{data['title']}*\n"
        f"Сложность: {difficulty_label}\n"
        f"Стиль: {composer_label}\n"
        "Оцените результат:"
    )
    await message.answer_document(
        pdf,
        caption=caption_notes,
        parse_mode="Markdown",
        reply_markup=feedback_keyboard(score.id),
    )


__all__ = ["router", "ScoreStates"]
