"""Deterministic count-bounded candidate engine for Issue #1508 OPTION_1.

This is a private research harness.  It composes only executable bindings that
already exist on the governed baseline and the three already-merged
UNIT_VERIFIED strategy adapters.  It never receives an expected test output.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from itertools import product
import json
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator

from arc_skill_engine._internal.bounded_search_v1 import TrainingPair
from arc_skill_engine._internal.broad_search_v1.search import (
    BroadProgram,
    _canvas_programs,
    _component_programs,
    _extract,
    _geometry,
    _infer_mapping,
    _panel_programs,
    _resize,
    _rule_programs,
    _sources,
)
from arc_skill_engine._internal.candidate_corpus_v01 import decode_program
from arc_skill_engine._internal.candidate_corpus_v02 import decode_program as decode_program_v02
from arc_skill_engine._internal.candidate_corpus_v03 import decode_program as decode_program_v03
from arc_skill_engine._internal.candidate_corpus_v04 import decode_program as decode_program_v04
from arc_skill_engine._internal.candidate_corpus_v05 import decode_program as decode_program_v05
from arc_skill_engine._internal.candidate_corpus_v06 import decode_program as decode_program_v06
from arc_skill_engine._internal.candidate_corpus_v07 import decode_program as decode_program_v07
from arc_skill_engine._internal.component_relation_v1 import search as component_search
from arc_skill_engine._internal.exposed_strategy_v1 import search as exposed_search
from arc_skill_engine._internal.geometric_completion_v1 import search as geometric_search
from arc_skill_engine._internal.grid_search_v1.expressions import evaluate as evaluate_grid
from arc_skill_engine._internal.grid_search_v1.portfolio import (
    _grid as grid_value,
    _proposals as grid_proposals,
)
from arc_skill_engine._internal.lane1_subcluster_v1 import search as relational_search
from arc_skill_engine._internal.local_rewrite_v1 import search as local_search
from arc_skill_engine._internal.mass_rearrangement_v1 import search as mass_search
from arc_skill_engine._internal.scene_search_v1.portfolio import (
    _grid as scene_value,
    _programs as scene_programs,
)
from arc_skill_engine._internal.scene_search_v1.strategies import evaluate_scene_program
from arc_skill_engine._internal.sparse_edit_v1 import search as sparse_search
from arc_skill_engine._internal.strategy_search_v1.portfolio import (
    _grid as strategy_value,
    _programs as strategy_programs,
)
from arc_skill_engine._internal.strategy_search_v1.strategies import evaluate_strategy
from arc_skill_engine._internal.subgrid_extraction_v1 import search as subgrid_search
from arc_skill_engine._internal.topology_render_v1 import search as topology_search
from research.issue_1485_worker import adapters


ENGINE_SCHEMA = "arc-skill-engine.issue-1508-count-engine.v1"
TRACE_SCHEMA = "arc-skill-engine.issue-1508-candidate-trace.v1"
Grid = tuple[tuple[int, ...], ...]
Pair = tuple[list[list[int]], list[list[int]]]
Executor = Callable[[list[list[int]], int], Grid]

SOURCE_ORDER = {
    "corpus:v0.7": 0,
    "search:relational": 1,
    "search:sparse_edit": 2,
    "search:subgrid_extraction": 3,
    "search:topology_render": 4,
    "search:geometric_completion": 5,
    "search:component_relation": 6,
    "search:mass_rearrangement": 7,
    "search:local_rewrite": 8,
    "search:exposed_strategy": 9,
    "strategy:component_fill_state_inversion_v0": 10,
    "strategy:segment_to_orthogonal_target_v0": 11,
    "strategy:occupancy_stopped_anchor_ray_v0": 12,
    "search:broad": 13,
    "search:grid": 14,
    "search:scene": 15,
    "search:strategy": 16,
}

STRATEGY_BINDINGS = {
    "ARC.STRATEGY.COMPONENT_FILL_STATE_INVERSION.V0": (
        "strategy:component_fill_state_inversion_v0"
    ),
    "ARC.STRATEGY.SEGMENT_TO_ORTHOGONAL_TARGET.V0": (
        "strategy:segment_to_orthogonal_target_v0"
    ),
    "ARC.STRATEGY.OCCUPANCY_STOPPED_ANCHOR_RAY.V0": (
        "strategy:occupancy_stopped_anchor_ray_v0"
    ),
}

EXPECTED_ADAPTER_COUNTS = {
    "ARC.STRATEGY.COMPONENT_FILL_STATE_INVERSION.V0": 4,
    "ARC.STRATEGY.SEGMENT_TO_ORTHOGONAL_TARGET.V0": 1,
    "ARC.STRATEGY.OCCUPANCY_STOPPED_ANCHOR_RAY.V0": 1020,
}

CANDIDATE_ERRORS = (AssertionError, IndexError, KeyError, RuntimeError, TypeError, ValueError)


def canonical(value: object) -> bytes:
    """Return canonical newline-terminated UTF-8 JSON bytes."""

    return (
        json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode("utf-8")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def grid(value: object) -> Grid:
    if type(value) not in (list, tuple) or not value:
        raise TypeError("grid must be a non-empty exact list or tuple")
    result = tuple(tuple(row) for row in value)
    if not result[0] or any(len(row) != len(result[0]) for row in result):
        raise ValueError("grid must be rectangular")
    if any(type(cell) is not int or not 0 <= cell <= 9 for row in result for cell in row):
        raise ValueError("grid cells must be exact ARC colors")
    return result


def mismatch(actual: Grid, expected: Grid) -> int:
    if len(actual) != len(expected) or any(
        len(left) != len(right) for left, right in zip(actual, expected)
    ):
        return max(sum(map(len, actual)), sum(map(len, expected)), 1)
    return sum(
        left != right
        for actual_row, expected_row in zip(actual, expected, strict=True)
        for left, right in zip(actual_row, expected_row, strict=True)
    )


@dataclass(frozen=True, slots=True)
class CountBudget:
    """The only result-affecting limits in one task episode."""

    max_candidates: int = 2_048
    max_expansions: int = 4_096
    max_depth: int = 2
    max_execution_steps: int = 8_192
    max_family_candidates: int = 256

    def __post_init__(self) -> None:
        values = (
            self.max_candidates,
            self.max_expansions,
            self.max_depth,
            self.max_execution_steps,
            self.max_family_candidates,
        )
        if any(type(value) is not int or value <= 0 for value in values):
            raise ValueError("all count budgets must be positive exact integers")
        if self.max_depth > 2:
            raise ValueError("Issue #1508 precommit permits depth at most two")

    @property
    def record(self) -> dict[str, int]:
        return {
            "candidate_ceiling": self.max_candidates,
            "depth_ceiling": self.max_depth,
            "execution_step_ceiling": self.max_execution_steps,
            "expansion_ceiling": self.max_expansions,
            "family_candidate_ceiling": self.max_family_candidates,
        }


@dataclass(frozen=True, slots=True)
class Candidate:
    identity: str
    binding: str
    structural_key: str
    description_length: int
    depth: int
    executor: Executor
    aliases: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class BaselinePreference:
    selected_identity: str | None = None
    selected_source: str | None = None
    structural_key: str | None = None


def _candidate(
    *,
    binding: str,
    structural_key: str,
    description_length: int,
    executor: Executor,
    depth: int = 1,
    aliases: tuple[str, ...] = (),
) -> Candidate:
    subject = {
        "binding": binding,
        "depth": depth,
        "structural_key": structural_key,
    }
    return Candidate(
        identity="candidate:sha256:" + sha256_bytes(canonical(subject)),
        binding=binding,
        structural_key=structural_key,
        description_length=description_length,
        depth=depth,
        executor=executor,
        aliases=tuple(dict.fromkeys((structural_key, *aliases))),
    )


def _decode_record(record: object) -> object:
    schema = record.release_schema
    decoders = {
        "arc-skill-engine.candidate-corpus-release.v0.1": decode_program,
        "arc-skill-engine.candidate-corpus-release.v0.2": decode_program_v02,
        "arc-skill-engine.candidate-corpus-release.v0.3": decode_program_v03,
        "arc-skill-engine.candidate-corpus-release.v0.4": decode_program_v04,
        "arc-skill-engine.candidate-corpus-release.v0.5": decode_program_v05,
        "arc-skill-engine.candidate-corpus-release.v0.6": decode_program_v06,
        "arc-skill-engine.candidate-corpus-release.v0.7": decode_program_v07,
    }
    return decoders[schema](record.encoding)


def corpus_candidates(release: Path) -> tuple[Candidate, ...]:
    from arc_skill_engine._internal.solver_episode_v1.episode import (  # noqa: PLC0415
        _evaluate,
        load_development_candidates,
    )

    records = load_development_candidates(release)
    result = []
    for record in records:
        program = _decode_record(record)

        def execute(value: list[list[int]], _pair: int, *, bound=program, family=record.family) -> Grid:
            return grid(_evaluate(bound, family, value))

        result.append(
            _candidate(
                binding="corpus:v0.7",
                structural_key=record.structural_key,
                description_length=len(canonical(record.encoding)),
                executor=execute,
                aliases=(record.record_id,),
            )
        )
    return tuple(result)


def exact_family_candidates(training_pairs: tuple[Pair, ...]) -> Iterator[Candidate]:
    families: tuple[tuple[str, Callable[[tuple[Pair, ...]], Iterable[object]]], ...] = (
        ("search:relational", relational_search),
        ("search:sparse_edit", sparse_search),
        ("search:subgrid_extraction", subgrid_search),
        ("search:topology_render", topology_search),
        ("search:geometric_completion", geometric_search),
        ("search:component_relation", component_search),
        ("search:mass_rearrangement", mass_search),
        ("search:local_rewrite", local_search),
        ("search:exposed_strategy", exposed_search),
    )
    for binding, source in families:
        for program in source(training_pairs):
            key = program.structural_key

            def execute(value: list[list[int]], _pair: int, *, bound=program) -> Grid:
                return grid(bound.evaluate(value))

            yield _candidate(
                binding=binding,
                structural_key=key,
                description_length=len(key.encode("utf-8")),
                executor=execute,
            )


def strategy_adapter_candidates() -> tuple[Candidate, ...]:
    rows = adapters()
    counts: dict[str, int] = {}
    result = []
    for adapter in rows:
        counts[adapter.strategy_id] = counts.get(adapter.strategy_id, 0) + 1
        binding = STRATEGY_BINDINGS[adapter.strategy_id]

        def execute(
            value: list[list[int]], pair_index: int, *, bound=adapter
        ) -> Grid:
            return grid(bound.executor(value, "redacted", pair_index, 0, bound.program))

        result.append(
            _candidate(
                binding=binding,
                structural_key=adapter.identity,
                description_length=adapter.description_length,
                executor=execute,
                aliases=(adapter.strategy_id, adapter.identity),
            )
        )
    if counts != EXPECTED_ADAPTER_COUNTS or len(result) != 1_025:
        raise RuntimeError("eligible adapter inventory drift")
    return tuple(result)


def portfolio_candidates(training_pairs: tuple[Pair, ...]) -> Iterator[Candidate]:
    typed_grid = tuple(TrainingPair(grid_value(left), grid_value(right)) for left, right in training_pairs)
    for proposal in grid_proposals(typed_grid, 2):
        program = proposal.program

        def execute(value: list[list[int]], _pair: int, *, bound=program) -> Grid:
            return grid(evaluate_grid(bound, grid_value(value)))

        yield _candidate(
            binding="search:grid",
            structural_key=proposal.structural_key,
            description_length=proposal.description_length,
            executor=execute,
            depth=min(proposal.description_length, 2),
        )

    typed_scene = tuple(
        TrainingPair(scene_value(left), scene_value(right)) for left, right in training_pairs
    )
    for program in scene_programs(typed_scene):

        def execute(value: list[list[int]], _pair: int, *, bound=program) -> Grid:
            return grid(evaluate_scene_program(bound, scene_value(value)))

        yield _candidate(
            binding="search:scene",
            structural_key=program.structural_key,
            description_length=program.description_length,
            executor=execute,
        )

    typed_strategy = tuple(
        TrainingPair(strategy_value(left), strategy_value(right))
        for left, right in training_pairs
    )
    for program in strategy_programs(typed_strategy):

        def execute(value: list[list[int]], _pair: int, *, bound=program) -> Grid:
            return grid(evaluate_strategy(bound, strategy_value(value)))

        yield _candidate(
            binding="search:strategy",
            structural_key=program.structural_key,
            description_length=program.description_length,
            executor=execute,
        )


def broad_candidates(training_pairs: tuple[Pair, ...], ceiling: int) -> tuple[Candidate, ...]:
    """Materialize the governed broad grammar using a generated-count ceiling only."""

    inputs = tuple(grid(source) for source, _ in training_pairs)
    targets = tuple(grid(target) for _, target in training_pairs)
    geometries = (
        "identity",
        "rotate90",
        "rotate180",
        "rotate270",
        "reflect_rows",
        "reflect_columns",
        "transpose",
        "anti_transpose",
    )
    programs: list[object] = []
    generated = 0
    for group in (
        _rule_programs(inputs, targets),
        _panel_programs(inputs, targets),
        _component_programs(inputs, targets),
        _canvas_programs(inputs, targets),
    ):
        for program in group:
            if generated >= ceiling:
                break
            generated += 1
            programs.append(program)
        if generated >= ceiling:
            break
    seen: set[tuple[Grid, ...]] = set()
    if generated < ceiling:
        for source, geometry in product(_sources(inputs), geometries):
            if generated >= ceiling:
                break
            generated += 1
            try:
                transformed = tuple(_geometry(_extract(value, source), geometry) for value in inputs)
            except (TypeError, ValueError):
                continue
            resize_specs = [("none", 1, 1)]
            factors = []
            for value, target in zip(transformed, targets, strict=True):
                if len(target) % len(value) or len(target[0]) % len(value[0]):
                    factors = []
                    break
                factors.append((len(target) // len(value), len(target[0]) // len(value[0])))
            if factors and len(set(factors)) == 1 and factors[0] != (1, 1):
                row_factor, column_factor = factors[0]
                resize_specs.extend(
                    (("scale", row_factor, column_factor), ("tile", row_factor, column_factor))
                )
                if (row_factor, column_factor) == (1, 2):
                    resize_specs.extend(
                        (
                            ("concat_h_reflect", 1, 2),
                            ("concat_h_reflect_first", 1, 2),
                            ("concat_h_repeat", 1, 2),
                        )
                    )
                if (row_factor, column_factor) == (2, 1):
                    resize_specs.extend(
                        (
                            ("concat_v_reflect", 2, 1),
                            ("concat_v_reflect_first", 2, 1),
                            ("concat_v_repeat", 2, 1),
                        )
                    )
            for resize, row_factor, column_factor in resize_specs:
                if generated >= ceiling:
                    break
                generated += 1
                try:
                    values = tuple(
                        _resize(value, resize, row_factor, column_factor)
                        for value in transformed
                    )
                except (TypeError, ValueError):
                    continue
                if values in seen:
                    continue
                seen.add(values)
                mapping = _infer_mapping(values, targets)
                if mapping is None:
                    continue
                program = BroadProgram(
                    source, geometry, resize, row_factor, column_factor, mapping
                )
                try:
                    if all(
                        program.evaluate(source_grid) == target
                        for source_grid, target in zip(inputs, targets, strict=True)
                    ):
                        programs.append(program)
                except (IndexError, KeyError, TypeError, ValueError):
                    continue
    result = []
    for program in sorted(
        programs, key=lambda value: (value.description_length, value.structural_key)
    ):

        def execute(value: list[list[int]], _pair: int, *, bound=program) -> Grid:
            return grid(bound.evaluate(value))

        result.append(
            _candidate(
                binding="search:broad",
                structural_key=program.structural_key,
                description_length=program.description_length,
                executor=execute,
            )
        )
    return tuple(result)


def _matches_preference(candidate: Candidate, preference: BaselinePreference) -> bool:
    identities = {candidate.identity, candidate.structural_key, *candidate.aliases}
    return bool(
        (preference.selected_identity and preference.selected_identity in identities)
        or (preference.structural_key and preference.structural_key in identities)
    ) and (
        preference.selected_source is None
        or preference.selected_source == candidate.binding
        or preference.selected_source.removeprefix("search:")
        == candidate.binding.removeprefix("search:")
    )


def _candidate_stream(
    training_pairs: tuple[Pair, ...], release: Path, budget: CountBudget
) -> Iterator[Candidate]:
    yield from corpus_candidates(release)
    yield from exact_family_candidates(training_pairs)
    yield from strategy_adapter_candidates()
    yield from broad_candidates(training_pairs, budget.max_family_candidates)
    yield from portfolio_candidates(training_pairs)


def solve_task(
    *,
    task_id: str,
    training_pairs: tuple[Pair, ...],
    test_inputs: tuple[list[list[int]], ...],
    release: Path,
    budget: CountBudget = CountBudget(),
    baseline_preference: BaselinePreference = BaselinePreference(),
) -> dict[str, Any]:
    """Trace, rank, and predict without receiving expected test outputs."""

    if not task_id or not training_pairs or not test_inputs:
        raise ValueError("task id, training pairs, and test inputs are required")
    expected = tuple(grid(right) for _, right in training_pairs)
    trace: list[dict[str, Any]] = []
    ranked: list[tuple[tuple[Any, ...], Candidate, int]] = []
    identities: set[str] = set()
    steps = 0
    expansions = 0
    terminal = "CANDIDATE_DOMAIN_EXHAUSTED"
    family_counts: dict[str, int] = {}
    for generation_order, candidate in enumerate(
        _candidate_stream(training_pairs, release, budget), start=1
    ):
        expansions += 1
        if expansions > budget.max_expansions:
            terminal = "EXPANSION_CEILING"
            break
        if len(trace) >= budget.max_candidates:
            terminal = "CANDIDATE_CEILING"
            break
        count = family_counts.get(candidate.binding, 0)
        if count >= budget.max_family_candidates and candidate.binding not in {
            "corpus:v0.7",
            *STRATEGY_BINDINGS.values(),
        }:
            trace.append(
                {
                    "binding": candidate.binding,
                    "candidate_identity": candidate.identity,
                    "depth": candidate.depth,
                    "generation_order": generation_order,
                    "mismatches_by_pair": [],
                    "reason": "FAMILY_CANDIDATE_CEILING",
                    "selected_rank": None,
                    "step_count": 0,
                }
            )
            continue
        family_counts[candidate.binding] = count + 1
        if candidate.depth > budget.max_depth:
            trace.append(
                {
                    "binding": candidate.binding,
                    "candidate_identity": candidate.identity,
                    "depth": candidate.depth,
                    "generation_order": generation_order,
                    "mismatches_by_pair": [],
                    "reason": "DEPTH_CEILING",
                    "selected_rank": None,
                    "step_count": 0,
                }
            )
            continue
        if candidate.identity in identities:
            trace.append(
                {
                    "binding": candidate.binding,
                    "candidate_identity": candidate.identity,
                    "depth": candidate.depth,
                    "generation_order": generation_order,
                    "mismatches_by_pair": [],
                    "reason": "DUPLICATE_IDENTITY",
                    "selected_rank": None,
                    "step_count": 0,
                }
            )
            continue
        identities.add(candidate.identity)
        mismatches = []
        reason = "TRAINING_EXACT"
        candidate_steps = 0
        try:
            for pair_index, ((source, _), target) in enumerate(
                zip(training_pairs, expected, strict=True)
            ):
                if steps >= budget.max_execution_steps:
                    terminal = "EXECUTION_STEP_CEILING"
                    break
                steps += 1
                candidate_steps += 1
                actual = candidate.executor(source, pair_index)
                mismatches.append(mismatch(actual, target))
            if len(mismatches) != len(training_pairs):
                reason = "EXECUTION_STEP_CEILING"
            elif any(mismatches):
                reason = "TRAINING_MISMATCH"
        except CANDIDATE_ERRORS as error:
            reason = "CANDIDATE_EXECUTION_ERROR:" + type(error).__name__
        row = {
            "binding": candidate.binding,
            "candidate_identity": candidate.identity,
            "depth": candidate.depth,
            "generation_order": generation_order,
            "mismatches_by_pair": mismatches,
            "reason": reason,
            "selected_rank": None,
            "step_count": candidate_steps,
        }
        trace.append(row)
        if len(mismatches) == len(training_pairs):
            exact_pairs = sum(value == 0 for value in mismatches)
            exact = exact_pairs == len(training_pairs)
            preference_rank = 0 if _matches_preference(candidate, baseline_preference) else 1
            rank = (
                0 if exact else 1,
                preference_rank,
                -exact_pairs,
                sum(mismatches),
                candidate.description_length,
                SOURCE_ORDER[candidate.binding],
                candidate.identity,
            )
            ranked.append((rank, candidate, len(trace) - 1))
        if terminal == "EXECUTION_STEP_CEILING":
            break

    ranked.sort(key=lambda item: item[0])
    attempts = []
    output_identities: set[str] = set()
    for selected_rank, (_, candidate, trace_index) in enumerate(ranked, start=1):
        trace[trace_index]["selected_rank"] = selected_rank
        try:
            predictions = tuple(
                candidate.executor(source, len(training_pairs) + test_index)
                for test_index, source in enumerate(test_inputs)
            )
        except CANDIDATE_ERRORS as error:
            trace[trace_index]["reason"] = "TEST_EXECUTION_ERROR:" + type(error).__name__
            continue
        output_identity = sha256_bytes(canonical(predictions))
        if output_identity in output_identities:
            if trace[trace_index]["reason"] == "TRAINING_EXACT":
                trace[trace_index]["reason"] = "DUPLICATE_TEST_OUTPUT"
            continue
        output_identities.add(output_identity)
        attempts.append(
            {
                "binding": candidate.binding,
                "candidate_identity": candidate.identity,
                "output_sha256": output_identity,
                "predictions": predictions,
                "selected_rank": selected_rank,
                "training_exact": not any(trace[trace_index]["mismatches_by_pair"]),
            }
        )
        if len(attempts) == 2:
            break
    return {
        "attempts": attempts,
        "budget": budget.record,
        "candidate_count": len(trace),
        "distinct_attempt_count": len(attempts),
        "engine_schema": ENGINE_SCHEMA,
        "expansion_count": expansions,
        "family_candidate_counts": dict(sorted(family_counts.items())),
        "infrastructure_error": None,
        "scientific_solved": bool(attempts and attempts[0]["training_exact"]),
        "step_count": steps,
        "task_id": task_id,
        "terminal": terminal,
        "trace": {
            "rows": trace,
            "schema": TRACE_SCHEMA,
        },
    }


def public_result(result: dict[str, Any]) -> dict[str, Any]:
    """Strip raw grids before a solver response crosses the broker boundary."""

    value = {key: item for key, item in result.items() if key != "trace"}
    value["attempts"] = [
        {key: item for key, item in attempt.items() if key != "predictions"}
        for attempt in result["attempts"]
    ]
    value["trace_sha256"] = sha256_bytes(canonical(result["trace"]))
    return value
