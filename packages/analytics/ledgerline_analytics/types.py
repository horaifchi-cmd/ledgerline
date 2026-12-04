"""Typed inputs and outputs for the deterministic engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

class AnalysisError(ValueError):
    """Input cannot be analysed without inventing or mixing data."""

    def __init__(self, code: str, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}

@dataclass(frozen=True)
class Bar:
    t: datetime
    o: float
    h: float
    l: float
    c: float
    v: int
    source: str = "fixture-synthetic"
    adjusted: bool = True

    @property
    def local_t(self) -> datetime:
        return self.t.astimezone(UTC)

@dataclass(frozen=True)
class Report:
    payload: dict[str, Any]
    output_hash: str

    def to_dict(self) -> dict[str, Any]:
        return self.payload

    @property
    def status(self) -> str:
        return str(self.payload.get("status", "failed"))
