from __future__ import annotations

import asyncio
import statistics
import time
from collections.abc import AsyncIterator, Iterator

import evdev
from evdev import ecodes

from weii.types import (
    BoardNotFound,
    BoardReading,
    ButtonPress,
    SensorReading,
    WeighResult,
)

__all__ = ["Board"]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

# evdev ABS codes → sensor position
_SENSOR_MAP = {
    ecodes.ABS_HAT1X: "top_left",
    ecodes.ABS_HAT0X: "top_right",
    ecodes.ABS_HAT0Y: "bottom_right",
    ecodes.ABS_HAT1Y: "bottom_left",
}


def _build_reading(raw: dict[str, float]) -> BoardReading:
    """Build a *BoardReading* from a dict of sensor values (kg)."""
    tl = raw["top_left"]
    tr = raw["top_right"]
    bl = raw["bottom_left"]
    br = raw["bottom_right"]
    total = tl + tr + bl + br

    if total > 0:
        x = ((tr + br) - (tl + bl)) / total
        y = ((tl + tr) - (bl + br)) / total
    else:
        x, y = 0.0, 0.0

    return BoardReading(
        sensors=SensorReading(
            top_left=tl, top_right=tr, bottom_left=bl, bottom_right=br
        ),
        total_weight=total,
        cop=(x, y),
        timestamp=time.monotonic(),
    )


# ---------------------------------------------------------------------------
# Board
# ---------------------------------------------------------------------------


class Board:
    """Async-first interface to a Wii Balance Board via *evdev*.

    Use :meth:`discover` to find the board, then use as a context manager::

        with Board.discover() as board:
            reading = board.read_sync()
    """

    def __init__(self, device: evdev.InputDevice) -> None:
        self._device = device
        self._opened = False

    # -- Discovery ----------------------------------------------------------

    @classmethod
    def discover(cls) -> Board:
        """Find a connected Wii Balance Board.

        Returns an *inert* Board instance — you must enter a context manager
        (or call methods directly) before reading.

        Raises :class:`BoardNotFound` if no board is connected.
        """
        for path in evdev.list_devices():
            dev = evdev.InputDevice(path)
            if dev.name == "Nintendo Wii Remote Balance Board":
                return cls(dev)
        raise BoardNotFound("No Wii Balance Board found")

    # -- Context manager ----------------------------------------------------

    def __enter__(self) -> Board:
        self._opened = True
        return self

    def __exit__(self, *exc: object) -> None:
        self._device.close()
        self._opened = False

    def close(self) -> None:
        self.__exit__(None, None, None)

    # -- Async API ----------------------------------------------------------

    async def read(self) -> BoardReading:
        """Read a single complete frame.

        Raises :class:`ButtonPress` if ``BTN_A`` is pressed.
        """
        raw: dict[str, float] = {}
        async for event in self._device.async_read_loop():
            if event.code in _SENSOR_MAP:
                raw[_SENSOR_MAP[event.code]] = event.value / 100.0
            elif event.code == ecodes.BTN_A:
                raise ButtonPress
            elif event.code == ecodes.SYN_REPORT and event.value == 0:
                if len(raw) == 4:
                    return _build_reading(raw)
                raw.clear()

        raise ButtonPress  # pragma: no cover — device closed

    async def stream(self) -> AsyncIterator[BoardReading]:
        """Yield readings continuously.  Stops on button press."""
        try:
            while True:
                yield await self.read()
        except ButtonPress:
            return

    async def weigh(
        self,
        samples: int = WeighResult.SAMPLES,
        threshold: float = 20.0,
        adjust: float = 0.0,
    ) -> WeighResult:
        """Run a single weighing session.

        Collects up to :attr:`WeighResult.SAMPLES` readings once the total
        weight exceeds *threshold* kg.  Stops early if the user steps off
        or presses the button.  Returns a :class:`WeighResult` with median
        weight and CoP.
        """
        weights: list[float] = []
        cop_x: list[float] = []
        cop_y: list[float] = []
        try:
            async for reading in self.stream():
                if not weights and reading.total_weight < threshold:
                    continue
                weights.append(reading.total_weight)
                cop_x.append(reading.cop[0])
                cop_y.append(reading.cop[1])
                if len(weights) > samples:
                    break
                if weights and reading.total_weight < threshold:
                    break
        except ButtonPress:
            pass

        if not weights:
            return WeighResult(weight=0.0, cop=(0.0, 0.0), samples=0)

        return WeighResult(
            weight=statistics.median(weights) + adjust,
            cop=(statistics.median(cop_x), statistics.median(cop_y)),
            samples=len(weights),
        )

    # -- Sync wrappers ------------------------------------------------------

    def read_sync(self) -> BoardReading:
        """Synchronous wrapper around :meth:`read`."""
        return asyncio.get_event_loop().run_until_complete(self.read())

    def stream_sync(self) -> Iterator[BoardReading]:
        """Synchronous wrapper around :meth:`stream`."""
        loop = asyncio.new_event_loop()
        ait = self.stream()
        try:
            while True:
                yield loop.run_until_complete(ait.__anext__())
        except StopAsyncIteration:
            return
        finally:
            loop.close()

    def weigh_sync(
        self,
        samples: int = WeighResult.SAMPLES,
        threshold: float = 20.0,
        adjust: float = 0.0,
    ) -> WeighResult:
        """Synchronous wrapper around :meth:`weigh`."""
        return asyncio.get_event_loop().run_until_complete(
            self.weigh(samples=samples, threshold=threshold, adjust=adjust)
        )
