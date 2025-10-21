"""Обработчики старта и капчи."""

from __future__ import annotations

import datetime as dt

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, ReplyKeyboardRemove

from bot.database import crud
from bot.database.session import get_session
from bot.keyboards.main import main_menu_keyboard
from bot.services.captcha import CaptchaService
from bot.utils.formatting import format_quote_block

router = Router(name="start")


class CaptchaStates(StatesGroup):
    waiting_for_answer = State()


@router.message(CommandStart())
async def command_start(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    async with get_session() as session:
        user = await crud.ensure_user(session, message.from_user)
        await crud.ensure_daily_reset(session, user)
        if user.blocked_until and user.blocked_until > dt.datetime.utcnow():
            remaining = user.blocked_until - dt.datetime.utcnow()
            minutes = max(1, int(remaining.total_seconds() // 60))
            await message.answer(
                "🚫 Доступ временно ограничен. Попробуйте снова через "
                f"{minutes} мин.",
                reply_markup=ReplyKeyboardRemove(),
            )
            return
        greeting = (
            "*Добро пожаловать в Piano Atelier!*\n"
            + format_quote_block([
                "«Музыка — это дыхание сердца.»",
                "*Создавайте живые фортепианные истории вместе с ИИ.*",
            ])
        )
        await message.answer(greeting, parse_mode="Markdown")
        if user.is_verified:
            await message.answer(
                "🪄 Готовы сочинять? Выберите действие ниже.",
                reply_markup=main_menu_keyboard(),
            )
            await state.clear()
            return
        captcha = CaptchaService.generate()
        await state.set_state(CaptchaStates.waiting_for_answer)
        await state.update_data(captcha_answer=captcha.answer)
        await message.answer(
            "Перед тем как приступить к генерации партитур, подтвердите, что вы не бот.\n\n"
            f"*{captcha.question}*",
            parse_mode="Markdown",
            reply_markup=ReplyKeyboardRemove(),
        )


@router.message(CaptchaStates.waiting_for_answer)
async def process_captcha(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    data = await state.get_data()
    expected = data.get("captcha_answer", "")
    async with get_session() as session:
        user = await crud.ensure_user(session, message.from_user)
        if user.blocked_until and user.blocked_until > dt.datetime.utcnow():
            await message.answer("⏳ Подождите немного и попробуйте снова.")
            await state.clear()
            return
        answer = (message.text or "").strip()
        if answer.lower() == expected.lower():
            await crud.reset_captcha(session, user)
            await message.answer(
                "✅ Проверка пройдена! Открываю главное меню.",
                reply_markup=main_menu_keyboard(),
            )
            await state.clear()
            return
        attempts = user.captcha_attempts + 1
        is_block = attempts >= 3
        await crud.update_captcha_failure(session, user, is_block=is_block)
        if is_block:
            await message.answer(
                "🚨 Слишком много неверных ответов. Доступ временно заблокирован на 5 минут.",
                reply_markup=ReplyKeyboardRemove(),
            )
            await state.clear()
            return
        captcha = CaptchaService.generate()
        await state.update_data(captcha_answer=captcha.answer)
        remaining = max(0, 3 - attempts)
        await message.answer(
            f"Ответ неверный. Осталось попыток: {remaining}.\n\n"
            f"*{captcha.question}*",
            parse_mode="Markdown",
        )
