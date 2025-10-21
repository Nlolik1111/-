"""Утилиты для управления подписками."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice

from bot.config import get_settings


@dataclass(slots=True)
class SubscriptionPlan:
    code: str
    title: str
    months: int
    price_stars: int

    @property
    def telegram_price(self) -> LabeledPrice:
        return LabeledPrice(label=self.title, amount=self.price_stars)


class SubscriptionCatalog:
    """Набор доступных планов подписки."""

    def __init__(self) -> None:
        self.plans = {
            "1m": SubscriptionPlan(code="1m", title="1 месяц", months=1, price_stars=100),
            "3m": SubscriptionPlan(code="3m", title="3 месяца", months=3, price_stars=250),
            "12m": SubscriptionPlan(code="12m", title="12 месяцев", months=12, price_stars=1000),
        }

    def get(self, code: str) -> SubscriptionPlan | None:
        return self.plans.get(code)

    def all(self) -> Iterable[SubscriptionPlan]:
        return self.plans.values()


async def send_subscription_invoice(bot: Bot, chat_id: int, plan: SubscriptionPlan, *, payload: str) -> None:
    settings = get_settings()
    if not settings.payment_provider_token:
        raise RuntimeError("Payment provider token is not configured.")
    pay_keyboard = InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="Оплатить ⭐", pay=True)]]
    )
    await bot.send_invoice(
        chat_id=chat_id,
        title=f"Подписка на {plan.title}",
        description="Доступ к премиум-генерации партитур и увеличенный лимит запросов",
        payload=payload,
        provider_token=settings.payment_provider_token,
        currency="XTR",
        prices=[plan.telegram_price],
        start_parameter=f"premium_{plan.code}",
        need_name=False,
        need_email=False,
        reply_markup=pay_keyboard,
    )


__all__ = ["SubscriptionCatalog", "SubscriptionPlan", "send_subscription_invoice"]
