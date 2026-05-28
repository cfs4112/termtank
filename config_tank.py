#!/usr/bin/env python3
"""Config-driven tank that loads fish and seaweed settings from JSON."""

from __future__ import annotations

import argparse
import curses
import json
import random
import sys
import time
from pathlib import Path
from typing import Any

from fish import (
    Bluegill,
    Catfish,
    Fish,
    LargeMouthBass,
    Pike,
    Pufferfish,
    SmallMouthBass,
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
DEFAULT_FOREGROUND = curses.COLOR_CYAN


def normalize_species_name(name: str) -> str:
    return "".join(ch for ch in name.lower() if ch.isalnum())


SPECIES_MAP: dict[str, type[Fish]] = {
    "bluegill": Bluegill,
    "catfish": Catfish,
    "largemouthbass": LargeMouthBass,
    "pufferfish": Pufferfish,
    "pike": Pike,
    "smallmouthbass": SmallMouthBass,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run a tank seeded by a JSON config file.")
    parser.add_argument("config", help="Path to a JSON config file.")
    return parser.parse_args()


def load_config(config_path: Path) -> dict[str, Any]:
    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"Config file not found: {config_path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in config file: {exc}") from exc

    if not isinstance(raw, dict):
        raise ValueError("Top-level config must be a JSON object.")

    title = str(raw.get("tank_title", " CONFIG TANK "))

    seaweed = raw.get("seaweed", {})
    if not isinstance(seaweed, dict):
        raise ValueError("seaweed must be an object with quantity and height.")

    quantity = int(seaweed.get("quantity", 6))
    height = int(seaweed.get("height", 8))
    quantity = max(0, quantity)
    height = max(2, height)

    fish_entries = raw.get("fish", [])
    if not isinstance(fish_entries, list):
        raise ValueError("fish must be a list.")

    parsed_fish: list[dict[str, Any]] = []
    for idx, entry in enumerate(fish_entries, start=1):
        if not isinstance(entry, dict):
            raise ValueError(f"fish[{idx}] must be an object.")

        required = ["species", "weight", "length", "location", "description"]
        missing = [key for key in required if key not in entry]
        if missing:
            raise ValueError(f"fish[{idx}] missing required fields: {', '.join(missing)}")

        species = str(entry["species"]).strip()
        normalized = normalize_species_name(species)
        if normalized not in SPECIES_MAP:
            supported = ", ".join(sorted(SPECIES_MAP.keys()))
            raise ValueError(
                f"fish[{idx}] species '{species}' is not supported. Supported: {supported}"
            )

        parsed_fish.append(
            {
                "species": species,
                "weight": float(entry["weight"]),
                "length": float(entry["length"]),
                "location": str(entry["location"]),
                "description": str(entry["description"]),
                "nickname": str(entry.get("nickname", "")).strip(),
            }
        )

    return {
        "tank_title": title,
        "seaweed_quantity": quantity,
        "seaweed_height": height,
        "fish": parsed_fish,
    }


def make_config_seaweed(
    bounds: TankBounds, rng: random.Random, quantity: int, fixed_height: int
) -> list[Seaweed]:
    available_x = list(range(bounds.left + 2, bounds.right - 1, 3))
    if not available_x or quantity <= 0:
        return []

    max_height = max(2, bounds.bottom - bounds.water_y - 1)
    plant_height = max(2, min(fixed_height, max_height))

    if quantity <= len(available_x):
        positions = rng.sample(available_x, k=quantity)
    else:
        positions = [rng.choice(available_x) for _ in range(quantity)]

    patch: list[Seaweed] = []
    for x in positions:
        patch.append(
            Seaweed(
                x=x,
                height=plant_height,
                branch_number=rng.randint(1, 4),
                stem_char=rng.choice(["|", "!", ";"]),
                branch_char=rng.choice(["/", "\\", "~"]),
                sway_amplitude=rng.uniform(0.45, 1.4),
                sway_speed=rng.uniform(0.08, 0.18),
                sway_phase=rng.uniform(0.0, 6.28318),
            )
        )
    return patch


def make_config_fish(bounds: TankBounds, rng: random.Random, fish_specs: list[dict[str, Any]]) -> list[Fish]:
    fish_school: list[Fish] = []
    min_y = bounds.water_y + 1
    max_y = bounds.bottom - 1
    depth_span = max(1, max_y - min_y)

    for spec in fish_specs:
        species_key = normalize_species_name(spec["species"])
        fish_cls = SPECIES_MAP[species_key]

        direction = rng.choice([-1, 1])
        x = float(rng.randint(bounds.left + 1, max(bounds.left + 1, bounds.right - 12)))

        temp_fish = fish_cls(rng=rng, x=x, y=float(min_y), direction=direction)
        preferred_depth = temp_fish.traits.favorite_depth + temp_fish.depth_preference_offset
        preferred_depth = max(0.0, min(1.0, preferred_depth))
        preferred_y = min_y + preferred_depth * depth_span
        temp_fish.y = max(min_y, min(max_y, preferred_y + rng.uniform(-1.0, 1.0)))

        temp_fish.catch_weight_lb = float(spec["weight"])
        temp_fish.catch_length_in = float(spec["length"])
        temp_fish.catch_location = spec["location"]
        temp_fish.catch_description = spec["description"]
        temp_fish.catch_nickname = spec.get("nickname") or None

        fish_school.append(temp_fish)

    return fish_school


def run(stdscr: curses.window, config: dict[str, Any]) -> None:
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
        next_tank = Tank.create_for_terminal(height, width, title=config["tank_title"])
        if next_tank is None:
            tank = None
        elif tank is None or tank.bounds != next_tank.bounds:
            tank = next_tank

        if tank is not None:
            if not tank.fish_school:
                tank.fish_school = make_config_fish(tank.bounds, rng, config["fish"])
            if not tank.seaweed_patch:
                tank.seaweed_patch = make_config_seaweed(
                    tank.bounds,
                    rng,
                    config["seaweed_quantity"],
                    config["seaweed_height"],
                )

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
    args = parse_args()
    try:
        config = load_config(Path(args.config))
    except ValueError as exc:
        print(f"Config error: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
    curses.wrapper(run, config)


if __name__ == "__main__":
    main()
