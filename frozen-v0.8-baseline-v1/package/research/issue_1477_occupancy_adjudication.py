"""One-run unchanged-proposal adjudication for occupancy-stopped anchor rays."""

from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import time
from typing import Any

from research import issue_1472_direct_analysis as strict_broker
from research.issue_1477_common import (
    Grid,
    Point,
    background_token,
    canonical,
    evidence_index,
    governed_head,
    load_json,
    mismatch,
    raw_components,
    sha256_bytes,
    write_json,
)


ISSUE = 1477
SELECTION_COMMENT_ID = 5302423168
BASELINE = "d8b89bc5850a41f135a214f0ee98a83445586e8c"
PREDECESSOR_SCIENTIFIC_INDEX = (
    "a7c9f3abda3841aef151b068fc556ea6a9605601a865664f78903ebae0d26c24"
)
PREDECESSOR_PUBLICATION_INDEX = (
    "91e1035f9e4ed4c037c7287e70b5a0fb8989d8e545e3113313def9c1e5743b27"
)
TASKS = (
    "corpus/ExtendToBoundary/ExtendToBoundary2.json",
    "corpus/ExtendToBoundary/ExtendToBoundary6.json",
)
PROGRAMS = {
    TASKS[0]: {
        "anchor_selector": "unique_singleton_component",
        "direction_policy": ((-1, 0), (1, 0)),
        "paint_color_policy": "ANCHOR_COMPONENT_COLOR",
    },
    TASKS[1]: {
        "anchor_selector": "all_singletons_of_unique_least_frequent_nonbackground_color",
        "direction_policy": ((-1, 1),),
        "paint_color_policy": "ANCHOR_COMPONENT_COLOR",
    },
}
ENGINE = Path(__file__).resolve().parents[1]
PREDECESSOR = ENGINE / "research/artifacts/issue-1472-direct-analysis-v1"
TARGET = ENGINE / "research/artifacts/issue-1477-occupancy-ray-adjudication-v1"


def select_anchors(
    rows: Grid,
    components: tuple[tuple[frozenset[Point], int], ...],
    policy: str,
) -> tuple[tuple[frozenset[Point], int], ...]:
    if policy == "unique_singleton_component":
        selected = tuple(component for component in components if len(component[0]) == 1)
        if len(selected) != 1:
            raise ValueError("unique singleton anchor selector is ambiguous")
        return selected
    if policy == "all_singletons_of_unique_least_frequent_nonbackground_color":
        background = background_token(rows)
        counts = Counter(cell for row in rows for cell in row if cell != background)
        minimum = min(counts.values())
        colors = [color for color, count in counts.items() if count == minimum]
        if len(colors) != 1:
            raise ValueError("least-frequent anchor color is ambiguous")
        selected = tuple(
            component
            for component in components
            if component[1] == colors[0] and len(component[0]) == 1
        )
        if not selected or sum(len(points) for points, _ in selected) != minimum:
            raise ValueError("least-frequent anchor color must consist only of singletons")
        return selected
    raise ValueError("unknown anchor selector policy")


def execute_proposed_surface(
    rows: Grid,
    anchors: tuple[tuple[frozenset[Point], int], ...],
    directions: tuple[Point, ...],
    background: int,
) -> Grid:
    if not anchors:
        raise ValueError("anchor selector cannot be empty")
    if not directions:
        raise ValueError("direction policy cannot be empty")
    if len(set(directions)) != len(directions):
        raise ValueError("direction policy cannot contain duplicates")
    if any(
        direction == (0, 0)
        or direction[0] not in {-1, 0, 1}
        or direction[1] not in {-1, 0, 1}
        for direction in directions
    ):
        raise ValueError("each ray direction must be one nonzero unit direction")
    height = len(rows)
    width = len(rows[0])
    occupied = {
        (row, column)
        for row, values in enumerate(rows)
        for column, value in enumerate(values)
        if value != background
    }
    planned: list[tuple[frozenset[Point], int]] = []
    claimed: set[Point] = set()
    for points, color in sorted(anchors, key=lambda component: min(component[0])):
        if len(points) != 1:
            raise ValueError("unchanged proposal requires an explicit singleton launch cell")
        launch = next(iter(points))
        if launch not in occupied or rows[launch[0]][launch[1]] != color:
            raise ValueError("anchor must be one original occupied monochromatic component")
        for delta_row, delta_column in directions:
            path: set[Point] = set()
            cursor = launch[0] + delta_row, launch[1] + delta_column
            while (
                0 <= cursor[0] < height
                and 0 <= cursor[1] < width
                and cursor not in occupied
            ):
                if rows[cursor[0]][cursor[1]] != background:
                    raise ValueError("ray may traverse only original background")
                path.add(cursor)
                cursor = cursor[0] + delta_row, cursor[1] + delta_column
            if not path:
                raise ValueError("zero-length ray is not permitted")
            if path & claimed:
                raise ValueError("independently planned ray paths conflict")
            claimed.update(path)
            planned.append((frozenset(path), color))

    output = [list(row) for row in rows]
    for path, color in planned:
        for row, column in path:
            output[row][column] = color
    if any(output[row][column] != rows[row][column] for row, column in occupied):
        raise ValueError("original occupied cells, including anchors, must remain unchanged")
    return output


