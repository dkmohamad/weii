"""Demo of the weii streaming API with a real Wii Balance Board.

Run with: python demo.py

Press the board button or Ctrl+C to stop.
"""

from __future__ import annotations

import asyncio

from weii import Board


async def main() -> None:
    print("Searching for balance board...")
    board = Board.discover()
    print("Found! Step on the board.\n")

    print(f"{'#':>3}  {'Weight (kg)':>11}  {'CoP x':>7}  {'CoP y':>7}")
    print("-" * 36)

    with board:
        i = 0
        async for reading in board.stream():
            i += 1
            x, y = reading.cop
            print(f"{i:3d}  {reading.total_weight:11.2f}  {x:+7.4f}  {y:+7.4f}")

    print(f"\nDone — {i} readings streamed.")


if __name__ == "__main__":
    asyncio.run(main())
