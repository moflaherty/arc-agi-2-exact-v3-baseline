"""One-run governed segment-to-orthogonal-target validation for Issue #1477."""

from __future__ import annotations

import json
from pathlib import Path
import time
from typing import Any

from arc_skill_engine._internal.segment_to_orthogonal_target_v0 import (
    ComponentPartition,
    ComponentSelector,
    SegmentPaintColorPolicy,
    TargetSelector,
    segment_to_orthogonal_target,
)
from research import issue_1472_direct_analysis as strict_broker
from research.issue_1477_common import (
    Authority,
    Grid,
    Point,
    background_token,
    canonical,
    evidence_index,
    exact_color,
    exact_grid,
    governed_head,
    integer_tokens,
    load_json,
    mask,
    mismatch,
    raw_components,
    sha256_bytes,
    write_json,
)


ISSUE = 1477
OWNER = "moflaherty"
SELECTION_COMMENT_ID = 5302423168
SELECTION = (
    "AUTHORIZE ISSUE 1477 FOUR-HOUR GOAL-MODE UNIT-VERIFIED VOCABULARY "
    "PUBLICATION AND TWO-STRATEGY RECOVERY TRANCHE — OPTION_1"
)
BASELINE = "d8b89bc5850a41f135a214f0ee98a83445586e8c"
PREDECESSOR_SCIENTIFIC_INDEX = (
    "a7c9f3abda3841aef151b068fc556ea6a9605601a865664f78903ebae0d26c24"
)
PREDECESSOR_PUBLICATION_INDEX = (
    "91e1035f9e4ed4c037c7287e70b5a0fb8989d8e545e3113313def9c1e5743b27"
)
TASKS = (
    "corpus/ExtendToBoundary/ExtendToBoundary4.json",
    "corpus/ExtendToBoundary/ExtendToBoundary7.json",
)
ENGINE = Path(__file__).resolve().parents[1]
PREDECESSOR = ENGINE / "research/artifacts/issue-1472-direct-analysis-v1"
TARGET = ENGINE / "research/artifacts/issue-1477-segment-to-target-v1"


def terminal_lifecycle(all_exact: bool) -> str:
    """Withhold unit verification whenever governed training validation fails."""

    return "UNIT_VERIFIED" if all_exact else "IMPLEMENTED"


def _line_axis(points: frozenset[Point]) -> str | None:
    if len(points) < 2:
        return None
    rows = {row for row, _ in points}
    columns = {column for _, column in points}
    if len(rows) == 1:
        row = next(iter(rows))
        expected = {(row, column) for column in range(min(columns), max(columns) + 1)}
        return "horizontal" if set(points) == expected else None
    if len(columns) == 1:
        column = next(iter(columns))
        expected = {(row, column) for row in range(min(rows), max(rows) + 1)}
        return "vertical" if set(points) == expected else None
    return None


def _valid_source(source: frozenset[Point], target: frozenset[Point]) -> bool:
    target_axis = _line_axis(target)
    source_axis = "singleton" if len(source) == 1 else _line_axis(source)
    if target_axis is None or source_axis is None:
        return False
    source_rows = {row for row, _ in source}
    source_columns = {column for _, column in source}
    target_rows = {row for row, _ in target}
    target_columns = {column for _, column in target}
    if target_axis == "horizontal":
        return (
            source_axis in {"vertical", "singleton"}
            and len(source_columns) == 1
            and next(iter(source_columns)) in target_columns
            and (
                max(source_rows) + 1 < next(iter(target_rows))
                or min(source_rows) - 1 > next(iter(target_rows))
            )
        )
    return (
        source_axis in {"horizontal", "singleton"}
        and len(source_rows) == 1
        and next(iter(source_rows)) in target_rows
        and (
            max(source_columns) + 1 < next(iter(target_columns))
            or min(source_columns) - 1 > next(iter(target_columns))
        )
    )


def relational_roles(
    components: tuple[tuple[frozenset[Point], int], ...],
) -> tuple[int, tuple[int, ...]]:
    candidates = [
        target_index
        for target_index, (target, _) in enumerate(components)
        if _line_axis(target) is not None
        and all(
            _valid_source(source, target)
            for index, (source, _) in enumerate(components)
            if index != target_index
        )
    ]
    if len(candidates) != 1:
        raise ValueError("relational target role must be unique")
    target_index = candidates[0]
    sources = tuple(index for index in range(len(components)) if index != target_index)
    if not sources:
        raise ValueError("relational source selection cannot be empty")
    return target_index, sources


def execute_pair(task: str, pair_index: int, source: Grid) -> tuple[Grid, dict[str, Any]]:
    background = background_token(source)
    components = raw_components(source, background)
    target_index, source_indices = relational_roles(components)
    exact = exact_grid(source, "segment", task, pair_index)
    masks = tuple(
        mask(exact, points, (task, pair_index, "component", index))
        for index, (points, _) in enumerate(components)
    )
    result = segment_to_orthogonal_target(
        exact,
        ComponentPartition(masks),
        ComponentSelector(tuple(masks[index] for index in source_indices)),
        TargetSelector(masks[target_index]),
        exact_color(exact, background),
        SegmentPaintColorPolicy.SOURCE_COMPONENT_COLOR,
        Authority("segment", task, pair_index),
    )
    return integer_tokens(result), {
        "background_token": background,
        "component_count": len(components),
        "source_count": len(source_indices),
        "target_component_index": target_index,
    }


