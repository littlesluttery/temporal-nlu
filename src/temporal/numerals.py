"""Numeral parsing for Chinese and English time expressions."""

from __future__ import annotations

from typing import Dict, Optional

_CN_DIGITS: Dict[str, int] = {
    "零": 0,
    "〇": 0,
    "一": 1,
    "二": 2,
    "两": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
}

_CN_UNITS: Dict[str, int] = {"十": 10, "百": 100, "千": 1000}

_EN_SMALL: Dict[str, int] = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
}

_EN_TENS: Dict[str, int] = {
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
}


def parse_chinese_number(text: str) -> Optional[int]:
    """Parse an Arabic integer or a Chinese numeral up to thousands."""

    if not text:
        return None
    if text.isdigit() and text.isascii():
        return int(text)

    total = 0
    section = 0
    number = 0
    seen = False
    previous_was_digit = False

    for char in text:
        if char in _CN_DIGITS:
            if previous_was_digit:
                return None
            number = _CN_DIGITS[char]
            previous_was_digit = True
            seen = True
        elif char in _CN_UNITS:
            unit = _CN_UNITS[char]
            if number == 0:
                number = 1
            section += number * unit
            number = 0
            previous_was_digit = False
            seen = True
        else:
            return None

    if not seen:
        return None
    return total + section + number


def parse_english_number(text: str) -> Optional[int]:
    """Parse an Arabic integer or basic English number words (up to 999)."""

    cleaned = text.strip().lower()
    if not cleaned:
        return None
    if cleaned.isdigit() and cleaned.isascii():
        return int(cleaned)
    if cleaned == "a":
        return 1

    words = cleaned.replace("-", " ").split()
    total = 0
    current = 0
    matched = False

    for word in words:
        if word in _EN_SMALL:
            current += _EN_SMALL[word]
            matched = True
        elif word in _EN_TENS:
            current += _EN_TENS[word]
            matched = True
        elif word == "hundred":
            if current == 0:
                return None
            current *= 100
            matched = True
        else:
            return None

    if not matched:
        return None
    return total + current
