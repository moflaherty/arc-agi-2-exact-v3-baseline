"""One deterministic puzzle-to-program episode with an inert fallback boundary."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from arc_skill_engine._internal.automatic_portfolio_v1 import predict_automatic_portfolio
from arc_skill_engine._internal.bounded_search_v1 import SearchBudget
from arc_skill_engine._internal.broad_search_v1 import search as search_broad
from arc_skill_engine._internal.candidate_corpus_v01 import decode_program
from arc_skill_engine._internal.candidate_corpus_v02 import decode_program as decode_program_v02
from arc_skill_engine._internal.candidate_corpus_v03 import decode_program as decode_program_v03
from arc_skill_engine._internal.candidate_corpus_v04 import decode_program as decode_program_v04
from arc_skill_engine._internal.candidate_corpus_v05 import decode_program as decode_program_v05
from arc_skill_engine._internal.candidate_corpus_v06 import decode_program as decode_program_v06
from arc_skill_engine._internal.candidate_corpus_v07 import decode_program as decode_program_v07
from arc_skill_engine._internal.component_relation_v1 import search as search_component_relation
from arc_skill_engine._internal.exposed_strategy_v1 import search as search_exposed_strategy
from arc_skill_engine._internal.geometric_completion_v1 import search as search_geometric_completion
from arc_skill_engine._internal.lane1_subcluster_v1 import search as search_relational
from arc_skill_engine._internal.local_rewrite_v1 import search as search_local_rewrite
from arc_skill_engine._internal.mass_rearrangement_v1 import search as search_mass_rearrangement
from arc_skill_engine._internal.sparse_edit_v1 import search as search_sparse_edit
from arc_skill_engine._internal.subgrid_extraction_v1 import search as search_subgrid_extraction
from arc_skill_engine._internal.topology_render_v1 import search as search_topology_render
from arc_skill_engine._internal.strategy_search_v1 import evaluate_strategy

Grid = tuple[tuple[int, ...], ...]
Pair = tuple[list[list[int]], list[list[int]]]


class EpisodeStatus(str, Enum):
    SOLVED = "solved"
    AMBIGUOUS = "ambiguous"
    FALLBACK_REQUIRED = "fallback_required"


@dataclass(frozen=True, slots=True)
class EpisodeBudget:
    max_corpus_candidates: int = 200
    max_family_candidates: int = 600
    max_total_candidates: int = 2_000
    max_seconds_per_family: float = 5.0

    def __post_init__(self) -> None:
        counts = (self.max_corpus_candidates, self.max_family_candidates, self.max_total_candidates)
        if any(type(value) is not int or value <= 0 for value in counts):
            raise ValueError("episode counts must be positive exact integers")
        if type(self.max_seconds_per_family) is not float or self.max_seconds_per_family <= 0:
            raise ValueError("family seconds must be a positive exact float")


@dataclass(frozen=True, slots=True)
class CandidateRecord:
    record_id: str
    family: str
    structural_key: str
    encoding: dict[str, object]
    release_schema: str = "arc-skill-engine.candidate-corpus-release.v0.1"


@dataclass(frozen=True, slots=True)
class Attempt:
    source: str
    identity: str
    structural_key: str
    exact: bool
    mismatches_by_pair: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class FallbackRequest:
    disposition: str
    input_sha256: str
    training_pairs: tuple[tuple[Grid, Grid], ...]
    test_inputs: tuple[Grid, ...]
    scene_facts: tuple[str, ...]
    attempted_candidates: int
    search_trace: tuple[Attempt, ...]
    constraints: tuple[str, ...]
    model_called: bool = False


@dataclass(frozen=True, slots=True)
class EpisodeOutcome:
    status: EpisodeStatus
    predictions: tuple[tuple[Grid, ...], ...]
    selected_identity: str | None
    selected_source: str | None
    attempted_candidates: int
    trace: tuple[Attempt, ...]
    fallback: FallbackRequest | None


def _grid(value: list[list[int]] | Grid) -> Grid:
    return tuple(tuple(row) for row in value)


def _evaluate(program: object, family: str, value: list[list[int]]) -> Grid:
    if family in (
        "broad",
        "component_relation",
        "color_introduction",
        "extraction_composition",
        "geometric_completion",
        "local_rewrite",
        "mass_rearrangement",
        "sparse_edit",
        "subgrid_extraction",
        "topology_render",
    ):
        return program.evaluate(value)
    if family == "strategy":
        return evaluate_strategy(program, _grid(value))
    raise ValueError("unsupported candidate family")


def _mismatches(actual: Grid, expected: Grid) -> int:
    if len(actual) != len(expected) or any(len(a) != len(b) for a, b in zip(actual, expected)):
        return max(sum(map(len, actual)), sum(map(len, expected)), 1)
    return sum(a != b for actual_row, expected_row in zip(actual, expected) for a, b in zip(actual_row, expected_row))


def _relation_signature(source: list[list[int]] | Grid, target: list[list[int]] | Grid) -> dict[str, object]:
    source_grid = _grid(source)
    target_grid = _grid(target)
    source_area = len(source_grid) * len(source_grid[0])
    target_area = len(target_grid) * len(target_grid[0])
    same_shape = (
        len(source_grid) == len(target_grid)
        and len(source_grid[0]) == len(target_grid[0])
    )
    shape_relation = (
        "same"
        if same_shape
        else "smaller"
        if target_area < source_area
        else "larger"
        if target_area > source_area
        else "reshaped"
    )
    source_counts = Counter(cell for row in source_grid for cell in row)
    target_counts = Counter(cell for row in target_grid for cell in row)
    source_colors = set(source_counts)
    target_colors = set(target_counts)
    palette_relation = (
        "same"
        if source_colors == target_colors
        else "subset"
        if target_colors < source_colors
        else "superset"
        if target_colors > source_colors
        else "overlap"
        if target_colors & source_colors
        else "disjoint"
    )
    changed_source_colors = None
    changed_target_colors = None
    edit_density = "shape_changed"
    if same_shape:
        transitions = [
            (left, right)
            for source_row, target_row in zip(source_grid, target_grid, strict=True)
            for left, right in zip(source_row, target_row, strict=True)
            if left != right
        ]
        changed_source_colors = len({left for left, _ in transitions})
        changed_target_colors = len({right for _, right in transitions})
        fraction = len(transitions) / source_area
        edit_density = (
            "unchanged"
            if not transitions
            else "sparse"
            if fraction <= 0.10
            else "moderate"
            if fraction <= 0.35
            else "dense"
        )
    return {
        "changed_source_color_count": changed_source_colors,
        "changed_target_color_count": changed_target_colors,
        "color_mass_conserved": source_counts == target_counts,
        "edit_density": edit_density,
        "palette_relation": palette_relation,
        "shape_relation": shape_relation,
    }


def _preserves_stable_prediction_invariants(
    training_pairs: tuple[Pair, ...],
    test_inputs: tuple[list[list[int]], ...],
    predictions: tuple[Grid, ...],
) -> bool:
    if len(test_inputs) != len(predictions):
        return False
    training = tuple(_relation_signature(source, target) for source, target in training_pairs)
    predicted = tuple(
        _relation_signature(source, target)
        for source, target in zip(test_inputs, predictions, strict=True)
    )
    for key in training[0]:
        values = {row[key] for row in training}
        if len(values) == 1 and any(row[key] not in values for row in predicted):
            return False
    return True


def _identity(training_pairs: tuple[Pair, ...], test_inputs: tuple[list[list[int]], ...]) -> str:
    value = {"test_inputs": test_inputs, "training_pairs": training_pairs}
    data = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


def _scene_facts(training_pairs: tuple[Pair, ...], test_inputs: tuple[list[list[int]], ...]) -> tuple[str, ...]:
    input_shapes = sorted({(len(source), len(source[0])) for source, _ in training_pairs})
    output_shapes = sorted({(len(target), len(target[0])) for _, target in training_pairs})
    colors = Counter(cell for source, target in training_pairs for grid in (source, target) for row in grid for cell in row)
    return (
        f"training_pairs={len(training_pairs)}",
        f"test_inputs={len(test_inputs)}",
        f"input_shapes={input_shapes}",
        f"output_shapes={output_shapes}",
        f"colors={sorted(colors)}",
    )


def load_development_candidates(release: Path) -> tuple[CandidateRecord, ...]:
    """Load only proposed development candidates; task identities are never returned."""
    manifest = json.loads((release / "release-manifest.json").read_text(encoding="utf-8"))
    schema = manifest.get("schema")
    if schema not in (
        "arc-skill-engine.candidate-corpus-release.v0.1",
        "arc-skill-engine.candidate-corpus-release.v0.2",
        "arc-skill-engine.candidate-corpus-release.v0.3",
        "arc-skill-engine.candidate-corpus-release.v0.4",
        "arc-skill-engine.candidate-corpus-release.v0.5",
        "arc-skill-engine.candidate-corpus-release.v0.6",
        "arc-skill-engine.candidate-corpus-release.v0.7",
    ):
        raise ValueError("unsupported candidate release schema")
    records = []
    for member in manifest["members"]:
        if member["partition"] != "DEVELOPMENT":
            continue
        record = json.loads((release.parents[1] / member["path"]).read_text(encoding="utf-8"))
        if record["review_state"] != "PROPOSED" or record["current_use_state"] != "CANDIDATE_USE":
            continue
        records.append(
            CandidateRecord(
                record["record_id"],
                record["program"]["family"],
                record["program"]["structural_key"],
                record["program"]["encoding"],
                schema,
            )
        )
    return tuple(sorted(records, key=lambda record: record.record_id))


def solve_episode(
    *,
    training_pairs: tuple[Pair, ...],
    test_inputs: tuple[list[list[int]], ...],
    candidate_records: tuple[CandidateRecord, ...] = (),
    budget: EpisodeBudget = EpisodeBudget(),
    _require_stability: bool = True,
    _experimental_gap_strategies: bool = True,
) -> EpisodeOutcome:
    """Retrieve, search, verify, predict, or return an inert fallback request."""
    if not training_pairs or not test_inputs:
        raise ValueError("an episode requires training pairs and test inputs")
    trace: list[Attempt] = []
    solutions: list[tuple[str, str, tuple[Grid, ...]]] = []
    attempted = 0
    for record in candidate_records[: budget.max_corpus_candidates]:
        if attempted >= budget.max_total_candidates:
            break
        attempted += 1
        if record.release_schema == "arc-skill-engine.candidate-corpus-release.v0.7":
            program = decode_program_v07(record.encoding)
        elif record.release_schema == "arc-skill-engine.candidate-corpus-release.v0.6":
            program = decode_program_v06(record.encoding)
        elif record.release_schema == "arc-skill-engine.candidate-corpus-release.v0.5":
            program = decode_program_v05(record.encoding)
        elif record.release_schema == "arc-skill-engine.candidate-corpus-release.v0.4":
            program = decode_program_v04(record.encoding)
        elif record.release_schema == "arc-skill-engine.candidate-corpus-release.v0.3":
            program = decode_program_v03(record.encoding)
        elif record.release_schema == "arc-skill-engine.candidate-corpus-release.v0.2":
            program = decode_program_v02(record.encoding)
        else:
            program = decode_program(record.encoding)
        mismatch_rows = []
        try:
            for source, target in training_pairs:
                mismatch_rows.append(_mismatches(_evaluate(program, record.family, source), _grid(target)))
        except (IndexError, KeyError, TypeError, ValueError):
            mismatch_rows = [max(sum(map(len, target)), 1) for _, target in training_pairs]
        exact = not any(mismatch_rows)
        trace.append(Attempt("corpus", record.record_id, record.structural_key, exact, tuple(mismatch_rows)))
        if exact:
            try:
                predictions = tuple(_evaluate(program, record.family, value) for value in test_inputs)
            except (IndexError, KeyError, TypeError, ValueError):
                continue
            if record.family != "subgrid_extraction" or _preserves_stable_prediction_invariants(
                training_pairs, test_inputs, predictions
            ):
                solutions.append(("corpus", record.record_id, predictions))

    remaining = budget.max_total_candidates - attempted
    if remaining > 0 and not solutions:
        family_programs = (
            ("relational", search_relational(training_pairs)),
            ("sparse_edit", search_sparse_edit(training_pairs)),
            ("subgrid_extraction", search_subgrid_extraction(training_pairs)),
            ("topology_render", search_topology_render(training_pairs)),
            ("geometric_completion", search_geometric_completion(training_pairs)),
            ("component_relation", search_component_relation(training_pairs)),
            ("mass_rearrangement", search_mass_rearrangement(training_pairs)),
            ("local_rewrite", search_local_rewrite(training_pairs)),
        )
        experimental_strategies = (
            "local_rewrite:delete_unique_nonbackground_count",
            "local_rewrite:recolor_nonbackground_isolated_from_border:",
            "local_rewrite:swap_interior_colors_within_uniform_border",
            "mass_rearrangement:alternate_two_uniform_rows",
            "mass_rearrangement:move_center_2x2_to_corners",
            "subgrid_extraction:component_count_diagonal",
            "subgrid_extraction:unique_3x3_ring_color",
            "subgrid_extraction:unique_nonbackground_frequency_color",
            "topology_render:append_binary_complement:",
            "topology_render:append_or_prepend_horizontal_complement:",
            "topology_render:diagonal_pad_rows:",
            "topology_render:extend_singleton_away_from_nearest_edge:",
            "topology_render:invert_binary_then_tile_2x2",
            "topology_render:mirror_upper_left_across_cross",
            "topology_render:recolor_components_with_holes:",
            "topology_render:recolor_source_adjacent_to_reference_eight:",
            "topology_render:recolor_source_adjacent_to_reference_four:",
        )
        for family, programs in family_programs:
            for program in programs:
                if (
                    program.structural_key.startswith(experimental_strategies)
                    and not _experimental_gap_strategies
                ):
                    continue
                if attempted >= budget.max_total_candidates:
                    break
                attempted += 1
                trace.append(Attempt(f"search:{family}", program.structural_key, program.structural_key, True, tuple(0 for _ in training_pairs)))
                try:
                    predictions = tuple(program.evaluate(value) for value in test_inputs)
                except (IndexError, TypeError, ValueError):
                    continue
                solutions.append((f"search:{family}", program.structural_key, predictions))

        if _experimental_gap_strategies and not solutions:
            for program in search_exposed_strategy(training_pairs):
                if attempted >= budget.max_total_candidates:
                    break
                attempted += 1
                trace.append(
                    Attempt(
                        "search:exposed_strategy",
                        program.structural_key,
                        program.structural_key,
                        True,
                        tuple(0 for _ in training_pairs),
                    )
                )
                try:
                    predictions = tuple(program.evaluate(value) for value in test_inputs)
                except (IndexError, TypeError, ValueError):
                    continue
                solutions.append(("search:exposed_strategy", program.structural_key, predictions))

    remaining = budget.max_total_candidates - attempted
    if remaining > 0 and not solutions:
        broad_limit = min(budget.max_family_candidates, remaining)
        broad = search_broad(
            training_pairs=training_pairs,
            max_generated=broad_limit,
            max_seconds=budget.max_seconds_per_family,
        )
        used = min(broad.executed, remaining)
        attempted += used
        if broad.program is not None:
            trace.append(
                Attempt(
                    "search:broad",
                    broad.program.structural_key,
                    broad.program.structural_key,
                    True,
                    tuple(0 for _ in training_pairs),
                )
            )
            try:
                predictions = tuple(broad.program.evaluate(value) for value in test_inputs)
            except (IndexError, KeyError, TypeError, ValueError):
                predictions = ()
            if predictions:
                solutions.append(
                    (
                        "search:broad",
                        broad.program.structural_key,
                        predictions,
                    )
                )

    remaining = budget.max_total_candidates - attempted
    if remaining > 0 and not solutions:
        family_limit = min(budget.max_family_candidates, max(1, remaining // 3))
        portfolio = predict_automatic_portfolio(
            training_pairs=training_pairs,
            test_inputs=test_inputs,
            family_budget=SearchBudget(
                family_limit,
                family_limit,
                family_limit,
                family_limit,
                budget.max_seconds_per_family,
            ),
        )
        used = min(portfolio.search.executed, remaining)
        attempted += used
        for family in portfolio.search.families:
            best = min(
                family.outcome.results,
                key=lambda result: (result.total_mismatches, result.description_length, result.structural_key),
                default=None,
            )
            if best is not None:
                trace.append(
                    Attempt(
                        f"search:{family.family}",
                        best.candidate_identity,
                        best.structural_key,
                        best.exact,
                        best.mismatches_by_pair,
                    )
                )
        if (
            portfolio.predictions
            and portfolio.search.selected is not None
            and _preserves_stable_prediction_invariants(
                training_pairs, test_inputs, portfolio.predictions
            )
        ):
            solutions.append(
                (
                    f"search:{portfolio.search.selected_family}",
                    portfolio.search.selected.candidate_identity,
                    portfolio.predictions,
                )
            )

    distinct = {predictions for _, _, predictions in solutions}
    if len(distinct) == 1:
        source, identity, predictions = min(solutions, key=lambda item: (item[0], item[1]))
        if _require_stability and len(training_pairs) > 1:
            stable = True
            for held_out, pair in enumerate(training_pairs):
                reduced = training_pairs[:held_out] + training_pairs[held_out + 1 :]
                expected = _grid(pair[1])
                if source == "search:exposed_strategy":
                    stable = any(
                        program.structural_key == identity
                        and program.evaluate(pair[0]) == expected
                        for program in search_exposed_strategy(reduced)
                    )
                else:
                    fold = solve_episode(
                        training_pairs=reduced,
                        test_inputs=(pair[0],),
                        candidate_records=candidate_records,
                        budget=budget,
                        _require_stability=False,
                        _experimental_gap_strategies=_experimental_gap_strategies,
                    )
                    stable = (
                        fold.status is EpisodeStatus.SOLVED
                        and fold.predictions == (((expected,)),)
                    )
                if not stable:
                    break
            if not stable:
                fallback = FallbackRequest(
                    disposition="TRAINING_EXACT_UNSTABLE",
                    input_sha256=_identity(training_pairs, test_inputs),
                    training_pairs=tuple((_grid(source_grid), _grid(target)) for source_grid, target in training_pairs),
                    test_inputs=tuple(_grid(value) for value in test_inputs),
                    scene_facts=_scene_facts(training_pairs, test_inputs),
                    attempted_candidates=attempted,
                    search_trace=tuple(trace),
                    constraints=(
                        "proposal must be expressible in the governed vocabulary",
                        "proposal must reproduce every training output exactly",
                        "proposal must pass leave-one-training-pair-out stability",
                        "proposal is untrusted and must not be executed directly",
                        "no test-output knowledge is available",
                    ),
                )
                return EpisodeOutcome(
                    EpisodeStatus.FALLBACK_REQUIRED,
                    (),
                    None,
                    None,
                    attempted,
                    tuple(trace),
                    fallback,
                )
        return EpisodeOutcome(EpisodeStatus.SOLVED, (predictions,), identity, source, attempted, tuple(trace), None)
    disposition = "AMBIGUOUS_VERIFIED_PROGRAMS" if distinct else "DETERMINISTIC_SEARCH_EXHAUSTED"
    fallback = FallbackRequest(
        disposition=disposition,
        input_sha256=_identity(training_pairs, test_inputs),
        training_pairs=tuple((_grid(source), _grid(target)) for source, target in training_pairs),
        test_inputs=tuple(_grid(value) for value in test_inputs),
        scene_facts=_scene_facts(training_pairs, test_inputs),
        attempted_candidates=attempted,
        search_trace=tuple(trace),
        constraints=(
            "proposal must be expressible in the governed vocabulary",
            "proposal must reproduce every training output exactly",
            "proposal is untrusted and must not be executed directly",
            "no test-output knowledge is available",
        ),
    )
    if distinct:
        return EpisodeOutcome(
            EpisodeStatus.AMBIGUOUS,
            tuple(sorted(distinct)),
            None,
            None,
            attempted,
            tuple(trace),
            fallback,
        )
    return EpisodeOutcome(EpisodeStatus.FALLBACK_REQUIRED, (), None, None, attempted, tuple(trace), fallback)
