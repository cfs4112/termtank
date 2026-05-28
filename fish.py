from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Protocol

from models import FishIntent, FishTypeInfo, TankBounds, WorldState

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
class FishTraits:
    speed: float
    art: str
    favorite_depth: float
    neuroticity: float
    bubble_rate: float
    rarity: float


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
    depth_wander_rate: float = 0.06
    depth_wander_amplitude: float = 1.1

    def decide(self, fish: "Fish", world: WorldState) -> FishIntent:
        min_depth_y = world.bounds.water_y + 1
        max_depth_y = world.bounds.bottom - 1
        depth_span = max(1, max_depth_y - min_depth_y)
        preferred_depth = fish.traits.favorite_depth + fish.depth_preference_offset
        target_depth = min_depth_y + preferred_depth * depth_span
        target_depth += math.sin(
            world.tick * self.depth_wander_rate + fish.depth_variation_phase
        ) * (self.depth_wander_amplitude * fish.depth_variation_scale)
        target_depth = max(min_depth_y, min(max_depth_y, target_depth))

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
    catch_weight_lb: float | None = None
    catch_length_in: float | None = None
    catch_location: str | None = None
    catch_description: str | None = None
    catch_nickname: str | None = None
    depth_preference_offset: float = 0.0
    depth_variation_phase: float = 0.0
    depth_variation_scale: float = 1.0

    def __post_init__(self) -> None:
        # Give each fish a unique depth lane and gentle vertical sway to reduce overlap.
        seed = hash((self.name, int(self.x * 10), int(self.y * 10), self.direction))
        rng = random.Random(seed)
        self.depth_preference_offset = rng.uniform(-0.12, 0.12)
        self.depth_variation_phase = rng.uniform(0.0, math.tau)
        self.depth_variation_scale = rng.uniform(0.7, 1.35)

    def render_art(self) -> str:
        art = self.traits.art
        if self.direction < 0:
            art = mirror_sprite(art)

        return art

    def update(self, world: WorldState) -> None:
        intent = self.brain.decide(self, world)

        max_dx = max(0.08, self.traits.speed)
        max_dy = max(0.05, self.traits.speed * 0.25)
        dx = max(-max_dx, min(max_dx, intent.dx))
        dy = max(-max_dy, min(max_dy, intent.dy))

        self.x += dx
        self.y += dy


class LargeMouthBass(Fish):
    def __init__(self, rng: random.Random, x: float, y: float, direction: int):
        super().__init__(
            name="largemouth bass",
            traits=FishTraits(
                speed=0.75,
                art="><{{(°O",
                favorite_depth=0.7,
                neuroticity=rng.uniform(0.05, 0.3),
                bubble_rate=0.022,
                rarity=1.6,
            ),
            x=x,
            y=y,
            direction=direction,
            brain=DefaultCruiseBrain(),
        )


class Catfish(Fish):
    def __init__(self, rng: random.Random, x: float, y: float, direction: int):
        super().__init__(
            name="catfish",
            traits=FishTraits(
                speed=0.2,
                art="><//;o",
                favorite_depth=1,
                neuroticity=rng.uniform(0.35, 0.8),
                bubble_rate=0.07,
                rarity=2.2,
            ),
            x=x,
            y=y,
            direction=direction,
            brain=DefaultCruiseBrain(),
        )


class Bluegill(Fish):
    def __init__(self, rng: random.Random, x: float, y: float, direction: int):
        super().__init__(
            name="bluegill",
            traits=FishTraits(
                speed=0.42,
                art="}(;.",
                favorite_depth=0.4,
                neuroticity=rng.uniform(0.2, 0.55),
                bubble_rate=0.016,
                rarity=1.0,
            ),
            x=x,
            y=y,
            direction=direction,
            brain=DefaultCruiseBrain(),
        )


class Pufferfish(Fish):
    def __init__(self, rng: random.Random, x: float, y: float, direction: int):
        super().__init__(
            name="pufferfish",
            traits=FishTraits(
                speed=0.3,
                art=">{°-}",
                favorite_depth=0.5,
                neuroticity=rng.uniform(0.45, 0.9),
                bubble_rate=0.02,
                rarity=5,
            ),
            x=x,
            y=y,
            direction=direction,
            brain=DefaultCruiseBrain(),
        )


