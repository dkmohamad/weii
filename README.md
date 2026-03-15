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