def verify_predecessor() -> dict[str, dict[str, Any]]:
    strict_broker.verify_index(
        PREDECESSOR,
        "evidence-index.json",
        PREDECESSOR_SCIENTIFIC_INDEX,
    )
    strict_broker.verify_index(
        PREDECESSOR,
        "publication-evidence-index.json",
        PREDECESSOR_PUBLICATION_INDEX,
    )
    custody = load_json(PREDECESSOR / "training-custody.json")
    expected = {row["path"]: row for row in custody["rows"]}
    if any(task not in expected for task in TASKS):
        raise RuntimeError("ISSUE_1477_SEGMENT_ALLOWLIST")
    return expected


def run_once() -> dict[str, Any]:
    if TARGET.exists():
        raise RuntimeError("ISSUE_1477_SEGMENT_SCIENTIFIC_RUN_ALREADY_CONSUMED")
    expected = verify_predecessor()
    harness_commit = governed_head(ENGINE)
    TARGET.mkdir(parents=True)
    started = time.monotonic()
    write_json(
        TARGET,
        "run-attempt.json",
        {
            "issue": ISSUE,
            "lane": "SEGMENT_TO_ORTHOGONAL_TARGET.V0",
            "scientific_runs": 1,
            "scientific_retries": 0,
            "selection_comment_id": SELECTION_COMMENT_ID,
            "scientific_harness_commit": harness_commit,
            "tasks": list(TASKS),
        },
    )
    custody_rows = []
    validation_rows = []
    all_exact = True
    for task in TASKS:
        pairs, prefix = strict_broker.bounded_training_read(
            strict_broker.source_path(task),
            expected[task],
        )
        custody_rows.append(
            {
                "path": task,
                "training_pair_count": len(pairs),
                "training_prefix_bytes_read": len(prefix),
                "training_prefix_sha256": sha256_bytes(prefix),
                "test_suffix_bytes_unread": expected[task]["test_suffix_bytes_unread"],
            }
        )
        for pair_index, pair in enumerate(pairs):
            try:
                actual, metadata = execute_pair(task, pair_index, pair["input"])
                error = None
            except Exception as exc:
                actual = None
                metadata = {}
                error = {"type": type(exc).__name__, "message": str(exc)}
            exact = actual == pair["output"]
            all_exact = all_exact and exact
            validation_rows.append(
                {
                    "task": task,
                    "pair": pair_index,
                    "input_sha256": sha256_bytes(canonical(pair["input"])),
                    "expected_sha256": sha256_bytes(canonical(pair["output"])),
                    "actual_sha256": (
                        sha256_bytes(canonical(actual)) if actual is not None else None
                    ),
                    "exact": exact,
                    "error": error,
                    "mismatch": (
                        mismatch(pair["output"], actual) if actual is not None and not exact else None
                    ),
                    **metadata,
                }
            )

    terminal_token = "COMPLETE" if all_exact else "FAILED_WITH_EVIDENCE"
    write_json(
        TARGET,
        "authority-authentication.json",
        {
            "issue": ISSUE,
            "owner": OWNER,
            "selection": SELECTION,
            "selection_comment_id": SELECTION_COMMENT_ID,
            "governed_main": BASELINE,
            "predecessor_scientific_index": PREDECESSOR_SCIENTIFIC_INDEX,
            "predecessor_publication_index": PREDECESSOR_PUBLICATION_INDEX,
        },
    )
    write_json(
        TARGET,
        "program-record.json",
        {
            "namespaced_id": "ARC.STRATEGY.SEGMENT_TO_ORTHOGONAL_TARGET.V0",
            "partition": "all maximal four-connected monochromatic foreground components",
            "target_selector": "unique straight component for which every other component is one valid orthogonal source",
            "source_selector": "all remaining components",
            "paint_color_policy": "SOURCE_COMPONENT_COLOR",
            "fixed_coordinates": 0,
            "task_dispatch": 0,
        },
    )
    write_json(TARGET, "training-validation.json", {"all_exact": all_exact, "rows": validation_rows})
    write_json(
        TARGET,
        "training-custody.json",
        {
            "rows": custody_rows,
            "training_prefix_opens": len(custody_rows),
            "training_prefix_open_ceiling": 2,
            "training_prefix_reopens": 0,
            "scientific_runs": 1,
            "scientific_retries": 0,
            "test_input_accesses": 0,
            "test_output_accesses": 0,
            "test_suffix_bytes_read": 0,
            "protected_task_accesses": 0,
        },
    )
    write_json(
        TARGET,
        "terminal-summary.json",
        {
            "terminal_token": terminal_token,
            "lane_disposition": "TRAINING_EXACT" if all_exact else "TRAINING_MISMATCH",
            "all_training_pairs_exact": all_exact,
            "training_pairs": len(validation_rows),
            "training_prefix_opens": len(custody_rows),
            "scientific_runs": 1,
            "scientific_retries": 0,
            "terminal_lifecycle": terminal_lifecycle(all_exact),
            "elapsed_seconds": round(time.monotonic() - started, 6),
        },
    )
    write_json(
        TARGET,
        "zero-effects.json",
        {
            "admissions": 0,
            "corpus_insertions": 0,
            "external_hosted_model_calls": 0,
            "frozen_issue_1470_lane_inspections": 0,
            "frozen_issue_1470_lane_mutations": 0,
            "new_primitives": 0,
            "paper_claims": 0,
            "public_api_changes": 0,
            "runtime_answer_emissions": 0,
            "solver_integrations": 0,
            "split_changes": 0,
            "test_input_accesses": 0,
            "test_output_accesses": 0,
        },
    )
    write_json(TARGET, "evidence-index.json", evidence_index(TARGET, frozenset({"evidence-index.json"})))
    return load_json(TARGET / "terminal-summary.json")


if __name__ == "__main__":
    print(json.dumps(run_once(), sort_keys=True))
