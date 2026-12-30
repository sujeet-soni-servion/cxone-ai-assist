"""Mask obvious sensitive data before it is processed, stored or sent to a model."""
import re

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
CARD = re.compile(r"\b\d(?:[ -]?\d){12,18}\b")


def _luhn(digits: str) -> bool:
    total = 0
    for i, d in enumerate(int(c) for c in reversed(digits)):
        total += d if i % 2 == 0 else (d * 2 - 9 if d > 4 else d * 2)
    return total % 10 == 0


def redact(text: str) -> str:
    text = EMAIL.sub("[email]", text)
    return CARD.sub(lambda m: "[card]" if _luhn(re.sub(r"\D", "", m[0])) else m[0], text)
