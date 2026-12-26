"""Rule protocol, candidate model and regex-based rule implementation."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable, Iterable, Optional, Pattern, Protocol

from ..ast_nodes import Expr


@dataclass(frozen=True)
class Candidate:
    """A candidate match produced by a rule or composer."""

    start: int
    end: int
    expr: Expr
    priority: int
    confidence: float
    source: str

    @property
    def length(self) -> int:
        return self.end - self.start


class Rule(Protocol):
    """Protocol implemented by rule objects (built-in rules are RegexRule)."""

    rule_id: str
    language: str
    priority: int
    confidence: float

    def find(self, text: str) -> Iterable[Candidate]: ...


@dataclass(frozen=True)
class RegexRule:
    """A compiled regular expression plus a builder turning matches into AST."""

    rule_id: str
    language: str
    priority: int
    confidence: float
    pattern: Pattern[str]
    builder: Callable[[re.Match], Optional[Expr]]

    def find(self, text: str) -> Iterable[Candidate]:
        for match in self.pattern.finditer(text):
            expr = self.builder(match)
            if expr is not None:
                yield Candidate(
                    start=match.start(),
                    end=match.end(),
                    expr=expr,
                    priority=self.priority,
                    confidence=self.confidence,
                    source=self.rule_id,
                )


def compile_pattern(pattern: str, flags: int = 0) -> Pattern[str]:
    return re.compile(pattern, flags)
