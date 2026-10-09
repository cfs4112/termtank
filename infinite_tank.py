#!/usr/bin/env python3
"""Infinite side-scrolling tank: fish stream through the viewport like an ocean window."""

import curses
import random
import time

from fish import (
    Bluegill,
    Catfish,
    DefaultCruiseBrain,
    Fish,
    LargeMouthBass,
    SmallMouthBass,
    Pike,
    collect_fish_types,
)
from models import Bubble, Seaweed, Tank, TankBounds, WorldState
from renderer import TankRenderer
from tank import (
    cycle_palette_index,
    maybe_spawn_bubble_cluster,
    maybe_spawn_fish_mouth_bubbles,
    update_bubbles,
)

FRAME_DELAY = 0.08
DEFAULT_FOREGROUND = curses.COLOR_CYAN

MAX_VISIBLE_FISH = 9
MAX_TOTAL_FISH = MAX_VISIBLE_FISH + 1
OFFSCREEN_SPAWN_MARGIN = 8
OFFSCREEN_DESPAWN_MARGIN = 16
SPAWN_CHANCE_PER_FRAME = 0.2


def weighted_species_pick(rng: random.Random) -> type[Fish]:
    """Pick a fish class using inverse-rarity weighting."""
    species_pool: list[type[Fish]] = [Bluegill, LargeMouthBass, Pike, Catfish, SmallMouthBass]
    samples = [
        species(rng=rng, x=0.0, y=0.0, direction=1)
        for species in species_pool
    ]
    rarity_weights = [1.0 / max(0.1, fish.traits.rarity) for fish in samples]
    return rng.choices(species_pool, weights=rarity_weights, k=1)[0]


def make_reasonable_seaweed(bounds: TankBounds, rng: random.Random) -> list[Seaweed]:
    """Generate moderate-height seaweed suitable for a window-like ocean scene."""
    available_x = list(range(bounds.left + 3, bounds.right - 2, 4))
    if not available_x:
        return []

    plant_count = rng.randint(max(3, len(available_x) // 5), max(5, len(available_x) // 3))
    plant_count = min(plant_count, len(available_x))
    positions = rng.sample(available_x, k=plant_count)

    patch: list[Seaweed] = []
    for x in positions:
        patch.append(
            Seaweed(
                x=x,
                height=rng.randint(5, 11),
                branch_number=rng.randint(1, 4),
                stem_char=rng.choice(["|", "!", ";"]),
                branch_char=rng.choice(["/", "\\", "~"]),
                sway_amplitude=rng.uniform(0.45, 1.4),
                sway_speed=rng.uniform(0.08, 0.18),
                sway_phase=rng.uniform(0.0, 6.28318),
            )
        )
    return patch


def visible_fish_count(fish_school: list[Fish], bounds: TankBounds) -> int:
    count = 0
    for fish in fish_school:
        fish_x = int(round(fish.x))
        fish_y = int(round(fish.y))
        if bounds.left + 1 <= fish_x < bounds.right and bounds.water_y + 1 <= fish_y < bounds.bottom:
            count += 1
    return count


def spawn_streaming_fish(fish_school: list[Fish], bounds: TankBounds, rng: random.Random) -> None:
    """Spawn fish just offscreen so they swim through the visible tank area."""
    if len(fish_school) >= MAX_TOTAL_FISH:
        return

    if visible_fish_count(fish_school, bounds) >= MAX_VISIBLE_FISH:
        return

    if rng.random() > SPAWN_CHANCE_PER_FRAME:
        return

    fish_cls = weighted_species_pick(rng)

    direction = rng.choice([-1, 1])
    if direction > 0:
        start_x = float(bounds.left - OFFSCREEN_SPAWN_MARGIN)
    else:
        start_x = float(bounds.right + OFFSCREEN_SPAWN_MARGIN)

    min_y = bounds.water_y + 1
    max_y = bounds.bottom - 1
    depth_span = max(1, max_y - min_y)

    new_fish = fish_cls(
        rng=rng,
        x=start_x,
        y=float(rng.randint(min_y, max_y)),
        direction=direction,
    )
    new_fish.brain = DefaultCruiseBrain(
        jitter_strength=0.02,
        depth_pull=0.06,
        vertical_move_chance=0.15,
        direction_flip_rate=0.012,
        depth_wander_rate=0.04,
        depth_wander_amplitude=0.7,
    )

    desired_depth = new_fish.traits.favorite_depth + new_fish.depth_preference_offset
    desired_depth = max(0.0, min(1.0, desired_depth))
    preferred_y = min_y + desired_depth * depth_span
    jitter = rng.uniform(-0.8, 0.8)
    new_fish.y = max(min_y, min(max_y, preferred_y + jitter))

    fish_school.append(new_fish)


def update_streaming_fish(fish_school: list[Fish], tick: int, bounds: TankBounds, rng: random.Random) -> list[Fish]:
    """Move fish without side-wall bouncing, then cull those far past viewport edges."""
    next_school: list[Fish] = []
    min_y = bounds.water_y + 1
    max_y = bounds.bottom - 1

    left_cull = bounds.left - OFFSCREEN_DESPAWN_MARGIN
    right_cull = bounds.right + OFFSCREEN_DESPAWN_MARGIN
    world = WorldState(tick=tick, bounds=bounds, rng=rng)

    for fish in fish_school:
        fish.update(world)
        fish.y = max(min_y, min(max_y, fish.y))

        if fish.x < left_cull or fish.x > right_cull:
            continue
        next_school.append(fish)

    return next_school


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
    renderer = TankRenderer(
        footer_text="Press m for fish menu | f cycle color | q to quit",
    )

    tick = 0
    rng = random.Random()
    tank: Tank | None = None
    show_menu = False
    menu_selection = 0
    menu_page = "list"

    while True:
        height, width = stdscr.getmaxyx()
        next_tank = Tank.create_for_terminal(height, width, title=" INFINITE TANK ")
        if next_tank is None:
            tank = None
        elif tank is None or tank.bounds != next_tank.bounds:
            tank = next_tank

        if tank is not None:
            if not tank.seaweed_patch:
                tank.seaweed_patch = make_reasonable_seaweed(tank.bounds, rng)

            spawn_streaming_fish(tank.fish_school, tank.bounds, rng)
            tank.fish_school = update_streaming_fish(tank.fish_school, tick, tank.bounds, rng)

            maybe_spawn_bubble_cluster(
                tank.bubbles, tank.bounds.left, tank.bounds.right, tank.bounds.bottom
            )
            tank.bubbles = update_bubbles(
                tank.bubbles, tank.bounds.water_y, tank.bounds.left, tank.bounds.right
            )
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
