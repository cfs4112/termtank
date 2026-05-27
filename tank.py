#!/usr/bin/env python3
"""Simple terminal fishtank scaffold using curses."""

import curses
import random
import time
from dataclasses import dataclass
from typing import Protocol

FRAME_DELAY = 0.08
MIRROR_TRANSLATION = str.maketrans(
    {
        "<": ">",
        ">": "<",
        "(": ")",
        ")": "(",
        "[": "]",
        "]": "[",
        "{": "}",
        "}": "{",
        "/": "\\",
        "\\": "/",
    }
)


def mirror_sprite(text: str) -> str:
    """Flip sprite orientation by reversing and mirroring directional characters."""
    return text[::-1].translate(MIRROR_TRANSLATION)


@dataclass
class Bubble:
    x: int
    y: float
    size: int
    rise_speed: float
    shrink_timer: float


@dataclass
class TankBounds:
    top: int
    left: int
    bottom: int
    right: int
    water_y: int


@dataclass
class WorldState:
    tick: int
    bounds: TankBounds
    rng: random.Random


@dataclass
class FishTraits:
    speed: float
    size: int
    art: str
    favorite_depth: float
    neuroticity: float


@dataclass
class FishIntent:
    dx: float
    dy: float


class FishBrain(Protocol):
    def decide(self, fish: "Fish", world: WorldState) -> FishIntent:
        """Return a desired movement vector for this frame."""


@dataclass
class DefaultCruiseBrain:
    """Baseline movement controller that can be replaced by richer AI later."""

    jitter_strength: float = 0.05
    depth_pull: float = 0.08
    vertical_move_chance: float = 0.22
    strong_correction_band: float = 2.0
    direction_flip_rate: float = 0.04

    def decide(self, fish: "Fish", world: WorldState) -> FishIntent:
        min_depth_y = world.bounds.water_y + 1
        max_depth_y = world.bounds.bottom - 1
        depth_span = max(1, max_depth_y - min_depth_y)
        target_depth = min_depth_y + fish.traits.favorite_depth * depth_span

        # More neurotic fish are more likely to abruptly flip direction.
        flip_chance = fish.traits.neuroticity * self.direction_flip_rate
        if world.rng.random() < flip_chance:
            fish.direction *= -1

        vertical_error = target_depth - fish.y
        if abs(vertical_error) > self.strong_correction_band or (
            world.rng.random() < self.vertical_move_chance
        ):
            dy = vertical_error * self.depth_pull + world.rng.uniform(
                -self.jitter_strength, self.jitter_strength
            )
        else:
            dy = 0.0

        dx = fish.direction * fish.traits.speed
        return FishIntent(dx=dx, dy=dy)


@dataclass
class Fish:
    name: str
    traits: FishTraits
    x: float
    y: float
    direction: int
    brain: FishBrain

    def render_art(self) -> str:
        art = self.traits.art
        if self.direction < 0:
            art = mirror_sprite(art)

        # Primitive scaling for now; replaceable with sprite sheets later.
        return art * max(1, self.traits.size)

    def update(self, world: WorldState) -> None:
        intent = self.brain.decide(self, world)

        max_dx = max(0.08, self.traits.speed)
        max_dy = max(0.05, self.traits.speed * 0.25)
        dx = max(-max_dx, min(max_dx, intent.dx))
        dy = max(-max_dy, min(max_dy, intent.dy))

        self.x += dx
        self.y += dy


@dataclass
class FishTypeInfo:
    name: str
    art: str
    speed: float
    size: int
    favorite_depth: float
    count: int


def clamp_fish_to_bounds(fish: Fish, bounds: TankBounds) -> None:
    min_x = bounds.left + 1
    max_x = bounds.right - max(1, len(fish.render_art()))
    min_y = bounds.water_y + 1
    max_y = bounds.bottom - 1

    if fish.x <= min_x:
        fish.x = float(min_x)
        fish.direction = 1
    elif fish.x >= max_x:
        fish.x = float(max_x)
        fish.direction = -1

    fish.y = max(min_y, min(max_y, fish.y))


def update_fish_school(
    fish_school: list[Fish], tick: int, bounds: TankBounds, rng: random.Random
) -> None:
    world = WorldState(tick=tick, bounds=bounds, rng=rng)
    for fish in fish_school:
        fish.update(world)
        clamp_fish_to_bounds(fish, bounds)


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


def collect_fish_types(fish_school: list[Fish]) -> list[FishTypeInfo]:
    """Collect unique fish types and summary traits for menu pages."""
    type_map: dict[str, FishTypeInfo] = {}
    for fish in fish_school:
        if fish.name not in type_map:
            type_map[fish.name] = FishTypeInfo(
                name=fish.name,
                art=fish.traits.art,
                speed=fish.traits.speed,
                size=fish.traits.size,
                favorite_depth=fish.traits.favorite_depth,
                count=0,
            )
        type_map[fish.name].count += 1

    return [type_map[name] for name in sorted(type_map.keys())]


