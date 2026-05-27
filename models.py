from __future__ import annotations

import random
from dataclasses import dataclass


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
