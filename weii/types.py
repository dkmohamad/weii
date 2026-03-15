from __future__ import annotations

import dataclasses
from collections.abc import AsyncIterator
from typing import Protocol, runtime_checkable

__all__ = [
    "BoardNotFound",
    "BoardReader",
    "BoardReading",
    "ButtonPress",
    "SensorReading",
]


# ---------------------------------------------------------------------------
# Data types
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True, slots=True)
class SensorReading:
    """Individual sensor values in kilograms."""

    top_left: float
    top_right: float
    bottom_left: float
    bottom_right: float


@dataclasses.dataclass(frozen=True, slots=True)
class BoardReading:
    """A complete frame from the balance board."""

    sensors: SensorReading
    total_weight: float  # kg
    cop: tuple[float, float]  # (x, y) normalised to [-1, 1]
    timestamp: float  # time.monotonic()


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class ButtonPress(Exception):
    """Raised when the user presses the board button (BTN_A)."""


class BoardNotFound(Exception):
    """Raised when no Wii Balance Board is detected."""


# ---------------------------------------------------------------------------
# Protocol
# ---------------------------------------------------------------------------


@runtime_checkable
class BoardReader(Protocol):
    async def read(self) -> BoardReading: ...

    async def stream(self) -> AsyncIterator[BoardReading]: ...

    def close(self) -> None: ...

    def __enter__(self) -> BoardReader: ...

    def __exit__(self, *exc: object) -> None: ...
