"""Dedup-invariant reconstruction policy for a bounded private fallback."""

from __future__ import annotations

from arc_skill_engine._internal.color_introduction_v1 import search as search_regions
from arc_skill_engine._internal.color_introduction_v1 import search_markers
from arc_skill_engine._internal.extraction_composition_v1 import search as search_extractions
from arc_skill_engine._internal.same_shape_composition_v1 import search as search_same_shape
from arc_skill_engine._internal.same_shape_composition_v1 import search_cell_rules

from .policy import Program, StablePolicyResult, _candidates
from .search import SynthesizedProgram, _infer_mapping


def _reviewed_candidates(
    pairs: tuple[tuple[list[list[int]], list[list[int]]], ...],
) -> tuple[Program, ...]:
    programs: tuple[Program, ...] = (
        *search_same_shape(pairs),
        *search_cell_rules(pairs),
        *search_regions(pairs),
        *search_markers(pairs),
        *search_extractions(pairs),
    )
    by_identity = {program.structural_key: program for program in programs}
    return tuple(by_identity[key] for key in sorted(by_identity))


def find_dedup_invariant_programs(
    pairs: tuple[tuple[list[list[int]], list[list[int]]], ...],
    *,
    enumeration_timeout_seconds: float = 2.0,
) -> StablePolicyResult:
    """Return programs reconstructible independently of semantic dedup representatives.

    Budget exhaustion excludes enumerated programs because an incomplete enumeration
    cannot establish prediction unanimity. Reviewed finite-family candidates remain
    eligible because their searches are complete and independently reconstructed.
    """

    programs, exhausted, unique_states = _candidates(
        pairs, enumeration_timeout_seconds=enumeration_timeout_seconds
    )
    if not programs or len(pairs) < 2:
        return StablePolicyResult((), exhausted, unique_states)
    stable = []
    for program in programs:
        if exhausted and isinstance(program, SynthesizedProgram):
            continue
        reconstructible = True
        for held in range(len(pairs)):
            projection = pairs[:held] + pairs[held + 1 :]
            if isinstance(program, SynthesizedProgram):
                values = tuple(program.expression.evaluate(source) for source, _ in projection)
                targets = tuple(tuple(tuple(row) for row in target) for _, target in projection)
                if _infer_mapping(values, targets) != program.color_map:
                    reconstructible = False
                    break
            elif program.structural_key not in {
                candidate.structural_key for candidate in _reviewed_candidates(projection)
            }:
                reconstructible = False
                break
        if reconstructible:
            stable.append(program)
    return StablePolicyResult(tuple(stable), exhausted, unique_states)
