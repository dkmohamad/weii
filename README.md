# Weii

Weii (pronounced "weigh") is a small script that connects to a Wii Balance Board, reads a weight measurement, and disconnects. Weii is the new, redesigned spiritual successor to [gr8w8upd8m8](https://github.com/skorokithakis/gr8w8upd8m8).

The latest version is available at https://github.com/skorokithakis/weii.

## Requirements

- Linux (only tested platform)
- A Wii Balance Board
- Bluetooth adapter
- Python 3.8+

## Installation

```bash
pipx install weii
```

## Usage

### Pairing the Balance Board

Before using Weii, you need to pair your balance board via Bluetooth:

1. Press the red button inside the battery compartment to enter pairing mode.
2. Go through the normal Bluetooth pairing process in your system settings.
3. If prompted for a pairing code, try `0000` or `1234`.
4. The blue LED will flash while pairing — once it turns solid blue, the board is connected.

### Weighing

1. Press the button on the front of the board until the blue LED lights up solid.
2. Run `weii` and follow the on-screen instructions.
3. Step on the board when prompted.
4. Wait for the measurement to complete, then step off.

### Options

**Disconnect after weighing** — automatically disconnect (and turn off) the board when done:

```bash
weii --disconnect-when-done 11:22:33:44:55:66
```

**Run a command after weighing** — `{weight}` is replaced with the measured weight:

```bash
weii --command "echo {weight}"
```

**Adjust the measurement** — account for clothing or calibrate against another scale:

```bash
weii --adjust=-2.3
```

**Print only the weight** — useful for scripting:

```bash
weii --weight-only
```

**Set minimum weight threshold** — change the minimum weight (default 20 kg) to start recording:

```bash
weii --minlimit 15
```

**Set IQR settling threshold** — only accept a measurement when the interquartile range of the last 200 readings is within the given value (default 0.5 kg). Lower values require more stable readings:

```bash
weii --max-iqr 0.3
```

**Use fake data for testing** — no board required:

```bash
weii --fake
```

### Programmatic API

Weii also provides a Python API for programmatic use:

```python
from weii import Board

with Board.discover() as board:
    # Single weighing session (synchronous)
    result = board.weigh_sync()
    print(f"Weight: {result.weight:.1f} kg, IQR: {result.iqr:.2f} kg")

    # Tighter settling requirement
    result = board.weigh_sync(max_iqr=0.2)

    # Stream individual readings (synchronous)
    for reading in board.stream_sync():
        print(f"Weight: {reading.total_weight:.1f} kg, CoP: {reading.cop}")
```

`weigh()` / `weigh_sync()` collect readings into a sliding window and wait until the interquartile range (IQR) drops below `max_iqr` (default 0.5 kg). If the user steps off, presses the button, or the reading doesn't settle within `max_reads` samples, a `ReadingUnstable` exception is raised:

```python
from weii import Board
from weii.types import ReadingUnstable

with Board.discover() as board:
    try:
        result = board.weigh_sync(max_iqr=0.1)
    except ReadingUnstable as e:
        print(f"Could not get stable reading: {e}")
```

Async usage:

```python
import asyncio
from weii import Board

async def main():
    with Board.discover() as board:
        async for reading in board.stream():
            print(f"{reading.total_weight:.1f} kg at ({reading.cop[0]:.2f}, {reading.cop[1]:.2f})")

asyncio.run(main())
```

## How it works

### Wire protocol

The Wii Balance Board (Nintendo `RVL-WBC-01`) is a Bluetooth HID device containing four strain-gauge sensors — one per corner. Its extension controller ID is `0x0402`.

The raw wire format (ref: [WiiBrew](https://wiibrew.org/wiki/Wii_Balance_Board)) consists of 11-byte extension reports containing:

- 4 x `uint16` big-endian sensor values (order: TR, BR, TL, BL)
- Temperature, reserved byte, and battery level
- Calibration data at 0 kg, 17 kg, and 34 kg is stored on the device

### evdev layer

On Linux, the kernel [`hid-wiimote`](https://www.kernel.org/doc/html/latest/hid/hid-wiimote.html) driver parses the raw HID reports and exposes the board as a standard input device at `/dev/input/eventN`. Weii reads from this device using [`python-evdev`](https://python-evdev.readthedocs.io/). The mapping is:

| evdev code    | Sensor position |
|---------------|-----------------|
| `ABS_HAT1X`  | Top left        |
| `ABS_HAT0X`  | Top right       |
| `ABS_HAT0Y`  | Bottom right    |
| `ABS_HAT1Y`  | Bottom left     |

- `BTN_A` — board button press
- Values are in **decigrams** (divide by 100 to get kg)
- `SYN_REPORT` with `value=0` marks a complete frame

### Centre of pressure

The centre of pressure (CoP) is derived from the four corner sensors as normalised Cartesian coordinates in the range `[-1, 1]`:

```
x = ((TR + BR) - (TL + BL)) / total    # +x = right
y = ((TL + TR) - (BL + BR)) / total    # +y = forward
```

Wii Fit applies a temperature compensation formula to improve accuracy, but weii does not currently implement this.

## Development

```bash
git clone https://github.com/skorokithakis/weii.git
cd weii
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pre-commit run -a --hook-stage manual
```

The pre-commit hooks check ruff (lint + format), mypy, and flag leftover TODOs.

## License

This program is free software: you can redistribute it and/or modify it under the terms of the [GNU Affero General Public License](https://www.gnu.org/licenses/agpl-3.0.html) as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version.
