"""Bounded reuse of existing exact-search families for proposal review."""

from __future__ import annotations

from collections.abc import Callable

from arc_skill_engine._internal.component_relation_v1 import search as component_relation
from arc_skill_engine._internal.exposed_strategy_v1 import search as exposed_strategy
from arc_skill_engine._internal.geometric_completion_v1 import search as geometric_completion
from arc_skill_engine._internal.high_leverage_vocabulary_v1 import search as high_leverage
from arc_skill_engine._internal.lane1_subcluster_v1 import search as relational
from arc_skill_engine._internal.local_rewrite_v1 import search as local_rewrite
from arc_skill_engine._internal.mass_rearrangement_v1 import search as mass_rearrangement
from arc_skill_engine._internal.sparse_edit_v1 import search as sparse_edit
from arc_skill_engine._internal.subgrid_extraction_v1 import search as subgrid_extraction
from arc_skill_engine._internal.topology_render_v1 import search as topology_render

from .model import Candidate, ColorSemantics, EvaluatesGrid, TrainingPair


FamilySearch = Callable[[tuple[TrainingPair, ...]], tuple[EvaluatesGrid, ...]]

_FAMILIES: tuple[tuple[str, FamilySearch], ...] = (
    ("relational", relational),
    ("sparse_edit", sparse_edit),
    ("subgrid_extraction", subgrid_extraction),
    ("topology_render", topology_render),
    ("geometric_completion", geometric_completion),
    ("component_relation", component_relation),
    ("mass_rearrangement", mass_rearrangement),
    ("local_rewrite", local_rewrite),
    ("exposed_strategy", exposed_strategy),
    ("high_leverage_vocabulary", high_leverage),
)


def _color_semantics(family: str, structural_key: str) -> ColorSemantics:
    relational_prefixes = (
        "high_leverage:relative_order:",
        "high_leverage:shape_equivalence:",
        "relative_order:",
        "shape_equivalence:",
        "relational:",
    )
    if family in {"relational", "high_leverage_vocabulary"} and structural_key.startswith(
        relational_prefixes
    ) and ":recolor_selected:" not in structural_key:
        return ColorSemantics.RELATIONAL
    return ColorSemantics.FIXED_OR_UNDECLARED


def search_candidates(training_pairs: tuple[TrainingPair, ...]) -> tuple[Candidate, ...]:
    result: list[Candidate] = []
    seen: set[str] = set()
    for family, search in _FAMILIES:
        try:
            programs = search(training_pairs)
        except (IndexError, KeyError, TypeError, ValueError):
            continue
        for program in programs:
            candidate = Candidate(family, program, _color_semantics(family, program.structural_key))
            if candidate.identity not in seen:
                seen.add(candidate.identity)
                result.append(candidate)
    return tuple(sorted(result, key=lambda candidate: candidate.identity))


def search_family(family: str, training_pairs: tuple[TrainingPair, ...]) -> tuple[Candidate, ...]:
    search = dict(_FAMILIES)[family]
    return tuple(
        Candidate(family, program, _color_semantics(family, program.structural_key))
        for program in search(training_pairs)
    )
