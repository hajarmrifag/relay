"""Stable, actionable error envelopes shared by the library and CLI."""

from typing import Any


class RelayError(Exception):
    def __init__(self, code: str, message: str, hint: str, **context: Any) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.hint = hint
        self.context = context

    def as_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "hint": self.hint,
            "context": self.context,
        }
