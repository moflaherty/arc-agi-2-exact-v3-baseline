"""Frozen-candidate policy combining reviewed private program families."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from arc_skill_engine._internal.color_introduction_v1 import search as search_regions
from arc_skill_engine._internal.color_introduction_v1 import search_markers
from arc_skill_engine._internal.extraction_composition_v1 import search as search_extractions
from arc_skill_engine._internal.same_shape_composition_v1 import search as search_same_shape
from arc_skill_engine._internal.same_shape_composition_v1 import search_cell_rules

from .search import Grid, enumerate_programs


class Program(Protocol):
    structural_key: str

    def evaluate(self, value: list[list[int]] | Grid) -> Grid: ...


@dataclass(frozen=True, slots=True)
class StablePolicyResult:
    programs: tuple[Program, ...]
    enumeration_budget_exhausted: bool
    unique_states: int


def _candidates(
    pairs: tuple[tuple[list[list[int]], list[list[int]]], ...],
    *,
    enumeration_timeout_seconds: float,
) -> tuple[tuple[Program, ...], bool, int]:
    enumerated = enumerate_programs(
        pairs, max_depth=3, timeout_seconds=enumeration_timeout_seconds
    )
    programs: tuple[Program, ...] = (
        *search_same_shape(pairs),
        *search_cell_rules(pairs),
        *search_regions(pairs),
        *search_markers(pairs),
        *search_extractions(pairs),
        *enumerated.programs,
    )
    by_identity = {program.structural_key: program for program in programs}
    return tuple(by_identity[key] for key in sorted(by_identity)), enumerated.budget_exhausted, enumerated.unique_states


def find_stable_programs(
    pairs: tuple[tuple[list[list[int]], list[list[int]]], ...],
    *,
    enumeration_timeout_seconds: float = 2.0,
) -> StablePolicyResult:
    """Return only candidates reconstructed after every held-out demonstration."""

    programs, exhausted, unique_states = _candidates(
        pairs, enumeration_timeout_seconds=enumeration_timeout_seconds
    )
    if not programs or len(pairs) < 2:
        return StablePolicyResult((), exhausted, unique_states)
    held_identities = []
    for held in range(len(pairs)):
        candidates, held_exhausted, held_states = _candidates(
            pairs[:held] + pairs[held + 1 :],
            enumeration_timeout_seconds=enumeration_timeout_seconds,
        )
        exhausted = exhausted or held_exhausted
        unique_states += held_states
        held_identities.append({candidate.structural_key for candidate in candidates})
    stable = tuple(
        program
        for program in programs
        if all(program.structural_key in identities for identities in held_identities)
    )
    return StablePolicyResult(stable, exhausted, unique_states)
