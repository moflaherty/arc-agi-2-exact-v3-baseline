"""Immutable private records for one bounded train-only search episode."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Generic, TypeVar


InputT = TypeVar("InputT")
OutputT = TypeVar("OutputT")


class SearchStatus(str, Enum):
    """Exact terminal disposition of one private search run."""

    EXACT = "exact"
    EXHAUSTED = "exhausted"
    CAPABILITY_GAP = "capability_gap"
    CONFORMANCE_FAILURE = "conformance_failure"


@dataclass(frozen=True, slots=True)
class TrainingPair(Generic[InputT, OutputT]):
    """One explicitly supplied training input and authoritative training output."""

    input: InputT
    output: OutputT


@dataclass(frozen=True, slots=True)
class ExecutionEnvelope(Generic[OutputT]):
    """Exact private executor return boundary."""

    output: OutputT


@dataclass(frozen=True, slots=True)
class CandidateProposal:
    """One source proposal using a caller-defined canonical structural key."""

    structural_key: str
    program: object
    description_length: int
    parents: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if type(self.structural_key) is not str or not self.structural_key:
            raise ValueError("structural_key must be one non-empty exact string")
        if type(self.description_length) is not int or self.description_length < 0:
            raise ValueError("description_length must be one non-negative exact integer")
        if type(self.parents) is not tuple or any(type(parent) is not str or not parent for parent in self.parents):
            raise TypeError("parents must be an exact tuple of non-empty exact strings")


@dataclass(frozen=True, slots=True)
class SearchBudget:
    """Hard finite limits for one search run."""

    max_generated: int
    max_unique: int
    max_executed: int
    max_non_improving: int
    max_elapsed_seconds: float

    def __post_init__(self) -> None:
        counts = (self.max_generated, self.max_unique, self.max_executed, self.max_non_improving)
        if any(type(value) is not int or value <= 0 for value in counts):
            raise ValueError("every search budget must be one positive exact integer")
        if type(self.max_elapsed_seconds) is not float or self.max_elapsed_seconds <= 0.0:
            raise ValueError("max_elapsed_seconds must be one positive exact float")


@dataclass(frozen=True, slots=True)
class CandidateResult:
    """Complete validation history for one executed unique candidate."""

    candidate_identity: str
    structural_key: str
    description_length: int
    parents: tuple[str, ...]
    duplicate_parents: tuple[str, ...]
    mismatches_by_pair: tuple[int, ...]
    total_mismatches: int
    exact: bool


@dataclass(frozen=True, slots=True)
class SearchOutcome:
    """Terminal immutable evidence for one bounded search run."""

    status: SearchStatus
    generated: int
    unique: int
    executed: int
    duplicates: int
    best_mismatches: int | None
    results: tuple[CandidateResult, ...]
    terminal_reason: str
