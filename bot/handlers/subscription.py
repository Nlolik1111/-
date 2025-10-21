"""Обработчики подписки."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message, PreCheckoutQuery

from bot.database import crud
from bot.database.session import get_session
from bot.keyboards.main import main_menu_keyboard, subscription_keyboard, subscription_plan_keyboard
from bot.services.subscription import SubscriptionCatalog, send_subscription_invoice

router = Router(name="subscription")
catalog = SubscriptionCatalog()


def _subscription_overview_text(is_active: bool) -> str:
    headline = "🌟 *Подписка Piano Atelier*"
    benefits = "\n".join(
        [
            "• до 20 генераций в день",
            "• улучшенное качество MIDI и партитур",
            "• больше вариантов обработки стилей",
            "• доступ к приоритетной очереди и дополнительным стилям",
        ]
    )
    base_features = "\n".join(
        [
            "• до 5 генераций в день",
            "• стандартные тембры и эффекты",
            "• базовые настройки предпочтений",
        ]
    )
    status_line = "Подписка активна ✅" if is_active else "Подписка не оформлена ❌"
    return (
        f"{headline}\n\n"
        f"🔓 *Бесплатно:*\n{base_features}\n\n"
        f"💎 *Premium:*\n{benefits}\n\n"
        f"_{status_line}_"
    )


@router.message(F.text == "⭐ Подписка")
async def show_subscription(message: Message) -> None:
    if not message.from_user:
        return
    async with get_session() as session:
        user = await crud.ensure_user(session, message.from_user)
        text = _subscription_overview_text(user.is_subscribed)
        await message.answer(text, parse_mode="Markdown", reply_markup=subscription_keyboard())


@router.callback_query(F.data == "subscription:checkout")
async def open_subscription_plans(callback: CallbackQuery) -> None:
    await callback.answer()
    await callback.message.edit_text(
        "Выберите срок подписки:",
        reply_markup=subscription_plan_keyboard(),
    )


@router.callback_query(F.data == "subscription:back")
async def back_to_overview(callback: CallbackQuery) -> None:
    await callback.answer()
    if not callback.from_user:
        return
    async with get_session() as session:
        user = await crud.ensure_user(session, callback.from_user)
        text = _subscription_overview_text(user.is_subscribed)
        await callback.message.edit_text(text, parse_mode="Markdown", reply_markup=subscription_keyboard())


@router.callback_query(F.data.startswith("subscription:plan:"))
async def handle_plan_selection(callback: CallbackQuery) -> None:
    plan_code = callback.data.split(":")[-1]
    plan = catalog.get(plan_code)
    if not plan:
        await callback.answer("План недоступен", show_alert=True)
        return
    if not callback.from_user:
        return
    payload = f"subscription:{plan.code}"
    try:
        bot = callback.message.bot
        await send_subscription_invoice(bot, callback.from_user.id, plan, payload=payload)
    except RuntimeError as exc:
        await callback.answer(str(exc), show_alert=True)
        return
    await callback.answer("Счет отправлен", show_alert=False)
    await callback.message.answer(
        f"Счет на {plan.title} отправлен. Оплата через Telegram Stars.",
        reply_markup=main_menu_keyboard(),
    )


@router.pre_checkout_query()
async def process_pre_checkout(pre_checkout_query: PreCheckoutQuery) -> None:
    await pre_checkout_query.answer(ok=True)


@router.message(F.successful_payment)
async def process_successful_payment(message: Message) -> None:
    if not message.from_user:
        return
    payload = message.successful_payment.invoice_payload
    if not payload.startswith("subscription:"):
        return
    plan_code = payload.split(":")[-1]
    plan = catalog.get(plan_code)
    if not plan:
        return
    async with get_session() as session:
        user = await crud.ensure_user(session, message.from_user)
        await crud.grant_subscription(session, user, months=plan.months)
    await message.answer(
        "Спасибо! Подписка активирована. Приятного музицирования!",
        reply_markup=main_menu_keyboard(),
    )


__all__ = ["router"]
