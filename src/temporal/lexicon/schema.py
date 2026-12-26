"""Declarative lexicon schema."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable


@dataclass(frozen=True)
class Lexeme:
    """One surface form and its semantic payload."""

    surface: str
    kind: str
    value: Any
    language: str
    priority: int = 0


def alternation(words: Iterable[str]) -> str:
    """Build a regex alternation with longer surfaces first."""

    ordered = sorted(set(words), key=len, reverse=True)
    return "|".join(ordered)
