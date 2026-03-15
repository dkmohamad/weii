# Copyright (C) 2023  Stavros Korokithakis
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published
# by the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time

from weii.board import Board, BoardNotFound
from weii.types import ReadingUnstable, WeighResult


TERSE = False


def debug(message: str, force: bool = False) -> None:
    if force or not TERSE:
        print(message)


def measure_weight(
    adjust: float,
    minlimit: float,
    disconnect_address: str,
    command: str,
    terse: bool,
    max_iqr: float = 0.5,
    fake: bool = False,
) -> WeighResult:
    """Perform one weight measurement."""
    if disconnect_address and not re.match(
        r"^([0-9a-f]{2}[:]){5}([0-9a-f]{2})$", disconnect_address, re.IGNORECASE
    ):
        sys.exit("ERROR: Invalid device address to disconnect specified.")

    if fake:
        result = WeighResult(
            weight=85.2 + adjust, cop=(0.0, 0.0), samples=200
        )
    else:
        debug("Waiting for balance board...")
        while True:
            try:
                board = Board.discover()
                break
            except BoardNotFound:
                time.sleep(0.5)

        debug("\aBalance board found, please step on.")

        with board:
            debug("\aMeasurement started, please wait...")
            try:
                result = board.weigh_sync(
                    threshold=minlimit, adjust=adjust, max_iqr=max_iqr
                )
            except ReadingUnstable as e:
                sys.exit(f"ERROR: {e}")

    if terse:
        debug(f"{result.weight:.1f}", force=True)
    else:
        x, y = result.cop
        debug(
            f"\aDone, weight: {result.weight:.1f} kg, CoP: ({x:+.3f}, {y:+.3f}), IQR: {result.iqr:.2f} kg."
        )

    if disconnect_address:
        debug("Disconnecting...")
        subprocess.run(
            ["/usr/bin/env", "bluetoothctl", "disconnect", disconnect_address],
            capture_output=True,
        )

    if command:
        subprocess.run(command.replace("{weight}", f"{result.weight:.1f}"), shell=True)

    return result


def cli() -> None:
    parser = argparse.ArgumentParser(
        description="Measure weight using a Wii Balance Board."
    )
    parser.add_argument(
        "-a",
        "--adjust",
        help="adjust the final weight by some value (e.g. to match some other scale,"
        " or to account for clothing)",
        type=float,
        default=0,
    )
    parser.add_argument(
        "-l",
        "--minlimit",
        help="adjust the minimum weight limit",
        type=float,
        default=20,
    )
    parser.add_argument(
        "-c",
        "--command",
        help="the command to run when done (use `{weight}` to pass the weight "
        "to the command",
        type=str,
        metavar="COMMAND",
        default="",
    )
    parser.add_argument(
        "-d",
        "--disconnect-when-done",
        help="disconnect the board when done, so it turns off",
        type=str,
        metavar="ADDRESS",
        default="",
    )
    parser.add_argument(
        "-w",
        "--weight-only",
        action="store_true",
        help="only print the final weight",
    )
    parser.add_argument(
        "--max-iqr",
        help="maximum IQR (interquartile range) in kg for readings to be considered settled",
        type=float,
        default=0.5,
    )
    parser.add_argument(
        "--fake",
        action="store_true",
        help="use fake data instead of a real board (for testing)",
    )

    args = parser.parse_args()

    if args.weight_only:
        global TERSE
        TERSE = True

    measure_weight(
        args.adjust,
        args.minlimit,
        args.disconnect_when_done,
        command=args.command,
        terse=args.weight_only,
        max_iqr=args.max_iqr,
        fake=args.fake,
    )


if __name__ == "__main__":
    cli()