def execute_program(task: str, rows: Grid) -> tuple[Grid, dict[str, Any]]:
    if task not in PROGRAMS:
        raise ValueError("task is outside the adjudication program allowlist")
    background = background_token(rows)
    components = raw_components(rows, background)
    program = PROGRAMS[task]
    anchors = select_anchors(rows, components, program["anchor_selector"])
    result = execute_proposed_surface(
        rows,
        anchors,
        program["direction_policy"],
        background,
    )
    return result, {
        "anchor_count": len(anchors),
        "anchor_selector": program["anchor_selector"],
        "directions": [list(direction) for direction in program["direction_policy"]],
        "background_token": background,
        "original_occupied_cells_preserved": all(
            result[row][column] == rows[row][column]
            for row, values in enumerate(rows)
            for column, value in enumerate(values)
            if value != background
        ),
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
        raise RuntimeError("ISSUE_1477_OCCUPANCY_ALLOWLIST")
    return expected


def proposal_revisions(passed: bool) -> dict[str, list[dict[str, Any]]]:
    """Return the deterministic proposal-revision artifact for either gate outcome."""

    if passed:
        return {"rows": []}
    return {
        "rows": [
            {
                "namespaced_id": "ARC.PROPOSAL.ANCHOR_TRANSFORM_BEFORE_RAY.V0",
                "definition": "Proposal-only explicit anchor transform before occupancy-stopped rendering.",
                "typed_inputs": ["Grid", "AnchorSelector", "AnchorTransform", "DirectionPolicy"],
                "typed_output": "Grid",
                "preconditions": ["a mismatch proves identity-preserving anchors insufficient"],
                "non_goals": ["no implicit erasure or latent submask selection"],
                "failure_behavior": "fail closed when transform ownership is ambiguous",
                "relation_to_existing_primitives": "not implemented; would require separate ontology review",
                "positive_examples": [
                    "explicitly trim an approved anchor before launching a ray",
                    "explicitly move an approved anchor before launch",
                    "explicitly select a governed anchor submask",
                ],
                "counterexamples": [
                    "silently erase the original anchor",
                    "infer a task-specific seed mask",
                ],
                "complexity_cost": "O(canvas_area)",
                "candidate_corpus_tasks": list(TASKS),
                "recommendation": "strategy proposal requiring revision review",
                "lifecycle": "PROPOSED",
            }
        ]
    }


def run_once() -> dict[str, Any]:
    if TARGET.exists():
        raise RuntimeError("ISSUE_1477_OCCUPANCY_SCIENTIFIC_RUN_ALREADY_CONSUMED")
    expected = verify_predecessor()
    harness_commit = governed_head(ENGINE)
    TARGET.mkdir(parents=True)
    started = time.monotonic()
    write_json(
        TARGET,
        "run-attempt.json",
        {
            "issue": ISSUE,
            "lane": "OCCUPANCY_STOPPED_ANCHOR_RAY.V0_ADJUDICATION",
            "scientific_runs": 1,
            "scientific_retries": 0,
            "selection_comment_id": SELECTION_COMMENT_ID,
            "scientific_harness_commit": harness_commit,
            "tasks": list(TASKS),
        },
    )
    custody_rows = []
    pair_rows = []
    all_exact = True
    anchors_preserved = True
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
                actual, metadata = execute_program(task, pair["input"])
                error = None
            except Exception as exc:
                actual = None
                metadata = {"original_occupied_cells_preserved": False}
                error = {"type": type(exc).__name__, "message": str(exc)}
            exact = actual == pair["output"]
            all_exact = all_exact and exact
            anchors_preserved = (
                anchors_preserved and metadata["original_occupied_cells_preserved"]
            )
            pair_rows.append(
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
    passed = all_exact and anchors_preserved
    disposition = (
        "SUPPORT_GATE_PASSED_IMPLEMENTATION_AUTHORIZED"
        if passed
        else "PROPOSAL_REVISION_REQUIRED"
    )
    write_json(
        TARGET,
        "program-record.json",
        {
            "namespaced_id": "ARC.STRATEGY.OCCUPANCY_STOPPED_ANCHOR_RAY.V0",
            "programs": PROGRAMS,
            "fixed_coordinates": 0,
            "answer_literals": 0,
            "anchor_transform": "IDENTITY",
        },
    )
    write_json(TARGET, "adjudication-results.json", {"all_exact": all_exact, "rows": pair_rows})
    write_json(
        TARGET,
        "support-gate.json",
        {
            "disposition": disposition,
            "all_training_pairs_exact": all_exact,
            "all_original_occupied_cells_preserved": anchors_preserved,
            "anchor_erasures": 0 if anchors_preserved else None,
            "anchor_moves": 0 if anchors_preserved else None,
            "anchor_reshapes": 0 if anchors_preserved else None,
            "latent_submask_selectors": 0,
            "semantic_widening": 0,
            "implementation_authorized": passed,
            "replacement_proposal_count": 0 if passed else 1,
        },
    )
    write_json(
        TARGET,
        "proposal-revisions.json",
        proposal_revisions(passed),
    )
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
            "terminal_token": "COMPLETE" if passed else "COMPLETE_WITH_FINDINGS",
            "lane_disposition": disposition,
            "all_training_pairs_exact": all_exact,
            "anchors_preserved": anchors_preserved,
            "training_pairs": len(pair_rows),
            "training_prefix_opens": len(custody_rows),
            "scientific_runs": 1,
            "scientific_retries": 0,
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