class Pike(Fish):
    def __init__(self, rng: random.Random, x: float, y: float, direction: int):
        super().__init__(
            name="pike",
            traits=FishTraits(
                speed=0.72,
                art="><{{{{{(~\\>",
                favorite_depth=0.62,
                neuroticity=rng.uniform(0.18, 0.45),
                bubble_rate=0.02,
                rarity=3.2,
            ),
            x=x,
            y=y,
            direction=direction,
            brain=DefaultCruiseBrain(),
        )

class SmallMouthBass(Fish):
    def __init__(self, rng: random.Random, x: float, y: float, direction: int):
        super().__init__(
            name="smallmouth bass",
            traits=FishTraits(
                speed=0.65,
                art="><{(°o",
                favorite_depth=0.87,
                neuroticity=rng.uniform(0.19, 0.50),
                bubble_rate=0.03,
                rarity=1.8,
            ),
            x=x,
            y=y,
            direction=direction,
            brain=DefaultCruiseBrain(),
        )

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


def collect_fish_types(fish_school: list[Fish]) -> list[FishTypeInfo]:
    """Collect unique fish types and summary traits for menu pages."""
    type_map: dict[str, FishTypeInfo] = {}
    for fish in fish_school:
        if fish.name not in type_map:
            type_map[fish.name] = FishTypeInfo(
                name=fish.name,
                art=fish.traits.art,
                speed=fish.traits.speed,
                favorite_depth=fish.traits.favorite_depth,
                count=0,
            )
        type_map[fish.name].count += 1

        details: list[str] = []
        detail_map: dict[str, str] = {}
        if fish.catch_nickname:
            details.append(f'"{fish.catch_nickname}"')
            detail_map["nickname"] = fish.catch_nickname
        if fish.catch_weight_lb is not None:
            weight_text = f"{fish.catch_weight_lb:.2f} lb"
            details.append(weight_text)
            detail_map["weight"] = weight_text
        if fish.catch_length_in is not None:
            length_text = f"{fish.catch_length_in:.1f} in"
            details.append(length_text)
            detail_map["length"] = length_text
        if fish.catch_location:
            details.append(f"@ {fish.catch_location}")
            detail_map["location"] = fish.catch_location
        if fish.catch_description:
            details.append(f"- {fish.catch_description}")
            detail_map["description"] = fish.catch_description
        if details:
            type_map[fish.name].catch_entries.append(" ".join(details))
            type_map[fish.name].catch_details.append(detail_map)

    return [type_map[name] for name in sorted(type_map.keys())]


def make_initial_fish(bounds: TankBounds, rng: random.Random) -> list[Fish]:
    """Create a mixed school using a parent fish and child species classes."""
    mid_y = (bounds.water_y + bounds.bottom) / 2
    return [
        Fish(
            name="starter-fish",
            traits=FishTraits(
                speed=0.5,
                art="><>",
                favorite_depth=0.55,
                neuroticity=rng.uniform(0.15, 0.45),
                bubble_rate=0.018,
                rarity=1.0,
            ),
            x=float(bounds.left + 6),
            y=float(mid_y),
            direction=1,
            brain=DefaultCruiseBrain(),
        ),
        LargeMouthBass(
            rng=rng,
            x=float(bounds.left + 3),
            y=float(mid_y - 4),
            direction=1,
        ),
        Catfish(
            rng=rng,
            x=float(bounds.left + 3),
            y=float(mid_y + 10),
            direction=1,
        ),
        Catfish(
            rng=rng,
            x=float(bounds.left + 1),
            y=float(mid_y + 12),
            direction=1,
        ),
        Bluegill(
            rng=rng,
            x=float(bounds.left + 10),
            y=float(mid_y - 1),
            direction=1,
        ),
        # Pufferfish(rng=rng, x=float(bounds.left + 14), y=float(mid_y + 2), direction=-1),
        Pike(
            rng=rng,
            x=float(bounds.left + 20),
            y=float(mid_y - 6),
            direction=-1,
        ),
        SmallMouthBass(
            rng=rng,
            x=float(bounds.left + 25),
            y=float(mid_y + 3),
            direction=1,
        ),
    ]
