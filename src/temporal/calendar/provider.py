"""Calendar provider protocol and global registry."""

from __future__ import annotations

from datetime import date
from typing import Dict, Optional, Protocol, Tuple

from ..errors import RequestValidationError
from ..models import DateSegment


class CalendarProvider(Protocol):
    """Minimal calendar interface consumed by the resolver and service layer."""

    country: str
    label: str

    def covers(self, year: int) -> bool:
        """Whether the provider has authoritative data for ``year``."""

    def is_holiday(self, day: date) -> bool:
        """Whether ``day`` is a statutory holiday."""

    def is_workday(self, day: date) -> bool:
        """Whether ``day`` is a working day (including make-up workdays)."""

    def holiday_name(self, day: date) -> Optional[str]:
        """Return the statutory holiday name for ``day`` if any."""

    def holiday_segments(self, name: str, year: int) -> Tuple[DateSegment, ...]:
        """Return holiday date ranges for a canonical holiday name in ``year``."""


_PROVIDERS: Dict[str, CalendarProvider] = {}


def register(provider: CalendarProvider) -> None:
    _PROVIDERS[provider.country.upper()] = provider


def supported_countries() -> Tuple[str, ...]:
    return tuple(sorted(_PROVIDERS))


def get_provider(country: str) -> CalendarProvider:
    key = (country or "").strip().upper()
    if key not in _PROVIDERS:
        raise RequestValidationError(
            "UNSUPPORTED_COUNTRY", "Unsupported country: {0}".format(country), "country"
        )
    return _PROVIDERS[key]
