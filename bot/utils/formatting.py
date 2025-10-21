"""Форматирование текстов и прогресс-баров."""

from __future__ import annotations

from typing import Iterable


def build_progress_bar(percent: int, *, length: int = 12) -> str:
    filled = int(length * percent / 100)
    filled = min(length, max(0, filled))
    bar = "🟩" * filled + "⬜" * (length - filled)
    return bar


def format_quote_block(lines: Iterable[str]) -> str:
    return "\n".join(f"> {line}" for line in lines)


__all__ = ["build_progress_bar", "format_quote_block"]
