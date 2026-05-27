#!/usr/bin/env python3
"""Simple terminal fishtank scaffold using curses."""

import curses
import math
import random
import time

from fish import Fish, collect_fish_types, make_initial_fish, update_fish_school
from menu import draw_popup_menu
from models import Bubble, Seaweed, TankBounds

FRAME_DELAY = 0.08

DEFAULT_FOREGROUND = curses.COLOR_CYAN


def safe_addch(stdscr: curses.window, y: int, x: int, ch: object) -> None:
    try:
        stdscr.addch(y, x, ch)
    except curses.error:
        pass


def safe_addstr(stdscr: curses.window, y: int, x: int, text: str) -> None:
    try:
        stdscr.addstr(y, x, text)
    except curses.error:
        pass


def cycle_palette_index(current: int, delta: int, palette_size: int) -> int:
    return (current + delta) % palette_size


def draw_tank(
    stdscr: curses.window,
    tick: int,
    bubbles: list[Bubble],
    seaweed_patch: list[Seaweed],
    fish_school: list[Fish],
    show_menu: bool,
    menu_selection: int,
    menu_page: str,
    color_pair_id: int,
) -> None:
    """Draw the tank border and a simple moving waterline pattern."""
    stdscr.erase()
    stdscr.attrset(curses.color_pair(color_pair_id))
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
        safe_addch(stdscr, top, x, "=")
        safe_addch(stdscr, bottom, x, "=")

    # Draw side borders.
    for y in range(top + 1, bottom):
        safe_addch(stdscr, y, left, "|")
        safe_addch(stdscr, y, right, "|")

    # Draw corners.
    safe_addch(stdscr, top, left, "+")
    safe_addch(stdscr, top, right, "+")
    safe_addch(stdscr, bottom, left, "+")
    safe_addch(stdscr, bottom, right, "+")

    # Draw animated waterline.
    water_y = top + 2
    wave = "~" if tick % 2 == 0 else "-"
    for x in range(left + 1, right):
        safe_addch(stdscr, water_y, x, wave if (x + tick) % 3 else "~")

    for plant in seaweed_patch:
        stem_base_y = bottom - 1
        for segment in range(plant.height):
            y = stem_base_y - segment
            if not (water_y + 1 <= y < bottom):
                continue

            sway = math.sin(tick * plant.sway_speed + plant.sway_phase + segment * 0.35)
            x = int(round(plant.x + sway * plant.sway_amplitude))
            if left + 1 <= x < right:
                safe_addch(stdscr, y, x, plant.stem_char)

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
                safe_addch(stdscr, branch_y, branch_tip_x, branch_char)

    for fish in fish_school:
        fish_y = int(round(fish.y))
        fish_x = int(round(fish.x))
        if water_y + 1 <= fish_y < bottom and left + 1 <= fish_x < right:
            safe_addstr(stdscr, fish_y, fish_x, fish.render_art())

    for bubble in bubbles:
        bubble_y = int(round(bubble.y))
        if water_y + 1 <= bubble_y < bottom and left + 1 <= bubble.x < right:
            bubble_char = "." if bubble.size == 1 else "o" if bubble.size == 2 else "O"
            safe_addch(stdscr, bubble_y, bubble.x, bubble_char)

    title = " TERMTANK "
    safe_addstr(stdscr, top, left + 2, title)

    footer = "Press m for fish menu | f cycle color | q to quit"
    safe_addstr(stdscr, height - 1, max(0, width - len(footer) - 1), footer)

    if show_menu:
        draw_popup_menu(stdscr, fish_school, menu_selection, menu_page)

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


def maybe_spawn_fish_mouth_bubbles(
    bubbles: list[Bubble], fish_school: list[Fish], bounds: TankBounds, rng: random.Random
) -> None:
    """Occasionally emit tiny bubble clusters near each fish's mouth."""
    if not fish_school:
        return

    for fish in fish_school:
        spawn_chance = fish.traits.bubble_rate

        if rng.random() > spawn_chance:
            continue

        fish_x = int(round(fish.x))
        fish_y = int(round(fish.y))
        art_len = max(1, len(fish.render_art()))

        # Treat the movement-leading edge as the mouth position.
        mouth_x = fish_x + art_len - 1 if fish.direction > 0 else fish_x
        mouth_y = fish_y

        cluster_count = rng.randint(1, 3)
        for _ in range(cluster_count):
            x = mouth_x + rng.randint(-1, 1)
            y = float(mouth_y + rng.randint(-1, 0))

            if not (bounds.left + 1 <= x < bounds.right):
                continue
            if not (bounds.water_y + 1 <= y < bounds.bottom):
                continue

            bubbles.append(
                Bubble(
                    x=x,
                    y=y,
                    size=rng.choices([1, 2], weights=[4, 1], k=1)[0],
                    rise_speed=rng.uniform(0.2, 0.45),
                    shrink_timer=rng.uniform(2.0, 4.5),
                )
            )


