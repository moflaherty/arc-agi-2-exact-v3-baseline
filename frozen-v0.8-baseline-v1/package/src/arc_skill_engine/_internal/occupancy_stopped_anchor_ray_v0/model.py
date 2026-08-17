"""Exact private operands for occupancy-stopped anchor rays."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from arc_skill_engine.runtime.values import MaskValue


Point = tuple[int, int]


class RayDirection(Enum):
    """The eight exact nonzero cardinal and diagonal unit directions."""

    UP = (-1, 0)
    UP_RIGHT = (-1, 1)
    RIGHT = (0, 1)
    DOWN_RIGHT = (1, 1)
    DOWN = (1, 0)
    DOWN_LEFT = (1, -1)
    LEFT = (0, -1)
    UP_LEFT = (-1, -1)


class RayPaintColorPolicy(Enum):
    """Governed V0 paint-color policy."""

    ANCHOR_COMPONENT_COLOR = "anchor_component_color"


@dataclass(frozen=True, slots=True)
class AnchorRaySpec:
    """One exact anchor mask, launch cell, and direction tuple."""

    component: MaskValue
    launch: Point
    directions: tuple[RayDirection, ...]

    def __post_init__(self) -> None:
        if type(self.component) is not MaskValue:
            raise TypeError("anchor component must be one exact MaskValue")
        if (
            type(self.launch) is not tuple
            or len(self.launch) != 2
            or any(type(coordinate) is not int for coordinate in self.launch)
        ):
            raise TypeError("anchor launch must be one exact integer point")
        if type(self.directions) is not tuple:
            raise TypeError("anchor directions must be one exact tuple")
        if any(type(direction) is not RayDirection for direction in self.directions):
            raise TypeError("anchor directions must contain exact RayDirection values")


@dataclass(frozen=True, slots=True)
class AnchorSelector:
    """Explicit nonempty anchor-ray specifications."""

    anchors: tuple[AnchorRaySpec, ...]

    def __post_init__(self) -> None:
        if type(self.anchors) is not tuple:
            raise TypeError("anchor selector must contain one exact tuple")
        if any(type(anchor) is not AnchorRaySpec for anchor in self.anchors):
            raise TypeError("anchor selector members must be exact AnchorRaySpec values")
