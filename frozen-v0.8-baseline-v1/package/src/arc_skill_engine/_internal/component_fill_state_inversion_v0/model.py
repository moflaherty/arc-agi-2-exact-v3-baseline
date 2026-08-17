"""Exact private operands for connected-component fill-state inversion."""

from __future__ import annotations

from dataclasses import dataclass

from arc_skill_engine.runtime.values import MaskValue


@dataclass(frozen=True, slots=True)
class ComponentPartition:
    """Explicit masks proposed as a complete monochromatic component partition."""

    components: tuple[MaskValue, ...]

    def __post_init__(self) -> None:
        if type(self.components) is not tuple:
            raise TypeError("component partition must contain one exact mask tuple")
        if any(type(component) is not MaskValue for component in self.components):
            raise TypeError("component partition members must be exact MaskValue values")


@dataclass(frozen=True, slots=True)
class ComponentSelector:
    """Explicit masks selected from one component partition."""

    components: tuple[MaskValue, ...]

    def __post_init__(self) -> None:
        if type(self.components) is not tuple:
            raise TypeError("component selector must contain one exact mask tuple")
        if any(type(component) is not MaskValue for component in self.components):
            raise TypeError("component selector members must be exact MaskValue values")
