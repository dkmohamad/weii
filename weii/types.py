from __future__ import annotations

import dataclasses
from collections.abc import AsyncIterator, Iterator
from typing import Protocol, runtime_checkable

__all__ = [
    "BoardNotFound",
    "BoardReader",
    "BoardReading",
    "ButtonPress",
    "ReadingUnstable",
    "SensorReading",
    "WeighResult",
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


@dataclasses.dataclass(frozen=True, slots=True)
class WeighResult:
    """Summary of a weighing session."""

    weight: float  # median kg
    cop: tuple[float, float]  # median (x, y) normalised to [-1, 1]
    samples: int  # number of readings collected
    iqr: float = 0.0  # interquartile range of weight readings (kg)


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class ButtonPress(Exception):
    """Raised when the user presses the board button (BTN_A)."""


class ReadingUnstable(Exception):
    """Raised when the measurement does not settle within bounds."""


class BoardNotFound(Exception):
    """Raised when no Wii Balance Board is detected."""


# ---------------------------------------------------------------------------
# Protocol
# ---------------------------------------------------------------------------


@runtime_checkable
class BoardReader(Protocol):
    async def read(self) -> BoardReading: ...

    async def weigh(self) -> WeighResult: ...

    async def stream(self) -> AsyncIterator[BoardReading]: ...

    def read_sync(self) -> BoardReading: ...

    def weigh_sync(self) -> WeighResult: ...

    def stream_sync(self) -> Iterator[BoardReading]: ...

    def close(self) -> None: ...

    def __enter__(self) -> BoardReader: ...

    def __exit__(self, *exc: object) -> None: ...
