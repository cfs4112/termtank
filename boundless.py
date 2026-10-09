#!/usr/bin/env python3
"""Borderless side-scrolling tank that uses the terminal as its viewport."""

import curses
import math
import random
import time

from infinite_tank import (
    DEFAULT_FOREGROUND,
    FRAME_DELAY,
    make_reasonable_seaweed,
    spawn_streaming_fish,
    update_streaming_fish,
)
from models import Bubble, Tank, TankBounds
from tank import (
    cycle_palette_index,
    maybe_spawn_bubble_cluster,
    maybe_spawn_fish_mouth_bubbles,
    update_bubbles,
)


class BoundlessRenderer:
    @staticmethod
    def _safe_addch(stdscr: curses.window, y: int, x: int, ch: object) -> None:
        try:
            stdscr.addch(y, x, ch)
        except curses.error:
            pass

    @staticmethod
    def _safe_addstr(stdscr: curses.window, y: int, x: int, text: str) -> None:
        try:
            stdscr.addstr(y, x, text)
        except curses.error:
            pass

    def draw(
        self, stdscr: curses.window, tick: int, tank: Tank, color_pair_id: int
    ) -> None:
        stdscr.erase()
        stdscr.attrset(curses.color_pair(color_pair_id))
        height, width = stdscr.getmaxyx()
        bounds = tank.bounds

        for plant in tank.seaweed_patch:
            stem_base_y = bounds.bottom - 1
            for segment in range(plant.height):
                y = stem_base_y - segment
                if not (0 <= y < height):
                    continue

                sway_offset = math.sin(
                    tick * plant.sway_speed + plant.sway_phase + segment * 0.35
                )
                x = int(round(plant.x + sway_offset * plant.sway_amplitude))
                if 0 <= x < width:
                    self._safe_addch(stdscr, y, x, plant.stem_char)

            if plant.branch_number <= 0:
                continue

            branch_step = max(1, plant.height // (plant.branch_number + 1))
            for idx in range(1, plant.branch_number + 1):
                branch_y = stem_base_y - idx * branch_step
                if not (0 <= branch_y < height):
                    continue

                sway_offset = math.sin(
                    tick * plant.sway_speed + plant.sway_phase + idx * 0.5
                )
                branch_x = int(round(plant.x + sway_offset * plant.sway_amplitude))
                direction = 1 if sway_offset >= 0 else -1
                branch_tip_x = branch_x + direction
                if 0 <= branch_tip_x < width:
                    branch_char = plant.branch_char
                    if branch_char in ("/", "\\"):
                        branch_char = "/" if direction > 0 else "\\"
                    self._safe_addch(stdscr, branch_y, branch_tip_x, branch_char)

        for fish in tank.fish_school:
            fish_y = int(round(fish.y))
            fish_x = int(round(fish.x))
            if not (0 <= fish_y < height):
                continue

            art = fish.render_art()
            visible_start = max(0, -fish_x)
            draw_x = max(0, fish_x)
            visible_end = min(len(art), width - fish_x)
            if visible_start < visible_end:
                self._safe_addstr(stdscr, fish_y, draw_x, art[visible_start:visible_end])

        for bubble in tank.bubbles:
            bubble_y = int(round(bubble.y))
            if 0 <= bubble_y < height and 0 <= bubble.x < width:
                bubble_char = "." if bubble.size == 1 else "o" if bubble.size == 2 else "O"
                self._safe_addch(stdscr, bubble_y, bubble.x, bubble_char)

        stdscr.refresh()


def run(stdscr: curses.window) -> None:
    curses.curs_set(0)
    stdscr.nodelay(True)
    stdscr.timeout(0)

    color_choices = [
        curses.COLOR_BLACK,
        curses.COLOR_RED,
        curses.COLOR_GREEN,
        curses.COLOR_YELLOW,
        curses.COLOR_BLUE,
        curses.COLOR_MAGENTA,
        curses.COLOR_CYAN,
        curses.COLOR_WHITE,
    ]
    fg_index = color_choices.index(DEFAULT_FOREGROUND)

    if curses.has_colors():
        curses.start_color()
        curses.use_default_colors()

    def refresh_color_pair() -> None:
        if curses.has_colors():
            try:
                curses.init_pair(1, color_choices[fg_index], -1)
            except curses.error:
                curses.init_pair(1, color_choices[fg_index], curses.COLOR_BLACK)

    refresh_color_pair()

    renderer = BoundlessRenderer()
    tick = 0
    rng = random.Random()
    tank: Tank | None = None

    while True:
        height, width = stdscr.getmaxyx()
        bounds = TankBounds(
            top=0,
            left=0,
            bottom=height,
            right=width,
            water_y=-1,
        )
        if tank is None or tank.bounds != bounds:
            tank = Tank(bounds=bounds)

        if height >= 4 and width >= 8:
            if not tank.seaweed_patch:
                tank.seaweed_patch = make_reasonable_seaweed(bounds, rng)

            spawn_streaming_fish(tank.fish_school, bounds, rng)
            tank.fish_school = update_streaming_fish(tank.fish_school, tick, bounds, rng)
            maybe_spawn_bubble_cluster(tank.bubbles, bounds.left, bounds.right, bounds.bottom)
            tank.bubbles = update_bubbles(
                tank.bubbles, bounds.water_y, bounds.left, bounds.right
            )
            maybe_spawn_fish_mouth_bubbles(tank.bubbles, tank.fish_school, bounds, rng)

        renderer.draw(stdscr, tick, tank, 1)
        key = stdscr.getch()
        if key in (ord("q"), ord("Q")):
            break
        if key in (ord("f"), ord("F")):
            fg_index = cycle_palette_index(fg_index, 1, len(color_choices))
            refresh_color_pair()

        tick += 1
        time.sleep(FRAME_DELAY)


def main() -> None:
    curses.wrapper(run)


if __name__ == "__main__":
    main()