from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Callable

if TYPE_CHECKING:
    from fish import Fish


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
class FishIntent:
    dx: float
    dy: float


@dataclass
class FishTypeInfo:
    name: str
    art: str
    speed: float
    favorite_depth: float
    count: int
    catch_entries: list[str] = field(default_factory=list)
    catch_details: list[dict[str, str]] = field(default_factory=list)


@dataclass
class Seaweed:
    x: int
    height: int
    branch_number: int
    stem_char: str
    branch_char: str
    sway_amplitude: float
    sway_speed: float
    sway_phase: float


MIN_TANK_HEIGHT = 10
MIN_TANK_WIDTH = 30


def build_tank_bounds(height: int, width: int) -> TankBounds | None:
    """Return drawable tank bounds for the terminal size, or None if too small."""
    if height < MIN_TANK_HEIGHT or width < MIN_TANK_WIDTH:
        return None

    top = 1
    left = 2
    bottom = height - 2
    right = width - 3
    water_y = top + 2
    return TankBounds(top=top, left=left, bottom=bottom, right=right, water_y=water_y)


def make_seaweed_patch(bounds: TankBounds, rng: random.Random) -> list[Seaweed]:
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


@dataclass
class Tank:
    bounds: TankBounds
    title: str = " TERMTANK "
    bubbles: list[Bubble] = field(default_factory=list)
    fish_school: list[Fish] = field(default_factory=list)
    seaweed_patch: list[Seaweed] = field(default_factory=list)

    @classmethod
    def create_for_terminal(cls, height: int, width: int, title: str = " TERMTANK ") -> Tank | None:
        bounds = build_tank_bounds(height, width)
        if bounds is None:
            return None
        return cls(bounds=bounds, title=title)

    def ensure_seeded(
        self,
        rng: random.Random,
        fish_factory: Callable[[TankBounds, random.Random], list[Fish]],
        seaweed_factory: Callable[[TankBounds, random.Random], list[Seaweed]],
    ) -> None:
        if not self.fish_school:
            self.fish_school = fish_factory(self.bounds, rng)
        if not self.seaweed_patch:
            self.seaweed_patch = seaweed_factory(self.bounds, rng)
