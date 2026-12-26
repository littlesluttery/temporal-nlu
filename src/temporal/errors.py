"""Domain-level exceptions for the temporal parser."""

from __future__ import annotations

from typing import Any, Dict, Optional


class TemporalError(Exception):
    """Base class for all errors raised by this package."""


class RequestValidationError(TemporalError):
    """Raised when a parse request contains invalid or unsupported input."""

    def __init__(self, code: str, message: str, field: Optional[str] = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.field = field

    def to_error(self) -> Dict[str, Any]:
        error: Dict[str, Any] = {"code": self.code, "message": self.message}
        if self.field is not None:
            error["field"] = self.field
        return {"error": error}
