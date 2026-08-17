"""Private records for Phase 2 Development Vocabulary Wave 1."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Protocol

from arc_skill_engine.runtime.references import ExactSubjectReference
from arc_skill_engine.runtime.values import ExactColor, MaskValue


class Axis(str, Enum):
    """Exact grid axis without implicit orientation inference."""

    ROWS = "rows"
    COLUMNS = "columns"


class DevelopmentIdentityAuthority(Protocol):
    """Injected authority for fresh private development identities."""

    def allocate_subject(self, *, purpose: str) -> ExactSubjectReference:
        """Return one fresh exact subject for the declared purpose."""
        ...


@dataclass(frozen=True, slots=True)
class MonochromeComponent:
    """One exact row-major 4-connected monochrome component observation."""

    color: ExactColor
    mask: MaskValue
    cardinality: int
    bounds: tuple[int, int, int, int]
    is_solid_rectangle: bool

    def __post_init__(self) -> None:
        if type(self.color) is not ExactColor or type(self.mask) is not MaskValue:
            raise TypeError("component requires one exact color and mask")
        if type(self.cardinality) is not int or self.cardinality <= 0:
            raise ValueError("component cardinality must be a positive exact integer")
        if (
            type(self.bounds) is not tuple
            or len(self.bounds) != 4
            or any(type(value) is not int for value in self.bounds)
        ):
            raise TypeError("component bounds must be four exact integers")


@dataclass(frozen=True, slots=True)
class ConcatenationPlacement:
    """Exact source placement in one concatenated output frame."""

    source: ExactSubjectReference
    row_offset: int
    column_offset: int

    def __post_init__(self) -> None:
        if type(self.row_offset) is not int or type(self.column_offset) is not int:
            raise TypeError("placement offsets must be exact integers")
        if self.row_offset < 0 or self.column_offset < 0:
            raise ValueError("placement offsets cannot be negative")
