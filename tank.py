#!/usr/bin/env python3
"""Simple terminal fishtank scaffold using curses."""

import curses
import random
import time
from dataclasses import dataclass

FRAME_DELAY = 0.08


@dataclass
class Bubble:
    x: int
    y: float
    size: int
    rise_speed: float
    shrink_timer: float


def draw_tank(stdscr: curses.window, tick: int, bubbles: list[Bubble]) -> None:
    """Draw the tank border and a simple moving waterline pattern."""
    stdscr.erase()
    height, width = stdscr.getmaxyx()

    min_height = 10
    min_width = 30
    if height < min_height or width < min_width:
        msg = f"Resize terminal to at least {min_width}x{min_height}"
        stdscr.addstr(max(0, height // 2), max(0, (width - len(msg)) // 2), msg)
        stdscr.refresh()
        return

    top = 1
    left = 2
    bottom = height - 2
    right = width - 3

    # Draw top and bottom borders.
    for x in range(left, right + 1):
        stdscr.addch(top, x, "=")
        stdscr.addch(bottom, x, "=")

    # Draw side borders.
    for y in range(top + 1, bottom):
        stdscr.addch(y, left, "|")
        stdscr.addch(y, right, "|")

    # Draw corners.
    stdscr.addch(top, left, "+")
    stdscr.addch(top, right, "+")
    stdscr.addch(bottom, left, "+")
    stdscr.addch(bottom, right, "+")

    # Draw animated waterline.
    water_y = top + 2
    wave = "~" if tick % 2 == 0 else "-"
    for x in range(left + 1, right):
        stdscr.addch(water_y, x, wave if (x + tick) % 3 else "~")

    for bubble in bubbles:
        bubble_y = int(round(bubble.y))
        if water_y + 1 <= bubble_y < bottom and left + 1 <= bubble.x < right:
            bubble_char = "." if bubble.size == 1 else "o" if bubble.size == 2 else "O"
            stdscr.addch(bubble_y, bubble.x, bubble_char)

    title = " TERMTANK "
    stdscr.addstr(top, left + 2, title)

    footer = "Press q to quit"
    stdscr.addstr(height - 1, max(0, width - len(footer) - 1), footer)

    stdscr.refresh()


def maybe_spawn_bubble_cluster(
    bubbles: list[Bubble], left: int, right: int, bottom: int
) -> None:
    """Spawn a random cluster of bubbles near the bottom of the tank."""
    if random.random() > 0.08:
        return

    cluster_count = random.randint(2, 5)
    base_x = random.randint(left + 2, right - 2)

    for _ in range(cluster_count):
        x = max(left + 1, min(right - 1, base_x + random.randint(-3, 3)))
        y = float(bottom - random.randint(1, 3))
        size = random.choices([1, 2, 3], weights=[5, 3, 2], k=1)[0]
        rise_speed = random.uniform(0.18, 0.55)
        shrink_timer = random.uniform(3.0, 8.0)
        bubbles.append(
            Bubble(
                x=x,
                y=y,
                size=size,
                rise_speed=rise_speed,
                shrink_timer=shrink_timer,
            )
        )


def update_bubbles(
    bubbles: list[Bubble], water_y: int, left: int, right: int
) -> list[Bubble]:
    """Advance bubbles upward and remove those that reached the surface or left bounds."""
    next_bubbles: list[Bubble] = []
    for bubble in bubbles:
        bubble.y -= bubble.rise_speed
        bubble.shrink_timer -= bubble.rise_speed

        # Random popping makes some bubbles disappear before the surface.
        if random.random() < 0.01:
            continue

        while bubble.shrink_timer <= 0 and bubble.size > 0:
            bubble.size -= 1
            bubble.shrink_timer += random.uniform(2.5, 5.5)

        if bubble.size <= 0:
            continue
        if bubble.y <= water_y:
            continue
        if not (left + 1 <= bubble.x < right):
            continue
        next_bubbles.append(bubble)
    return next_bubbles


def run(stdscr: curses.window) -> None:
    curses.curs_set(0)
    stdscr.nodelay(True)
    stdscr.timeout(0)

    tick = 0
    bubbles: list[Bubble] = []
    while True:
        height, width = stdscr.getmaxyx()
        top = 1
        left = 2
        bottom = height - 2
        right = width - 3
        water_y = top + 2

        min_height = 10
        min_width = 30
        if height >= min_height and width >= min_width:
            maybe_spawn_bubble_cluster(bubbles, left, right, bottom)
            bubbles = update_bubbles(bubbles, water_y, left, right)
        else:
            bubbles.clear()

        draw_tank(stdscr, tick, bubbles)
        key = stdscr.getch()
        if key in (ord("q"), ord("Q")):
            break
        tick += 1
        time.sleep(FRAME_DELAY)


def main() -> None:
    curses.wrapper(run)


if __name__ == "__main__":
    main()
