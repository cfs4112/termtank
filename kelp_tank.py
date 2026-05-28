#!/usr/bin/env python3
"""Dense kelp-forest tank variant with lots of fish and tall seaweed."""

import curses
import math
import random
import time

from fish import (
    Bluegill,
    Catfish,
    DefaultCruiseBrain,
    Fish,
    FishTraits,
    LargeMouthBass,
    Pike,
    Pufferfish,
    collect_fish_types,
    update_fish_school,
)
from models import Bubble, Seaweed, Tank, TankBounds
from renderer import TankRenderer
from tank import (
    cycle_palette_index,
    maybe_spawn_bubble_cluster,
    maybe_spawn_fish_mouth_bubbles,
    update_bubbles,
)

FRAME_DELAY = 0.08
DEFAULT_FOREGROUND = curses.COLOR_GREEN


def make_kelp_fish(bounds: TankBounds, rng: random.Random) -> list[Fish]:
    """Create a larger and denser fish population for the kelp tank."""
    spawn_left = bounds.left + 2
    spawn_right = max(spawn_left + 1, bounds.right - 10)
    min_y = bounds.water_y + 1
    max_y = bounds.bottom - 1

    width = bounds.right - bounds.left
    population = max(18, min(42, width // 3))

    fish_school: list[Fish] = []
    species = [LargeMouthBass, Catfish, Bluegill, Pufferfish, Pike]
    species_weights = [2, 2, 5, 3, 2]

    for _ in range(population):
        fish_cls = rng.choices(species, weights=species_weights, k=1)[0]
        fish_school.append(
            fish_cls(
                rng=rng,
                x=float(rng.randint(spawn_left, spawn_right)),
                y=float(rng.randint(min_y, max_y)),
                direction=rng.choice([-1, 1]),
            )
        )

    # Add a few smaller generic fish to increase schooling movement density.
    for _ in range(max(4, population // 6)):
        fish_school.append(
            Fish(
                name="kelp-minnow",
                traits=FishTraits(
                    speed=0.55,
                    art="><>.",
                    favorite_depth=rng.uniform(0.25, 0.75),
                    neuroticity=rng.uniform(0.2, 0.6),
                    bubble_rate=0.02,
                    rarity=0.9,
                ),
                x=float(rng.randint(spawn_left, spawn_right)),
                y=float(rng.randint(min_y, max_y)),
                direction=rng.choice([-1, 1]),
                brain=DefaultCruiseBrain(),
            )
        )

    return fish_school


def make_tall_kelp_patch(bounds: TankBounds, rng: random.Random) -> list[Seaweed]:
    """Create a dense patch of tall kelp strands."""
    available_x = list(range(bounds.left + 2, bounds.right - 1, 2))
    if not available_x:
        return []

    max_plants = min(len(available_x), 30)
    min_plants = min(14, max_plants)
    plant_count = rng.randint(min_plants, max_plants)
    positions = rng.sample(available_x, k=plant_count)

    max_height = max(6, bounds.bottom - bounds.water_y - 1)
    min_height = max(6, max_height - 8)

    patch: list[Seaweed] = []
    for x in positions:
        patch.append(
            Seaweed(
                x=x,
                height=rng.randint(min_height, max_height),
                branch_number=rng.randint(3, 7),
                stem_char=rng.choice(["|", "!", ";"]),
                branch_char=rng.choice(["/", "\\", "~"]),
                sway_amplitude=rng.uniform(0.6, 2.2),
                sway_speed=rng.uniform(0.06, 0.16),
                sway_phase=rng.uniform(0.0, math.tau),
            )
        )
    return patch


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
                curses.init_pair(pair_id, color_choices[fg_index], -1)
            except curses.error:
                curses.init_pair(pair_id, color_choices[fg_index], curses.COLOR_BLACK)

    refresh_color_pair()
    renderer = TankRenderer()

    tick = 0
    rng = random.Random()
    tank: Tank | None = None
    show_menu = False
    menu_selection = 0
    menu_page = "list"

    while True:
        height, width = stdscr.getmaxyx()
        next_tank = Tank.create_for_terminal(height, width, title=" KELP TANK ")
        if next_tank is None:
            tank = None
        elif tank is None or tank.bounds != next_tank.bounds:
            tank = next_tank

        if tank is not None:
            tank.ensure_seeded(rng, make_kelp_fish, make_tall_kelp_patch)

            maybe_spawn_bubble_cluster(
                tank.bubbles, tank.bounds.left, tank.bounds.right, tank.bounds.bottom
            )
            tank.bubbles = update_bubbles(
                tank.bubbles, tank.bounds.water_y, tank.bounds.left, tank.bounds.right
            )
            update_fish_school(tank.fish_school, tick, tank.bounds, rng)
            maybe_spawn_fish_mouth_bubbles(tank.bubbles, tank.fish_school, tank.bounds, rng)

        fish_types = collect_fish_types(tank.fish_school if tank is not None else [])
        if fish_types:
            menu_selection = max(0, min(menu_selection, len(fish_types) - 1))
        else:
            menu_selection = 0
            menu_page = "list"

        renderer.draw(
            stdscr,
            tick,
            tank,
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
