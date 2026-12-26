"""Calendar layer package. Importing it registers all built-in providers."""

from __future__ import annotations

from .cn import CnCalendarProvider
from .intl import IntlCalendarProvider, available_countries
from .provider import CalendarProvider, get_provider, register, supported_countries

register(CnCalendarProvider())
for _country in available_countries():
    register(IntlCalendarProvider.from_country(_country))

__all__ = [
    "CalendarProvider",
    "get_provider",
    "register",
    "supported_countries",
]
