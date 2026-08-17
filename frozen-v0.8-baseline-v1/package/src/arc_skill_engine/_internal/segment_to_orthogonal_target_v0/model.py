"""Exact private operands for segment-to-orthogonal-target."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from arc_skill_engine.runtime.values import MaskValue


def _require_mask_tuple(value: object, name: str) -> tuple[MaskValue, ...]:
    if type(value) is not tuple:
        raise TypeError(f"{name} must contain one exact mask tuple")
    if any(type(member) is not MaskValue for member in value):
        raise TypeError(f"{name} members must be exact MaskValue values")
    return value


@dataclass(frozen=True, slots=True)
class ComponentPartition:
    """Complete maximal monochromatic four-connected foreground components."""

    components: tuple[MaskValue, ...]

    def __post_init__(self) -> None:
        _require_mask_tuple(self.components, "component partition")


@dataclass(frozen=True, slots=True)
class ComponentSelector:
    """Explicit nonempty source component masks."""

    components: tuple[MaskValue, ...]

    def __post_init__(self) -> None:
        _require_mask_tuple(self.components, "component selector")


@dataclass(frozen=True, slots=True)
class TargetSelector:
    """Explicit selector for exactly one target component mask."""

    component: MaskValue

    def __post_init__(self) -> None:
        if type(self.component) is not MaskValue:
            raise TypeError("target selector member must be one exact MaskValue")


class SegmentPaintColorPolicy(Enum):
    """Governed V0 paint-color policy."""

    SOURCE_COMPONENT_COLOR = "source_component_color"
