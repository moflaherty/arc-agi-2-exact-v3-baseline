"""Private records for non-emitting candidate confidence review.

This module is deliberately internal.  Its records are evidence about candidate
programs; they are not permission for a solver to emit a prediction.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Protocol


Grid = tuple[tuple[int, ...], ...]
TrainingPair = tuple[list[list[int]] | Grid, list[list[int]] | Grid]


class EvaluatesGrid(Protocol):
    @property
    def structural_key(self) -> str: ...

    def evaluate(self, value: list[list[int]] | Grid) -> Grid: ...


class GateDisposition(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    INAPPLICABLE = "INAPPLICABLE"


class ColorSemantics(str, Enum):
    RELATIONAL = "RELATIONAL"
    FIXED_OR_UNDECLARED = "FIXED_OR_UNDECLARED"


class ProposalDisposition(str, Enum):
    PROPOSED = "PROPOSED"
    REJECTED = "REJECTED"
    AMBIGUOUS = "AMBIGUOUS"
    EXHAUSTED = "EXHAUSTED"
    TIMED_OUT = "TIMED_OUT"


@dataclass(frozen=True, slots=True)
class Candidate:
    family: str
    program: EvaluatesGrid
    color_semantics: ColorSemantics = ColorSemantics.FIXED_OR_UNDECLARED

    @property
    def structural_key(self) -> str:
        return self.program.structural_key

    @property
    def identity(self) -> str:
        return f"{self.family}:{self.structural_key}"


@dataclass(frozen=True, slots=True)
class GateResult:
    gate: str
    disposition: GateDisposition
    observations: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ConfidenceRecord:
    candidate_identity: str
    gates: tuple[GateResult, ...]
    review_eligible: bool
    runtime_emission_authorized: bool = False

    def __post_init__(self) -> None:
        if self.runtime_emission_authorized:
            raise ValueError("candidate confidence records cannot authorize runtime emission")
