"""Генерация и проверка капчи."""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Tuple


@dataclass(slots=True)
class Captcha:
    question: str
    answer: str


class CaptchaService:
    """Создает текстовые капчи повышенной сложности."""

    @staticmethod
    def generate() -> Captcha:
        variants = [
            _generate_math_captcha,
            _generate_sequence_captcha,
            _generate_word_captcha,
        ]
        generator = random.choice(variants)
        return generator()

    @staticmethod
    def verify(captcha: Captcha, value: str) -> bool:
        return captcha.answer.strip().lower() == value.strip().lower()


def _generate_math_captcha() -> Captcha:
    a = random.randint(10, 99)
    b = random.randint(10, 99)
    c = random.randint(1, 9)
    question = f"Решите выражение: ({a} + {b}) × {c}"
    answer = str((a + b) * c)
    return Captcha(question, answer)


def _generate_sequence_captcha() -> Captcha:
    start = random.randint(1, 9)
    step = random.randint(2, 6)
    numbers = [start + i * step for i in range(5)]
    missing_index = random.randint(1, 3)
    answer = str(numbers[missing_index])
    numbers[missing_index] = "?"
    sequence = ", ".join(map(str, numbers))
    question = f"Найдите пропущенное число в прогрессии: {sequence}"
    return Captcha(question, answer)


def _generate_word_captcha() -> Captcha:
    words: Tuple[Tuple[str, str], ...] = (
        ("forte", "forte"),
        ("mezzo", "mezzo"),
        ("adagio", "adagio"),
        ("vivace", "vivace"),
        ("andante", "andante"),
    )
    word, answer = random.choice(words)
    scrambled = "".join(random.sample(word, len(word)))
    question = f"Соберите музыкальный термин из букв: {scrambled}"
    return Captcha(question, answer)


__all__ = ["Captcha", "CaptchaService"]
