from __future__ import annotations

import asyncio
import logging
import statistics
import time
from collections import deque
from collections.abc import AsyncIterator, Iterator

import evdev
from evdev import ecodes

from weii.types import (
    BoardNotFound,
    BoardReading,
    ButtonPress,
    ReadingUnstable,
    SensorReading,
    WeighResult,
)

__all__ = ["Board"]

logger = logging.getLogger(__name__)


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
        self._opened = False  # NOTE: not thread-safe, see #9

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
        if not self._opened:
            raise RuntimeError("Board is not open — use as a context manager or call __enter__()")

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
            elif event.type in (ecodes.EV_ABS, ecodes.EV_KEY):
                raise AssertionError(f"Unhandled event code: {event.code} (type={event.type})")
            else:
                logger.warning("Ignoring unknown event: type=%s code=%s value=%s", event.type, event.code, event.value)

        # TODO: device closed/disconnected should not raise ButtonPress — see #10
        raise ButtonPress

    async def stream(self) -> AsyncIterator[BoardReading]:
        """Yield readings continuously.  Stops on button press."""
        try:
            while True:
                yield await self.read()
        except ButtonPress:
            return

    async def weigh(
        self,
        samples: int = 200,
        threshold: float = 20.0,
        adjust: float = 0.0,
        max_iqr: float = 0.5,
        max_reads: int | None = None,
    ) -> WeighResult:
        """Run a single weighing session with IQR-based settling.

        Collects readings into a sliding window of size *samples* once the
        total weight exceeds *threshold* kg.  Keeps streaming until the IQR
        of the window drops to *max_iqr* or below.

        Raises :class:`ReadingUnstable` if the user steps off, presses the
        button before settling, or *max_reads* is exceeded without settling.
        """
        if max_reads is None:
            max_reads = samples * 5

        # deque with maxlen acts as a sliding window, auto-evicting the oldest
        # reading once full so we always assess the most recent `samples` readings.
        buf: deque[BoardReading] = deque(maxlen=samples)
        total_reads = 0
        iqr = 0.0

        try:
            while True:
                reading = await self.read()
                if not buf and reading.total_weight < threshold:
                    continue
                if buf and reading.total_weight < threshold:
                    raise ReadingUnstable("Stepped off before reading settled")
                buf.append(reading)
                total_reads += 1
                if len(buf) >= samples:
                    weights = [r.total_weight for r in buf]
                    q1, _, q3 = statistics.quantiles(weights, n=4)
                    iqr = q3 - q1
                    if iqr <= max_iqr:
                        break
                    if total_reads >= max_reads:
                        raise ReadingUnstable(
                            f"Reading did not settle after {max_reads} samples (IQR={iqr:.2f} kg)"
                        )
        except ButtonPress:
            raise ReadingUnstable("Button pressed before reading settled")

        if not buf:
            raise ReadingUnstable("No readings collected")

        weights = [r.total_weight for r in buf]
        cop_x = [r.cop[0] for r in buf]
        cop_y = [r.cop[1] for r in buf]

        return WeighResult(
            weight=statistics.median(weights) + adjust,
            cop=(statistics.median(cop_x), statistics.median(cop_y)),
            samples=len(buf),
            iqr=iqr,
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
        samples: int = 200,
        threshold: float = 20.0,
        adjust: float = 0.0,
        max_iqr: float = 0.5,
        max_reads: int | None = None,
    ) -> WeighResult:
        """Synchronous wrapper around :meth:`weigh`."""
        return asyncio.get_event_loop().run_until_complete(
            self.weigh(
                samples=samples,
                threshold=threshold,
                adjust=adjust,
                max_iqr=max_iqr,
                max_reads=max_reads,
            )
        )