def make_initial_seaweed(bounds: TankBounds, rng: random.Random) -> list[Seaweed]:
    """Create bottom-anchored seaweed with per-instance appearance and sway traits."""
    available_x = list(range(bounds.left + 2, bounds.right - 1, 3))
    if not available_x:
        return []

    min_plants = 3
    max_plants = min(8, len(available_x))
    plant_count = rng.randint(min_plants, max_plants) if max_plants >= min_plants else max_plants
    positions = rng.sample(available_x, k=plant_count)

    patch: list[Seaweed] = []
    for x in positions:
        patch.append(
            Seaweed(
                x=x,
                height=rng.randint(4, 10),
                branch_number=rng.randint(1, 4),
                stem_char=rng.choice(["|", "!", ";"]),
                branch_char=rng.choice(["/", "\\", "~"]),
                sway_amplitude=rng.uniform(0.45, 1.8),
                sway_speed=rng.uniform(0.08, 0.2),
                sway_phase=rng.uniform(0.0, math.tau),
            )
        )
    return patch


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

    if curses.has_colors():
        curses.start_color()
        curses.use_default_colors()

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

    pair_id = 1

    def refresh_color_pair() -> None:
        if curses.has_colors():
            try:
                # Use the terminal default background so only glyph foreground is colored.
                curses.init_pair(pair_id, color_choices[fg_index], -1)
            except curses.error:
                curses.init_pair(pair_id, color_choices[fg_index], curses.COLOR_BLACK)

    refresh_color_pair()

    tick = 0
    rng = random.Random()
    bubbles: list[Bubble] = []
    seaweed_patch: list[Seaweed] = []
    fish_school: list[Fish] = []
    show_menu = False
    menu_selection = 0
    menu_page = "list"
    while True:
        height, width = stdscr.getmaxyx()
        top = 1
        left = 2
        bottom = height - 2
        right = width - 3
        water_y = top + 2
        bounds = TankBounds(top=top, left=left, bottom=bottom, right=right, water_y=water_y)

        min_height = 10
        min_width = 30
        if height >= min_height and width >= min_width:
            if not fish_school:
                fish_school = make_initial_fish(bounds, rng)
            if not seaweed_patch:
                seaweed_patch = make_initial_seaweed(bounds, rng)

            maybe_spawn_bubble_cluster(bubbles, left, right, bottom)
            bubbles = update_bubbles(bubbles, water_y, left, right)
            update_fish_school(fish_school, tick, bounds, rng)
            maybe_spawn_fish_mouth_bubbles(bubbles, fish_school, bounds, rng)
        else:
            bubbles.clear()
            seaweed_patch.clear()
            fish_school.clear()

        fish_types = collect_fish_types(fish_school)
        if fish_types:
            menu_selection = max(0, min(menu_selection, len(fish_types) - 1))
        else:
            menu_selection = 0
            menu_page = "list"

        draw_tank(
            stdscr,
            tick,
            bubbles,
            seaweed_patch,
            fish_school,
            show_menu,
            menu_selection,
            menu_page,
            pair_id,
        )
        key = stdscr.getch()
        if key in (ord("q"), ord("Q")):
            break

        if show_menu:
            if key in (ord("m"), ord("M"), 27):
                show_menu = False
                menu_page = "list"
            elif menu_page == "list":
                if key in (curses.KEY_UP, ord("k")):
                    menu_selection = max(0, menu_selection - 1)
                elif key in (curses.KEY_DOWN, ord("j")):
                    menu_selection = min(max(0, len(fish_types) - 1), menu_selection + 1)
                elif key in (10, 13, curses.KEY_ENTER) and fish_types:
                    menu_page = "detail"
            else:
                if key in (10, 13, curses.KEY_ENTER, ord("b"), ord("B")):
                    menu_page = "list"
        else:
            if key in (ord("m"), ord("M")):
                show_menu = True
                menu_page = "list"
            elif key in (ord("f"), ord("F")):
                fg_index = cycle_palette_index(fg_index, 1, len(color_choices))
                refresh_color_pair()

        tick += 1
        time.sleep(FRAME_DELAY)


def main() -> None:
    curses.wrapper(run)


if __name__ == "__main__":
    main()
