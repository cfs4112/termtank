from __future__ import annotations

import curses
import math

from menu import draw_popup_menu
from models import MIN_TANK_HEIGHT, MIN_TANK_WIDTH, Tank


class TankRenderer:
    """Render a tank and its entities to a curses window."""

    def __init__(
        self,
        footer_text: str = "Press m for fish menu | f cycle color | q to quit",
        min_height: int = MIN_TANK_HEIGHT,
        min_width: int = MIN_TANK_WIDTH,
    ) -> None:
        self.footer_text = footer_text
        self.min_height = min_height
        self.min_width = min_width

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
        self,
        stdscr: curses.window,
        tick: int,
        tank: Tank | None,
        show_menu: bool,
        menu_selection: int,
        menu_page: str,
        color_pair_id: int,
    ) -> None:
        stdscr.erase()
        stdscr.attrset(curses.color_pair(color_pair_id))
        height, width = stdscr.getmaxyx()

        if tank is None:
            msg = f"Resize terminal to at least {self.min_width}x{self.min_height}"
            self._safe_addstr(stdscr, max(0, height // 2), max(0, (width - len(msg)) // 2), msg)
            stdscr.refresh()
            return

        bounds = tank.bounds
        top = bounds.top
        left = bounds.left
        bottom = bounds.bottom
        right = bounds.right

        for x in range(left, right + 1):
            self._safe_addch(stdscr, top, x, "=")
            self._safe_addch(stdscr, bottom, x, "=")

        for y in range(top + 1, bottom):
            self._safe_addch(stdscr, y, left, "|")
            self._safe_addch(stdscr, y, right, "|")

        self._safe_addch(stdscr, top, left, "+")
        self._safe_addch(stdscr, top, right, "+")
        self._safe_addch(stdscr, bottom, left, "+")
        self._safe_addch(stdscr, bottom, right, "+")

        water_y = top + 2
        wave = "~" if tick % 2 == 0 else "-"
        for x in range(left + 1, right):
            self._safe_addch(stdscr, water_y, x, wave if (x + tick) % 3 else "~")

        for plant in tank.seaweed_patch:
            stem_base_y = bottom - 1
            for segment in range(plant.height):
                y = stem_base_y - segment
                if not (water_y + 1 <= y < bottom):
                    continue

                sway = math.sin(tick * plant.sway_speed + plant.sway_phase + segment * 0.35)
                x = int(round(plant.x + sway * plant.sway_amplitude))
                if left + 1 <= x < right:
                    self._safe_addch(stdscr, y, x, plant.stem_char)

            if plant.branch_number <= 0:
                continue

            branch_step = max(1, plant.height // (plant.branch_number + 1))
            for idx in range(1, plant.branch_number + 1):
                branch_y = stem_base_y - idx * branch_step
                if not (water_y + 1 <= branch_y < bottom):
                    continue

                sway = math.sin(tick * plant.sway_speed + plant.sway_phase + idx * 0.5)
                branch_x = int(round(plant.x + sway * plant.sway_amplitude))
                direction = 1 if sway >= 0 else -1
                branch_tip_x = branch_x + direction
                if left + 1 <= branch_tip_x < right:
                    branch_char = plant.branch_char
                    if branch_char in ("/", "\\"):
                        branch_char = "/" if direction > 0 else "\\"
                    self._safe_addch(stdscr, branch_y, branch_tip_x, branch_char)

        for fish in tank.fish_school:
            fish_y = int(round(fish.y))
            fish_x = int(round(fish.x))
            if not (water_y + 1 <= fish_y < bottom):
                continue

            art = fish.render_art()
            inner_left = left + 1
            inner_right = right - 1
            draw_x = fish_x
            visible_start = 0

            if draw_x < inner_left:
                visible_start = inner_left - draw_x
                draw_x = inner_left

            if draw_x > inner_right or visible_start >= len(art):
                continue

            max_visible_chars = inner_right - draw_x + 1
            visible_end = min(len(art), visible_start + max_visible_chars)
            if visible_start < visible_end:
                self._safe_addstr(stdscr, fish_y, draw_x, art[visible_start:visible_end])

        for bubble in tank.bubbles:
            bubble_y = int(round(bubble.y))
            if water_y + 1 <= bubble_y < bottom and left + 1 <= bubble.x < right:
                bubble_char = "." if bubble.size == 1 else "o" if bubble.size == 2 else "O"
                self._safe_addch(stdscr, bubble_y, bubble.x, bubble_char)

        self._safe_addstr(stdscr, top, left + 2, tank.title)
        self._safe_addstr(
            stdscr,
            height - 1,
            max(0, width - len(self.footer_text) - 1),
            self.footer_text,
        )

        if show_menu:
            draw_popup_menu(stdscr, tank.fish_school, menu_selection, menu_page)

        stdscr.refresh()