def draw_popup_menu(
    stdscr: curses.window,
    fish_school: list[Fish],
    selected_index: int,
    menu_page: str,
) -> None:
    """Draw a centered interactive popup with fish type list and details view."""
    height, width = stdscr.getmaxyx()
    fish_types = collect_fish_types(fish_school)

    if not fish_types:
        rows = ["No fish in tank"]
        title = " Fish Types "
        help_text = "Press m or ESC to close"
    elif menu_page == "detail":
        selected = fish_types[selected_index]
        title = " Fish Details "
        rows = [
            selected.art,
            f"Name: {selected.name}",
            f"Count: {selected.count}",
            f"Speed: {selected.speed:.2f}",
            f"Size: {selected.size}",
            f"Favorite depth: {selected.favorite_depth:.2f}",
        ]
        help_text = "Enter or b to go back | m or ESC to close"
    else:
        title = " Fish Types "
        rows = []
        for idx, fish_type in enumerate(fish_types):
            prefix = ">" if idx == selected_index else " "
            rows.append(f"{prefix} {fish_type.art}")
        help_text = "Up/Down select | Enter details | m or ESC close"

    max_content = max(len(title), len(help_text), *(len(row) for row in rows))
    box_width = min(width - 4, max(28, max_content + 4))
    visible_rows = min(len(rows), max(1, height - 8))
    box_height = visible_rows + 4

    box_top = max(1, (height - box_height) // 2)
    box_left = max(2, (width - box_width) // 2)
    box_bottom = min(height - 2, box_top + box_height - 1)
    box_right = min(width - 3, box_left + box_width - 1)

    for y in range(box_top, box_bottom + 1):
        for x in range(box_left, box_right + 1):
            safe_addch(stdscr, y, x, " ")

    for x in range(box_left + 1, box_right):
        safe_addch(stdscr, box_top, x, curses.ACS_HLINE)
        safe_addch(stdscr, box_bottom, x, curses.ACS_HLINE)

    for y in range(box_top + 1, box_bottom):
        safe_addch(stdscr, y, box_left, curses.ACS_VLINE)
        safe_addch(stdscr, y, box_right, curses.ACS_VLINE)

    safe_addch(stdscr, box_top, box_left, curses.ACS_ULCORNER)
    safe_addch(stdscr, box_top, box_right, curses.ACS_URCORNER)
    safe_addch(stdscr, box_bottom, box_left, curses.ACS_LLCORNER)
    safe_addch(stdscr, box_bottom, box_right, curses.ACS_LRCORNER)

    safe_addstr(stdscr, box_top, box_left + 2, title[: max(0, box_width - 4)])

    row_start = box_top + 1
    max_row_text = max(0, box_width - 4)
    start_idx = 0
    if len(rows) > visible_rows and selected_index >= visible_rows:
        start_idx = selected_index - visible_rows + 1

    for idx in range(visible_rows):
        row_idx = start_idx + idx
        if row_idx >= len(rows):
            break
        text_x = box_left + 2
        if menu_page == "detail" and row_idx == 0:
            text_x = max(box_left + 2, box_left + (box_width - len(rows[row_idx])) // 2)
        safe_addstr(
            stdscr,
            row_start + idx,
            text_x,
            rows[row_idx][:max_row_text],
        )

    safe_addstr(
        stdscr,
        box_bottom,
        max(box_left + 2, box_right - len(help_text) - 1),
        help_text[: max(0, box_width - 4)],
    )


def make_initial_fish(bounds: TankBounds) -> list[Fish]:
    mid_y = (bounds.water_y + bounds.bottom) / 2
    return [
        Fish(
            name="starter-fish",
            traits=FishTraits(
                speed=0.5,
                size=1,
                art="><))'>",
                favorite_depth=0.55,
                neuroticity=random.uniform(0.15, 0.45),
            ),
            x=float(bounds.left + 6),
            y=float(mid_y),
            direction=1,
            brain=DefaultCruiseBrain(),
        ),
        Fish(
            name="large-mouth-bass",
            traits=FishTraits(
                speed=0.75,
                size=1,
                art="><{{(°O",
                favorite_depth=0.7,
                neuroticity=random.uniform(0.05, 0.3),
            ),
            x=float(bounds.left + 3),
            y=float(mid_y - 4),
            direction=1,
            brain=DefaultCruiseBrain(),
        ),
        Fish(
            name="catfish",
            traits=FishTraits(
                speed=0.2,
                size=1,
                art="><//;o",
                favorite_depth=1,
                neuroticity=random.uniform(0.35, 0.8),
            ),
            x=float(bounds.left + 3),
            y=float(mid_y + 10),
            direction=1,
            brain=DefaultCruiseBrain(),
        )
    ]


def draw_tank(
    stdscr: curses.window,
    tick: int,
    bubbles: list[Bubble],
    fish_school: list[Fish],
    show_menu: bool,
    menu_selection: int,
    menu_page: str,
) -> None:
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

    footer = "Press m for fish menu | q to quit"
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
    rng = random.Random()
    bubbles: list[Bubble] = []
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
                fish_school = make_initial_fish(bounds)

            maybe_spawn_bubble_cluster(bubbles, left, right, bottom)
            bubbles = update_bubbles(bubbles, water_y, left, right)
            update_fish_school(fish_school, tick, bounds, rng)
        else:
            bubbles.clear()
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
            fish_school,
            show_menu,
            menu_selection,
            menu_page,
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

        tick += 1
        time.sleep(FRAME_DELAY)


def main() -> None:
    curses.wrapper(run)


if __name__ == "__main__":
    main()
