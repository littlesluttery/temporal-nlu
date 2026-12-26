"""Rule registry by language."""

from __future__ import annotations

from typing import Dict, Tuple

from .base import Candidate, RegexRule, Rule
from .composers import compose
from .en import RULES as EN_RULES
from .zh import RULES as ZH_RULES

RULES_BY_LANGUAGE: Dict[str, Tuple[Rule, ...]] = {
    "zh": ZH_RULES,
    "en": EN_RULES,
}

__all__ = ["Candidate", "RegexRule", "Rule", "RULES_BY_LANGUAGE", "compose"]
