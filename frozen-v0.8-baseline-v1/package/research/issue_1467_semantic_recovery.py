"""Issue #1467 bounded semantic recovery and proposal-only concept factoring."""

from __future__ import annotations

import argparse
from collections import Counter, deque
from dataclasses import asdict, dataclass
import itertools
import json
import os
from pathlib import Path
import subprocess
import time
from typing import Any, Callable

from arc_skill_engine._internal.exposed_strategy_v1 import ExposedStrategyProgram
from arc_skill_engine._internal.subgrid_extraction_v1 import ExtractionProgram
from research import issue_1460_cross_task_adjudication as custody_source
from research import issue_1463_existing_vocabulary_synthesis as predecessor
from research.issue_1450_high_leverage_vocabulary_tranche import read_training_only
from research.issue_1458_training_exact_program_recovery import (
    build_scene,
    canonical,
    mismatch,
    sha256_bytes,
)


ISSUE = 1467
OWNER = "moflaherty"
SELECTION_COMMENT_ID = 5298511472
SELECTION = (
    "AUTHORIZE ISSUE 1467 CONCEPTARC TWELVE-TASK SEMANTIC PROGRAM RECOVERY "
    "AND MINIMAL-VOCABULARY PROPOSAL TRANCHE \u2014 OPTION_1"
)
BASELINE = "baff01978e0d17e503495938df2b074affab004a"
MERGED_PR = 1464
PR_SOURCE_HEAD = "574242483c1018bd132d947680bb538c2f6ffa8b"
EXACT_HEAD_REVIEW_COMMENT = 5298372671
ENGINE = Path(__file__).resolve().parents[1]
TARGET = ENGINE / "research/artifacts/issue-1467-semantic-recovery-v1"
PREDECESSOR_ROOT = ENGINE / "research/artifacts/issue-1463-existing-vocabulary-synthesis-v1"
TASKS = custody_source.TASKS
SOURCE_TASKS = custody_source.SOURCE_TASKS
PROTECTED_TASKS = custody_source.PROTECTED_COLLISION_SENTINELS
REQUIRED_LABELS = {"DECISION_REQUIRED", "blocked", "codex-ready", "decision", "research"}
EXPECTED_PREDECESSOR = {
    "evidence-index.json": "1523201671c0748fd5b974f3cbeca16e8bc03510ef3a69be1a09607c0579f25d",
    "publication-evidence-index.json": "423d09e3fb93f9910737211c2bf6273a963075a4911102cf1dd15bd1b69fb98f",
}
MAX_CANDIDATES_PER_TASK = 256
TASK_SECONDS = 600.0
NONIMPROVING_HYPOTHESIS_LIMIT = 3
CONSOLIDATION_PASSES = 1
MAX_CROSS_TASK_CONCEPTS = 8
MAX_SINGLE_TASK_HYPOTHESES = 12
HARNESSED_ROUNDS = ("existing_vocabulary", "anchor_relation_rays", "fill_state_action")
ALLOWED_DISPOSITIONS = {
    "TRAINING_EXACT_EXISTING_VOCABULARY_PROGRAM_PROPOSED",
    "TRAINING_EXACT_NEW_CONCEPT_PROGRAM_PROPOSED",
    "TRAINING_EXACT_AMBIGUOUS_PROGRAMS_QUARANTINED",
    "BOUNDED_SEMANTIC_GAP_RECORDED",
    "ONTOLOGY_DECISION_REQUIRED",
}
Grid = list[list[int]]
Point = tuple[int, int]


def digest(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def load_json(path: Path) -> Any:
    return json.loads(path.read_bytes())


def write_json(name: str, value: object) -> None:
    (TARGET / name).write_bytes(canonical(value))


def git_text(*arguments: str) -> str:
    return subprocess.run(
        ("git", *arguments), cwd=ENGINE, check=True, capture_output=True, text=True
    ).stdout.strip()


def gh_json(endpoint: str) -> dict[str, Any]:
    result = subprocess.run(("gh", "api", endpoint), check=True, capture_output=True)
    value = json.loads(result.stdout)
    if not isinstance(value, dict):
        raise RuntimeError(f"GITHUB_OBJECT_REQUIRED:{endpoint}")
    return value


def verify_index(root: Path, name: str) -> None:
    index = load_json(root / name)
    if index.get("self_excluding") is not True or index.get("verification_errors") != 0:
        raise RuntimeError(f"INDEX_SCHEMA:{name}")
    for row in index.get("rows", []):
        path = root / row["path"]
        if path.stat().st_size != row["bytes"] or digest(path) != row["sha256"]:
            raise RuntimeError(f"INDEX_MEMBER:{name}:{row['path']}")


def evidence_index(excluded: set[str]) -> dict[str, Any]:
    return {
        "rows": [
            {"bytes": path.stat().st_size, "path": path.name, "sha256": digest(path)}
            for path in sorted(TARGET.iterdir(), key=lambda item: item.name)
            if path.is_file() and path.name not in excluded
        ],
        "self_excluding": True,
        "verification_errors": 0,
    }


def authenticate_authority(*, active: bool, exact_main: bool) -> dict[str, Any]:
    issue = gh_json(f"repos/moflaherty/arc-skill-engine/issues/{ISSUE}")
    comment = gh_json(f"repos/moflaherty/arc-skill-engine/issues/comments/{SELECTION_COMMENT_ID}")
    pull = gh_json(f"repos/moflaherty/arc-skill-engine/pulls/{MERGED_PR}")
    checks = gh_json(f"repos/moflaherty/arc-skill-engine/commits/{PR_SOURCE_HEAD}/check-runs")
    review = gh_json(
        f"repos/moflaherty/arc-skill-engine/issues/comments/{EXACT_HEAD_REVIEW_COMMENT}"
    )
    main = gh_json("repos/moflaherty/arc-skill-engine/git/ref/heads/main")
    labels = {row["name"] for row in issue["labels"]}
    if (
        issue["user"]["login"] != OWNER
        or issue["author_association"] != "OWNER"
        or issue["comments"] != 1
        or not REQUIRED_LABELS <= labels
        or (active and issue["state"] != "open")
    ):
        raise RuntimeError("ISSUE_AUTHORITY")
    if (
        comment["id"] != SELECTION_COMMENT_ID
        or not comment["issue_url"].endswith(f"/issues/{ISSUE}")
        or comment["body"] != SELECTION
        or comment["user"]["login"] != OWNER
        or comment["author_association"] != "OWNER"
        or comment["created_at"] != comment["updated_at"]
    ):
        raise RuntimeError("OWNER_SELECTION")
    validate = [row for row in checks["check_runs"] if row["name"] == "validate"]
    if (
        pull.get("merged") is not True
        or pull.get("head", {}).get("sha") != PR_SOURCE_HEAD
        or pull.get("merge_commit_sha") != BASELINE
        or len(validate) != 1
        or validate[0]["status"] != "completed"
        or validate[0]["conclusion"] != "success"
        or "Didn't find any major issues" not in review.get("body", "")
        or "574242483c" not in review.get("body", "")
    ):
        raise RuntimeError("MERGED_BASELINE")
    for decision_issue in (1463, 1465, 1466):
        closed = gh_json(f"repos/moflaherty/arc-skill-engine/issues/{decision_issue}")
        if closed.get("state") != "closed" or closed.get("state_reason") != "completed":
            raise RuntimeError(f"PREDECESSOR_ISSUE_STATE:{decision_issue}")
    remote_main = main["object"]["sha"]
    if exact_main and remote_main != BASELINE:
        raise RuntimeError("GOVERNED_MAIN_ADVANCED_BEFORE_RUN")
    if not exact_main:
        comparison = gh_json(
            f"repos/moflaherty/arc-skill-engine/compare/{BASELINE}...{remote_main}"
        )
        if comparison.get("status") not in {"ahead", "identical"}:
            raise RuntimeError("GOVERNED_BASELINE_NOT_MAIN_ANCESTOR")
    head = git_text("rev-parse", "HEAD")
    if subprocess.run(
        ("git", "merge-base", "--is-ancestor", BASELINE, head),
        cwd=ENGINE,
        check=False,
    ).returncode:
        raise RuntimeError("LOCAL_BASELINE_NOT_ANCESTOR")
    return {
        "authority_issue": ISSUE,
        "baseline_commit": BASELINE,
        "engine_commit": head,
        "exact_head_review_comment": EXACT_HEAD_REVIEW_COMMENT,
        "governed_main_at_authentication": remote_main,
        "issue_comment_count": issue["comments"],
        "labels": sorted(labels),
        "merged_pr": MERGED_PR,
        "merged_pr_source_head": PR_SOURCE_HEAD,
        "owner": OWNER,
        "repository_health_validate_check_id": validate[0]["id"],
        "repository_health_validate_conclusion": "SUCCESS",
        "selection": SELECTION,
        "selection_comment_id": SELECTION_COMMENT_ID,
    }


def authenticate_predecessor() -> dict[str, Any]:
    for name, expected in EXPECTED_PREDECESSOR.items():
        if digest(PREDECESSOR_ROOT / name) != expected:
            raise RuntimeError(f"ISSUE_1463_IDENTITY:{name}")
        verify_index(PREDECESSOR_ROOT, name)
    terminal = load_json(PREDECESSOR_ROOT / "terminal-summary.json")
    errata = load_json(PREDECESSOR_ROOT / "evidence-errata.json")
    preservation = load_json(PREDECESSOR_ROOT / "preservation-record.json")
    if (
        terminal.get("scientific_runs") != 1
        or terminal.get("scientific_retries") != 0
        or errata.get("exhaustion_scope") != "FROZEN_ISSUE_1463_GRAMMAR_ONLY"
        or preservation.get("result") != "PASS"
    ):
        raise RuntimeError("ISSUE_1463_PRESERVATION")
    return {
        "issue_1463_evidence_index_sha256": EXPECTED_PREDECESSOR["evidence-index.json"],
        "issue_1463_publication_index_sha256": EXPECTED_PREDECESSOR[
            "publication-evidence-index.json"
        ],
        "issue_1463_post_merge_preservation": "PASS",
        "issue_1463_scientific_runs": 1,
        "issue_1463_scientific_retries": 0,
    }


def inventory_record() -> dict[str, Any]:
    rows = predecessor.inventory_surfaces()
    files = sorted({row["path"] for row in rows})
    lifecycle = load_json(
        ENGINE
        / "research/artifacts/issue-1456-conceptarc-six-concept-core-v1"
        / "lifecycle-ledger.json"
    )
    return {
        "governed_commit": BASELINE,
        "inventory_count": len(rows),
        "inventory_rows": rows,
        "source_files": [{"path": name, "sha256": digest(ENGINE / name)} for name in files],
        "unit_verified_concepts": [
            row["namespaced_id"] for row in lifecycle["rows"] if row["lifecycle"] == "UNIT_VERIFIED"
        ],
    }


@dataclass(frozen=True, slots=True)
class CandidateSpec:
    round_name: str
    vocabulary_status: str
    operator: str
    parameters: tuple[Any, ...] = ()
    concept_id: str | None = None

    @property
    def identity(self) -> str:
        return sha256_bytes(canonical(asdict(self)))

    @property
    def description_length(self) -> int:
        return len(canonical(asdict(self)))

    @property
    def skeleton(self) -> dict[str, Any]:
        return {
            "concept_id": self.concept_id,
            "operator": self.operator,
            "parameter_roles": [
                "exact_color" if type(value) is int else "policy" for value in self.parameters
            ],
            "parameter_values": list(self.parameters),
            "vocabulary_status": self.vocabulary_status,
        }


def candidate_record(candidate: CandidateSpec) -> dict[str, Any]:
    return {
        "concept_id": candidate.concept_id,
        "dependencies": (
            ["ExposedStrategyProgram"]
            if candidate.operator.startswith("exposed:")
            else ["ExtractionProgram"]
            if candidate.operator.startswith("extraction:")
            else [
                "ARC.MACRO.DIRECTED_RAY_TO_BOUNDARY.V0",
                "monochrome_components_four",
            ]
            if candidate.concept_id == "ARC.STRATEGY.ANCHOR_RELATION_RAY_POLICY.V0"
            else [
                "ARC.SCENE.HOLLOW_COMPONENT_INTERIOR.V0",
                "masked_overwrite",
                "bounding_rectangle_mask",
            ]
        ),
        "description_length": candidate.description_length,
        "identity": candidate.identity,
        "operator": candidate.operator,
        "parameters": list(candidate.parameters),
        "round": candidate.round_name,
        "vocabulary_status": candidate.vocabulary_status,
    }


def existing_candidates(palette: tuple[int, ...]) -> tuple[CandidateSpec, ...]:
    rows = [
        CandidateSpec(
            "existing_vocabulary",
            "EXISTING",
            f"extraction:{strategy}",
        )
        for strategy in (
            "foreground_component_min_bottom",
            "monochrome_component_min_bottom",
        )
    ]
    rows.extend(
        CandidateSpec("existing_vocabulary", "EXISTING", f"exposed:{strategy}")
        for strategy in predecessor.ZERO_PARAMETER_STRATEGIES
    )
    rows.extend(
        CandidateSpec("existing_vocabulary", "EXISTING", f"exposed:{strategy}", (color,))
        for strategy in predecessor.ONE_PARAMETER_STRATEGIES
        for color in palette
    )
    rows.extend(
        CandidateSpec("existing_vocabulary", "EXISTING", f"exposed:{strategy}", colors)
        for strategy in predecessor.TWO_PARAMETER_STRATEGIES
        for colors in itertools.permutations(palette, 2)
    )
    rows.extend(
        CandidateSpec("existing_vocabulary", "EXISTING", f"exposed:{strategy}", colors)
        for strategy in predecessor.THREE_PARAMETER_STRATEGIES
        for colors in itertools.permutations(palette, 3)
    )
    unique = {row.identity: row for row in rows}
    return tuple(unique[identity] for identity in list(unique)[:96])


def boundary_candidates() -> tuple[CandidateSpec, ...]:
    concept = "ARC.STRATEGY.ANCHOR_RELATION_RAY_POLICY.V0"
    rows = [
        CandidateSpec(
            "anchor_relation_rays",
            "NEW_CONCEPT",
            "anchor_relation_rays",
            (selector, direction, anchors),
            concept,
        )
        for selector in ("all", "singletons", "non_singletons", "line_like")
        for direction in (
            "orientation_both",
            "toward_nearest_edge",
            "away_from_nearest_edge",
            "outward_from_center",
            "toward_unique_singleton",
            "away_from_unique_singleton",
            "cardinal_all",
            "diagonal_all",
        )
        for anchors in ("all_cells", "extrema")
    ]
    return tuple(rows)


def fill_candidates() -> tuple[CandidateSpec, ...]:
    concept = "ARC.STRATEGY.COMPONENT_FILL_STATE_ACTION.V0"
    rows: list[CandidateSpec] = []
    for connectivity in ("four", "eight"):
        for mode in ("monochrome", "foreground"):
            for state in ("hollow", "solid"):
                for action in ("extract_unique", "extract_union", "retain", "delete"):
                    rows.append(
                        CandidateSpec(
                            "fill_state_action",
                            "NEW_CONCEPT",
                            "component_fill_state_action",
                            (mode, connectivity, state, action, None),
                            concept,
                        )
                    )
    for connectivity in ("four", "eight"):
        for action in ("fill_interior", "recolor"):
            for color in range(10):
                rows.append(
                    CandidateSpec(
                        "fill_state_action",
                        "NEW_CONCEPT",
                        "component_fill_state_action",
                        ("monochrome", connectivity, "hollow", action, color),
                        concept,
                    )
                )
        for color in range(10):
            rows.append(
                CandidateSpec(
                    "fill_state_action",
                    "NEW_CONCEPT",
                    "component_fill_state_action",
                    ("monochrome", connectivity, "solid", "recolor", color),
                    concept,
                )
            )
    return tuple(rows)


def candidate_rounds(palette: tuple[int, ...]) -> dict[str, tuple[CandidateSpec, ...]]:
    rounds = {
        "existing_vocabulary": existing_candidates(palette),
        "anchor_relation_rays": boundary_candidates(),
        "fill_state_action": fill_candidates(),
    }
    if sum(len(rows) for rows in rounds.values()) > MAX_CANDIDATES_PER_TASK:
        raise RuntimeError("CANDIDATE_BUDGET")
    return rounds


def background(grid: Grid) -> int:
    if any(0 in row for row in grid):
        return 0
    return Counter(cell for row in grid for cell in row).most_common(1)[0][0]


def neighbors(point: Point, connectivity: str) -> tuple[Point, ...]:
    row, column = point
    cardinal = (
        (row - 1, column),
        (row + 1, column),
        (row, column - 1),
        (row, column + 1),
    )
    if connectivity == "four":
        return cardinal
    if connectivity == "eight":
        return cardinal + (
            (row - 1, column - 1),
            (row - 1, column + 1),
            (row + 1, column - 1),
            (row + 1, column + 1),
        )
    raise ValueError("connectivity must be four or eight")


def components(grid: Grid, mode: str, connectivity: str = "four") -> tuple[frozenset[Point], ...]:
    bg = background(grid)
    remaining = {
        (row, column)
        for row, values in enumerate(grid)
        for column, cell in enumerate(values)
        if cell != bg
    }
    result = []
    while remaining:
        seed = min(remaining)
        seed_color = grid[seed[0]][seed[1]]
        remaining.remove(seed)
        found = {seed}
        queue = deque([seed])
        while queue:
            point = queue.popleft()
            for neighbor in neighbors(point, connectivity):
                if neighbor not in remaining:
                    continue
                if mode == "monochrome" and grid[neighbor[0]][neighbor[1]] != seed_color:
                    continue
                remaining.remove(neighbor)
                found.add(neighbor)
                queue.append(neighbor)
        result.append(frozenset(found))
    return tuple(result)


def bounds(points: frozenset[Point] | set[Point]) -> tuple[int, int, int, int]:
    return (
        min(row for row, _ in points),
        min(column for _, column in points),
        max(row for row, _ in points),
        max(column for _, column in points),
    )


def interior(points: frozenset[Point], connectivity: str = "four") -> set[Point]:
    top, left, bottom, right = bounds(points)
    if bottom - top < 2 or right - left < 2:
        return set()
    candidates = {
        (row, column)
        for row in range(top, bottom + 1)
        for column in range(left, right + 1)
        if (row, column) not in points
    }
    reachable = set()
    queue = deque(
        point for point in candidates if point[0] in (top, bottom) or point[1] in (left, right)
    )
    while queue:
        point = queue.popleft()
        if point in reachable or point not in candidates:
            continue
        reachable.add(point)
        queue.extend(neighbors(point, connectivity))
    return candidates - reachable


def component_center(points: frozenset[Point]) -> tuple[float, float]:
    return (
        sum(row for row, _ in points) / len(points),
        sum(column for _, column in points) / len(points),
    )


def sign(value: float) -> int:
    return (value > 0) - (value < 0)


def nearest_edge_direction(center: tuple[float, float], height: int, width: int) -> tuple[int, int]:
    row, column = center
    ranked = (
        (row, (-1, 0)),
        (height - 1 - row, (1, 0)),
        (column, (0, -1)),
        (width - 1 - column, (0, 1)),
    )
    nearest_distance = min(distance for distance, _ in ranked)
    nearest = [direction for distance, direction in ranked if distance == nearest_distance]
    if len(nearest) != 1:
        raise ValueError("nearest edge direction is tied")
    return nearest[0]


def directions_for_component(
    policy: str,
    points: frozenset[Point],
    all_components: tuple[frozenset[Point], ...],
    height: int,
    width: int,
) -> tuple[tuple[int, int], ...]:
    top, left, bottom, right = bounds(points)
    center = component_center(points)
    if policy == "orientation_both":
        if bottom - top > right - left:
            return ((-1, 0), (1, 0))
        if right - left > bottom - top:
            return ((0, -1), (0, 1))
        raise ValueError("orientation is not unique")
    if policy in {"toward_nearest_edge", "away_from_nearest_edge"}:
        nearest = nearest_edge_direction(center, height, width)
        if policy == "toward_nearest_edge":
            return (nearest,)
        return ((-nearest[0], -nearest[1]),)
    if policy == "outward_from_center":
        dr = sign(center[0] - (height - 1) / 2)
        dc = sign(center[1] - (width - 1) / 2)
        if not dr and not dc:
            raise ValueError("component is centered")
        return ((dr, dc),)
    if policy in {"toward_unique_singleton", "away_from_unique_singleton"}:
        markers = [item for item in all_components if len(item) == 1 and item != points]
        if len(markers) != 1:
            raise ValueError("requires one external singleton")
        target = component_center(markers[0])
        dr, dc = sign(target[0] - center[0]), sign(target[1] - center[1])
        if policy == "away_from_unique_singleton":
            dr, dc = -dr, -dc
        if not dr and not dc:
            raise ValueError("marker direction is zero")
        return ((dr, dc),)
    if policy == "cardinal_all":
        return ((-1, 0), (0, 1), (1, 0), (0, -1))
    if policy == "diagonal_all":
        return ((-1, -1), (-1, 1), (1, 1), (1, -1))
    raise ValueError("unknown direction policy")


def execute_boundary(candidate: CandidateSpec, grid: Grid) -> Grid:
    selector, policy, anchor_policy = candidate.parameters
    items = components(grid, "monochrome")
    selected = {
        "all": items,
        "singletons": tuple(item for item in items if len(item) == 1),
        "non_singletons": tuple(item for item in items if len(item) > 1),
        "line_like": tuple(
            item
            for item in items
            if bounds(item)[0] == bounds(item)[2] or bounds(item)[1] == bounds(item)[3]
        ),
    }[selector]
    if not selected:
        raise ValueError("no selected components")
    output = [row[:] for row in grid]
    height, width = len(grid), len(grid[0])
    for item in selected:
        dirs = directions_for_component(policy, item, items, height, width)
        if anchor_policy == "all_cells":
            anchors = item
        else:
            top, left, bottom, right = bounds(item)
            anchors = frozenset(
                point for point in item if point[0] in (top, bottom) or point[1] in (left, right)
            )
        for row, column in anchors:
            color = grid[row][column]
            for dr, dc in dirs:
                target_row, target_column = row, column
                while 0 <= target_row < height and 0 <= target_column < width:
                    output[target_row][target_column] = color
                    target_row += dr
                    target_column += dc
    return output


def execute_fill(candidate: CandidateSpec, grid: Grid) -> Grid:
    mode, connectivity, state, action, paint = candidate.parameters
    items = components(grid, mode, connectivity)
    selected = []
    for item in items:
        top, left, bottom, right = bounds(item)
        rectangle = {
            (row, column) for row in range(top, bottom + 1) for column in range(left, right + 1)
        }
        holes = interior(item, connectivity)
        matches = bool(holes) if state == "hollow" else item == rectangle
        if matches:
            selected.append(item)
    if not selected:
        raise ValueError("no component matches fill state")
    if action == "extract_unique":
        if len(selected) != 1:
            raise ValueError("fill-state selection is not unique")
        top, left, bottom, right = bounds(selected[0])
        return [row[left : right + 1] for row in grid[top : bottom + 1]]
    if action == "extract_union":
        union = set().union(*selected)
        top, left, bottom, right = bounds(union)
        return [row[left : right + 1] for row in grid[top : bottom + 1]]
    output = [row[:] for row in grid]
    bg = background(grid)
    if action == "retain":
        keep = set().union(*selected)
        for row, values in enumerate(output):
            for column in range(len(values)):
                if (row, column) not in keep:
                    output[row][column] = bg
        return output
    if action == "delete":
        for item in selected:
            for row, column in item:
                output[row][column] = bg
        return output
    if type(paint) is not int or not 0 <= paint <= 9:
        raise ValueError("paint must be an ARC color")
    if action == "recolor":
        for item in selected:
            for row, column in item:
                output[row][column] = paint
        return output
    if action == "fill_interior":
        changed = False
        for item in selected:
            for row, column in interior(item, connectivity):
                output[row][column] = paint
                changed = True
        if not changed:
            raise ValueError("selected components have no enclosed interior")
        return output
    raise ValueError("unknown fill-state action")


def execute_candidate(candidate: CandidateSpec, grid: Grid) -> Grid:
    if candidate.operator.startswith("extraction:"):
        result = ExtractionProgram(candidate.operator.split(":", 1)[1]).evaluate(grid)
        return [list(row) for row in result]
    if candidate.operator.startswith("exposed:"):
        result = ExposedStrategyProgram(
            candidate.operator.split(":", 1)[1], candidate.parameters
        ).evaluate(grid)
        return [list(row) for row in result]
    if candidate.operator == "anchor_relation_rays":
        return execute_boundary(candidate, grid)
    if candidate.operator == "component_fill_state_action":
        return execute_fill(candidate, grid)
    raise ValueError("unknown analysis operator")


def mismatch_score(diagnostic: dict[str, Any] | None, error: dict[str, str] | None) -> int:
    if error is not None:
        return 1_000_000_000
    if diagnostic is None:
        return 0
    if diagnostic["kind"] == "shape":
        predicted = diagnostic["predicted"]
        expected = diagnostic["expected"]
        return 1_000_000 + abs(predicted[0] - expected[0]) + abs(predicted[1] - expected[1])
    return int(diagnostic["difference_count"])


def evaluate_candidate(
    candidate: CandidateSpec, task: str, pairs: list[dict[str, Any]]
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    pair_rows = []
    total = 0
    for index, pair in enumerate(pairs):
        error = None
        diagnostic = None
        prediction_identity = None
        try:
            predicted = execute_candidate(candidate, pair["input"])
            prediction_identity = sha256_bytes(canonical(predicted))
            diagnostic = mismatch(predicted, pair["output"])
        except (AssertionError, IndexError, KeyError, TypeError, ValueError) as exception:
            error = {"message": str(exception), "type": type(exception).__name__}
        total += mismatch_score(diagnostic, error)
        pair_rows.append(
            {
                "candidate_identity": candidate.identity,
                "error": error,
                "expected_identity": sha256_bytes(canonical(pair["output"])),
                "mismatch": diagnostic,
                "pair": index,
                "prediction_identity": prediction_identity,
                "task": task,
            }
        )
    return (
        {
            "candidate_identity": candidate.identity,
            "concept_id": candidate.concept_id,
            "description_length": candidate.description_length,
            "exact": total == 0,
            "operator": candidate.operator,
            "round": candidate.round_name,
            "task": task,
            "total_mismatch_score": total,
            "vocabulary_status": candidate.vocabulary_status,
        },
        pair_rows,
    )


def scene_representations(task: str, pairs: list[dict[str, Any]]) -> dict[str, Any]:
    cell_rows = []
    component_rows = []
    relation_rows = []
    for index, pair in enumerate(pairs):
        source, output = pair["input"], pair["output"]
        scene = build_scene(source, (ISSUE, "scene", index))
        same_shape = len(source) == len(output) and len(source[0]) == len(output[0])
        cell_rows.append(
            {
                "input_color_counts": dict(
                    sorted(Counter(cell for row in source for cell in row).items())
                ),
                "input_shape": [len(source), len(source[0])],
                "output_color_counts": dict(
                    sorted(Counter(cell for row in output for cell in row).items())
                ),
                "output_shape": [len(output), len(output[0])],
                "pair": index,
                "same_shape_changed_cells": (
                    sum(
                        left != right
                        for source_row, target_row in zip(source, output, strict=True)
                        for left, right in zip(source_row, target_row, strict=True)
                    )
                    if same_shape
                    else None
                ),
            }
        )
        mono = components(source, "monochrome")
        component_rows.append(
            {
                "component_bounds": [list(bounds(item)) for item in mono],
                "component_count": len(mono),
                "component_sizes": [len(item) for item in mono],
                "pair": index,
            }
        )
        relation_rows.append(
            {
                "boundary_touching_components": sum(
                    bounds(item)[0] == 0
                    or bounds(item)[1] == 0
                    or bounds(item)[2] == len(source) - 1
                    or bounds(item)[3] == len(source[0]) - 1
                    for item in mono
                ),
                "hollow_components": sum(bool(interior(item)) for item in mono),
                "line_like_components": sum(
                    bounds(item)[0] == bounds(item)[2] or bounds(item)[1] == bounds(item)[3]
                    for item in mono
                ),
                "pair": index,
                "scene_background": scene.background,
                "singleton_components": sum(len(item) == 1 for item in mono),
            }
        )
    return {
        "scene_representations": {
            "cells_colors": cell_rows,
            "components_geometry": component_rows,
            "relations_topology": relation_rows,
        },
        "structural_facts_only": True,
        "task": task,
    }


def task_order_key(task: str, pairs: list[dict[str, Any]]) -> tuple[int, int, int, str]:
    extent_change = 0
    changed = 0
    for pair in pairs:
        source, target = pair["input"], pair["output"]
        same = len(source) == len(target) and len(source[0]) == len(target[0])
        extent_change += int(not same)
        if same:
            changed += sum(
                left != right
                for source_row, target_row in zip(source, target, strict=True)
                for left, right in zip(source_row, target_row, strict=True)
            )
        else:
            changed += len(target) * len(target[0])
    return (len(pairs), extent_change, changed, task)


def classify(exact: list[CandidateSpec]) -> str:
    if not exact:
        return "BOUNDED_SEMANTIC_GAP_RECORDED"
    skeletons = {json.dumps(row.skeleton, sort_keys=True) for row in exact}
    if len(skeletons) > 1:
        return "TRAINING_EXACT_AMBIGUOUS_PROGRAMS_QUARANTINED"
    if exact[0].vocabulary_status == "EXISTING":
        return "TRAINING_EXACT_EXISTING_VOCABULARY_PROGRAM_PROPOSED"
    return "TRAINING_EXACT_NEW_CONCEPT_PROGRAM_PROPOSED"


def proposal_templates() -> dict[str, dict[str, Any]]:
    return {
        "ARC.STRATEGY.ANCHOR_RELATION_RAY_POLICY.V0": {
            "complexity_cost": "O(component_count * extent_area)",
            "counterexamples": [
                "a centered anchor with no unique outward direction",
                "translation of a whole object without drawing a swept ray",
            ],
            "definition": (
                "Derive explicit unit ray directions from component orientation, canvas-edge "
                "distance, center relation, or a unique singleton anchor, then delegate "
                "rendering to the governed directed-ray macro."
            ),
            "failure_behavior": (
                "Fail closed for a missing or non-unique anchor relation, tied direction, "
                "empty selection, or zero vector."
            ),
            "lifecycle": "PROPOSED",
            "namespaced_id": "ARC.STRATEGY.ANCHOR_RELATION_RAY_POLICY.V0",
            "non_goals": [
                "does not change directed-ray rendering semantics",
                "does not infer from task names, fixed coordinates, or output grids",
                "does not cross barriers or translate components",
            ],
            "positive_examples": [
                "extend a horizontal segment to both left and right boundaries",
                "extend an off-center singleton away from the nearest edge",
                "derive a diagonal direction away from one unique singleton marker",
            ],
            "preconditions": [
                "same-frame nonempty component masks",
                "an explicit relational direction policy",
                "all derived directions are nonzero unit vectors",
            ],
            "recommendation": "strategy",
            "relation_to_existing_vocabulary": (
                "Composes ARC.MACRO.DIRECTED_RAY_TO_BOUNDARY.V0 and component geometry; "
                "it is not a replacement or widening of that macro."
            ),
            "typed_inputs": [
                "Grid",
                "tuple[ComponentMask, ...]",
                "AnchorSelector",
                "DirectionRelationPolicy",
            ],
            "typed_output": "Grid",
        },
        "ARC.STRATEGY.COMPONENT_FILL_STATE_ACTION.V0": {
            "complexity_cost": "O(component_count * extent_area)",
            "counterexamples": [
                "a C-shaped component whose background is exterior-reachable",
                "two matching components when a unique extraction is requested",
            ],
            "definition": (
                "Classify same-frame components by true enclosed-interior versus solid "
                "bounding-rectangle state, select relationally, then apply an explicit "
                "existing extract, retain, delete, fill, or recolor action."
            ),
            "failure_behavior": (
                "Fail closed for no matching component, non-unique requested selection, "
                "frame mismatch, or an inapplicable action."
            ),
            "lifecycle": "PROPOSED",
            "namespaced_id": "ARC.STRATEGY.COMPONENT_FILL_STATE_ACTION.V0",
            "non_goals": [
                "does not equate every bounding-box gap with enclosure",
                "does not widen hollow-component interior semantics",
                "does not select by filename, group, or fixed position",
            ],
            "positive_examples": [
                "extract the unique hollow component",
                "retain all solid rectangular components",
                "fill the enclosed cells of selected hollow components with an explicit color",
            ],
            "preconditions": [
                "same-frame nonempty components",
                "explicit connectivity and component partition mode",
                "explicit selection cardinality and action",
            ],
            "recommendation": "strategy",
            "relation_to_existing_vocabulary": (
                "Composes ARC.SCENE.HOLLOW_COMPONENT_INTERIOR.V0, bounding rectangles, "
                "masked overwrite, and existing actions; it does not duplicate those surfaces."
            ),
            "typed_inputs": [
                "Grid",
                "tuple[ComponentMask, ...]",
                "FillStatePredicate",
                "ExistingAction",
            ],
            "typed_output": "Grid",
        },
    }


def validate_proposal(proposal: dict[str, Any]) -> None:
    required = {
        "candidate_corpus_tasks",
        "complexity_cost",
        "counterexamples",
        "definition",
        "failure_behavior",
        "lifecycle",
        "namespaced_id",
        "non_goals",
        "positive_examples",
        "preconditions",
        "recommendation",
        "relation_to_existing_vocabulary",
        "support_count",
        "typed_inputs",
        "typed_output",
    }
    if set(proposal) != required:
        raise ValueError("proposal schema fields")
    if proposal["lifecycle"] != "PROPOSED":
        raise ValueError("proposal lifecycle")
    if len(proposal["positive_examples"]) < 3 or len(proposal["counterexamples"]) < 2:
        raise ValueError("proposal example cardinality")
    if proposal["support_count"] < 2:
        raise ValueError("proposal support cardinality")
    if proposal["recommendation"] not in {"atomic primitive", "macro", "strategy", "reject"}:
        raise ValueError("proposal recommendation")


def qualify() -> dict[str, Any]:
    palette = (0, 1, 2)
    rounds = candidate_rounds(palette)
    payload = json.dumps(
        [candidate_record(row) for values in rounds.values() for row in values],
        sort_keys=True,
    )
    synthetic_boundary = CandidateSpec(
        "anchor_relation_rays",
        "NEW_CONCEPT",
        "anchor_relation_rays",
        ("line_like", "orientation_both", "all_cells"),
        "ARC.STRATEGY.ANCHOR_RELATION_RAY_POLICY.V0",
    )
    boundary = execute_candidate(synthetic_boundary, [[0, 0, 0], [2, 2, 0], [0, 0, 0]])
    synthetic_fill = CandidateSpec(
        "fill_state_action",
        "NEW_CONCEPT",
        "component_fill_state_action",
        ("monochrome", "four", "hollow", "fill_interior", 3),
        "ARC.STRATEGY.COMPONENT_FILL_STATE_ACTION.V0",
    )
    filled = execute_candidate(
        synthetic_fill,
        [[2, 2, 2], [2, 0, 2], [2, 2, 2]],
    )
    checks = {
        "candidate_budget": sum(len(rows) for rows in rounds.values()) <= MAX_CANDIDATES_PER_TASK,
        "deterministic_order": rounds == candidate_rounds(palette),
        "hostile_dispatch_absent": all(
            token not in payload
            for token in ("ExtendToBoundary", "FilledNotFilled", "corpus/", ".json")
        ),
        "proposal_templates_bounded": len(proposal_templates()) <= MAX_CROSS_TASK_CONCEPTS,
        "synthetic_boundary": boundary == [[0, 0, 0], [2, 2, 2], [0, 0, 0]],
        "synthetic_fill": filled == [[2, 2, 2], [2, 3, 2], [2, 2, 2]],
        "training_data_accessed": False,
    }
    if not all(value for key, value in checks.items() if key != "training_data_accessed"):
        raise RuntimeError("QUALIFICATION")
    return {"checks": checks, "result": "PASS"}


def preflight(*, active: bool, exact_main: bool, source_checkout: bool) -> tuple[Any, ...]:
    authority = authenticate_authority(active=active, exact_main=exact_main)
    authority.update(authenticate_predecessor())
    split, metadata = custody_source.authenticate_split_and_source(
        require_source_checkout=source_checkout
    )
    if tuple(split["allowlist_paths"]) != TASKS:
        raise RuntimeError("ALLOWLIST_ORDER")
    if set(TASKS) & (set(SOURCE_TASKS) | set(PROTECTED_TASKS)):
        raise RuntimeError("ALLOWLIST_COLLISION")
    return authority, split, metadata, inventory_record(), qualify()


def run() -> None:
    authority, split, metadata, inventory, qualification = preflight(
        active=True, exact_main=True, source_checkout=True
    )
    if TARGET.exists():
        raise RuntimeError("EVIDENCE_ROOT_ALREADY_EXISTS")
    if git_text("status", "--porcelain"):
        raise RuntimeError("SCIENTIFIC_RUN_REQUIRES_CLEAN_FROZEN_HEAD")
    TARGET.mkdir(parents=False)
    write_json("authority-authentication.json", authority)
    write_json("split-role-authentication.json", split)
    write_json("inventory-record.json", inventory)
    write_json("qualification-record.json", qualification)
    write_json(
        "analysis-rubric.json",
        {
            "analysis_runs_authorized": 1,
            "candidate_ceiling_per_task": MAX_CANDIDATES_PER_TASK,
            "consolidation_passes": CONSOLIDATION_PASSES,
            "easy_first_order": [
                "training_pair_count",
                "changed_extent_count",
                "changed_cell_or_output_extent_signature",
                "normalized_path",
            ],
            "hypothesis_rounds": list(HARNESSED_ROUNDS),
            "issue_1458_source_task_reopens_authorized": 0,
            "nonimproving_hypothesis_limit": NONIMPROVING_HYPOTHESIS_LIMIT,
            "protected_access_authorized": False,
            "retries_authorized": 0,
            "task_seconds": TASK_SECONDS,
            "tasks": len(TASKS),
            "test_input_access_authorized": False,
            "test_output_access_authorized": False,
            "training_prefix_open_ceiling": len(TASKS),
        },
    )
    pairs_by_task: dict[str, list[dict[str, Any]]] = {}
    custody_rows = []
    for task in TASKS:
        expected = metadata[task]
        pairs, bytes_read, prefix_sha256 = read_training_only(custody_source.source_path(task))
        if (
            bytes_read != expected["training_prefix_bytes_read"]
            or prefix_sha256 != expected["training_prefix_sha256"]
            or len(pairs) != expected["training_pair_count"]
        ):
            raise RuntimeError(f"TRAINING_CUSTODY:{task}")
        pairs_by_task[task] = pairs
        custody_rows.append(
            {
                "path": task,
                "role": "DEVELOPMENT_CALIBRATION",
                "source_blob": expected["blob"],
                "test_suffix_bytes_unread": expected["test_suffix_bytes_unread"],
                "training_pair_count": len(pairs),
                "training_prefix_bytes_read": bytes_read,
                "training_prefix_sha256": prefix_sha256,
            }
        )
    write_json(
        "training-custody.json",
        {
            "development_test_input_bytes_read": 0,
            "development_test_output_bytes_read": 0,
            "issue_1458_source_task_reopens": 0,
            "protected_bytes_read": 0,
            "rows": custody_rows,
            "training_prefix_opens": len(custody_rows),
        },
    )
    ordered = sorted(TASKS, key=lambda task: task_order_key(task, pairs_by_task[task]))
    write_json(
        "task-order.json",
        {
            "rows": [
                {
                    "order": index,
                    "path": task,
                    "sort_key": task_order_key(task, pairs_by_task[task]),
                }
                for index, task in enumerate(ordered)
            ]
        },
    )
    all_candidate_rows = []
    all_pair_rows = []
    facts_rows = []
    hypothesis_rows = []
    exactness_rows = []
    ambiguity_rows = []
    task_rows = []
    candidate_specs: dict[str, CandidateSpec] = {}
    selected_by_task: dict[str, CandidateSpec | None] = {}
    for task in ordered:
        started = time.monotonic()
        pairs = pairs_by_task[task]
        facts_rows.append(scene_representations(task, pairs))
        input_palette = tuple(
            sorted({cell for pair in pairs for row in pair["input"] for cell in row})
        )
        rounds = candidate_rounds(input_palette)
        task_candidates = []
        task_pairs = []
        best_score = 1_000_000_000
        nonimproving = 0
        stop_reason = "HYPOTHESIS_ROUNDS_EXHAUSTED"
        for round_index, round_name in enumerate(HARNESSED_ROUNDS, start=1):
            before = best_score
            round_candidate_rows = []
            for candidate in rounds[round_name]:
                if time.monotonic() - started >= TASK_SECONDS:
                    stop_reason = "TASK_WALL_TIME_EXHAUSTED"
                    break
                if len(task_candidates) >= MAX_CANDIDATES_PER_TASK:
                    stop_reason = "TASK_CANDIDATE_CEILING"
                    break
                candidate_specs[candidate.identity] = candidate
                row, pair_rows = evaluate_candidate(candidate, task, pairs)
                round_candidate_rows.append(row)
                task_candidates.append(row)
                task_pairs.extend(pair_rows)
                best_score = min(best_score, row["total_mismatch_score"])
            improving = best_score < before
            nonimproving = 0 if improving else nonimproving + 1
            hypothesis_rows.append(
                {
                    "best_score_after": best_score,
                    "candidate_count": len(round_candidate_rows),
                    "hypothesis": round_name,
                    "improving": improving,
                    "nonimproving_streak": nonimproving,
                    "round": round_index,
                    "task": task,
                }
            )
            if nonimproving >= NONIMPROVING_HYPOTHESIS_LIMIT:
                stop_reason = "THREE_CONSECUTIVE_NONIMPROVING_HYPOTHESES"
                break
            if stop_reason in {"TASK_WALL_TIME_EXHAUSTED", "TASK_CANDIDATE_CEILING"}:
                break
        exact_specs = [
            candidate_specs[row["candidate_identity"]] for row in task_candidates if row["exact"]
        ]
        disposition = classify(exact_specs)
        ranked = sorted(
            task_candidates,
            key=lambda row: (
                row["total_mismatch_score"],
                row["description_length"],
                row["candidate_identity"],
            ),
        )
        selected = (
            min(
                exact_specs,
                key=lambda row: (row.description_length, row.identity),
            )
            if exact_specs
            else candidate_specs[ranked[0]["candidate_identity"]]
            if ranked
            else None
        )
        selected_by_task[task] = selected
        exactness_rows.append(
            {
                "disposition": disposition,
                "exact_program_count": len(exact_specs),
                "exact_programs": [candidate_record(row) for row in exact_specs],
                "proposed_program": (
                    candidate_record(selected)
                    if selected is not None
                    and disposition
                    in {
                        "TRAINING_EXACT_EXISTING_VOCABULARY_PROGRAM_PROPOSED",
                        "TRAINING_EXACT_NEW_CONCEPT_PROGRAM_PROPOSED",
                    }
                    else None
                ),
                "task": task,
                "training_pair_count": len(pairs),
            }
        )
        if disposition == "TRAINING_EXACT_AMBIGUOUS_PROGRAMS_QUARANTINED":
            ambiguity_rows.append(
                {
                    "exact_program_count": len(exact_specs),
                    "program_skeletons": [row.skeleton for row in exact_specs],
                    "quarantined": True,
                    "task": task,
                }
            )
        all_candidate_rows.extend(task_candidates)
        all_pair_rows.extend(task_pairs)
        elapsed = time.monotonic() - started
        task_rows.append(
            {
                "candidate_count": len(task_candidates),
                "disposition": disposition,
                "elapsed_seconds": round(elapsed, 6),
                "exact_program_count": len(exact_specs),
                "path": task,
                "stop_reason": stop_reason,
            }
        )
    support: dict[str, list[dict[str, Any]]] = {}
    for task, selected in selected_by_task.items():
        if selected is not None and selected.concept_id is not None:
            exact = any(
                row["task"] == task
                and row["candidate_identity"] == selected.identity
                and row["exact"]
                for row in all_candidate_rows
            )
            support.setdefault(selected.concept_id, []).append({"exact": exact, "task": task})
    templates = proposal_templates()
    proposals = []
    single_task = []
    for concept_id, rows in sorted(support.items()):
        if len(rows) >= 2:
            proposal = {
                **templates[concept_id],
                "candidate_corpus_tasks": [row["task"] for row in rows],
                "support_count": len(rows),
            }
            validate_proposal(proposal)
            proposals.append(proposal)
        else:
            single_task.append(
                {
                    "concept_id": concept_id,
                    "disposition": "SINGLE_TASK_HYPOTHESIS",
                    "task": rows[0]["task"],
                }
            )
    if len(proposals) > MAX_CROSS_TASK_CONCEPTS or len(single_task) > MAX_SINGLE_TASK_HYPOTHESES:
        raise RuntimeError("PROPOSAL_BUDGET")
    support_rows = [
        {
            "concept_id": concept_id,
            "exact_support_count": sum(row["exact"] for row in rows),
            "support_count": len(rows),
            "tasks": rows,
        }
        for concept_id, rows in sorted(support.items())
    ]
    skeleton_rows = []
    for task, selected in sorted(selected_by_task.items()):
        if selected is not None:
            skeleton_rows.append(
                {
                    "candidate_identity": selected.identity,
                    "normalized_skeleton": selected.skeleton,
                    "task": task,
                }
            )
    reuse_rows = [
        {
            "best_candidate": candidate_record(selected),
            "exact": any(
                row["task"] == task
                and row["candidate_identity"] == selected.identity
                and row["exact"]
                for row in all_candidate_rows
            ),
            "task": task,
        }
        for task, selected in sorted(selected_by_task.items())
        if selected is not None and selected.vocabulary_status == "EXISTING"
    ]
    recommendation_rows = sorted(
        (
            {
                "concept_id": row["concept_id"],
                "exact_support_count": row["exact_support_count"],
                "rank": 0,
                "recommendation": "PROPOSAL_REVIEW_ONLY_NO_IMPLEMENTATION",
                "support_count": row["support_count"],
            }
            for row in support_rows
        ),
        key=lambda row: (-row["exact_support_count"], -row["support_count"], row["concept_id"]),
    )
    for rank, row in enumerate(recommendation_rows, start=1):
        row["rank"] = rank
    dispositions = Counter(row["disposition"] for row in task_rows)
    completion = (
        "COMPLETE"
        if not dispositions.get("BOUNDED_SEMANTIC_GAP_RECORDED")
        else "COMPLETE_WITH_FINDINGS"
    )
    if (
        len(task_rows) != 12
        or {row["path"] for row in task_rows} != set(TASKS)
        or any(row["disposition"] not in ALLOWED_DISPOSITIONS for row in task_rows)
    ):
        raise RuntimeError("TASK_DISPOSITION_CARDINALITY")
    write_json(
        "candidate-ledger.json",
        {
            "candidate_ceiling_per_task": MAX_CANDIDATES_PER_TASK,
            "rows": all_candidate_rows,
        },
    )
    write_json(
        "pair-execution-record.json",
        {
            "all_visible_training_pairs_retained": True,
            "row_count": len(all_pair_rows),
            "rows": all_pair_rows,
        },
    )
    write_json("structural-facts.json", {"rows": facts_rows})
    write_json(
        "hypothesis-ledger.json",
        {"facts_stored_separately": True, "rows": hypothesis_rows},
    )
    write_json("exactness-record.json", {"rows": exactness_rows})
    write_json("unresolved-ambiguity-ledger.json", {"rows": ambiguity_rows})
    write_json("normalized-program-skeletons.json", {"rows": skeleton_rows})
    write_json(
        "concept-proposals.json",
        {
            "admission_authorized": False,
            "implementation_authorized": False,
            "rows": proposals,
        },
    )
    write_json("single-task-hypotheses.json", {"rows": single_task})
    write_json("task-concept-support-matrix.json", {"rows": support_rows})
    write_json("existing-vocabulary-reuse-map.json", {"rows": reuse_rows})
    write_json(
        "rejected-proposals.json",
        {
            "rows": [
                {
                    "disposition": "REJECT_DUPLICATE_EXISTING_UNIT_VERIFIED_CONCEPT",
                    "namespaced_id": "ARC.MACRO.DIRECTED_RAY_TO_BOUNDARY.V0",
                },
                {
                    "disposition": "REJECT_DUPLICATE_EXISTING_UNIT_VERIFIED_CONCEPT",
                    "namespaced_id": "ARC.SCENE.HOLLOW_COMPONENT_INTERIOR.V0",
                },
            ]
        },
    )
    write_json(
        "ranked-recommendation.json",
        {
            "implementation_authorized": False,
            "rows": recommendation_rows,
            "smallest_next_tranche": [row["concept_id"] for row in recommendation_rows[:2]],
        },
    )
    write_json(
        "consolidation-record.json",
        {
            "analysis_retries": 0,
            "passes": CONSOLIDATION_PASSES,
            "task_reexecutions": 0,
            "tasks_revisited_from_evidence": [
                row["path"]
                for row in task_rows
                if row["disposition"] == "BOUNDED_SEMANTIC_GAP_RECORDED"
            ],
        },
    )
    write_json(
        "zero-effects.json",
        {
            "admitted_vocabulary_changes": 0,
            "analysis_retries": 0,
            "corpus_insertions": 0,
            "default_solver_integrations": 0,
            "experiment_split_changes": 0,
            "fixed_coordinate_dispatches": 0,
            "hosted_model_calls": 0,
            "issue_1458_source_task_reopens": 0,
            "new_implementations": 0,
            "output_literal_dispatches": 0,
            "paper_claim_changes": 0,
            "primitive_admissions": 0,
            "primitive_semantic_widenings": 0,
            "protected_accesses": 0,
            "public_api_changes": 0,
            "runtime_emissions": 0,
            "task_or_group_dispatches": 0,
            "test_input_accesses": 0,
            "test_output_accesses": 0,
        },
    )
    write_json(
        "terminal-summary.json",
        {
            "analysis_retries": 0,
            "analysis_runs": 1,
            "classified_tasks": 12,
            "completion_state": completion,
            "consolidation_passes": CONSOLIDATION_PASSES,
            "disposition_counts": dict(sorted(dispositions.items())),
            "duplicate_tasks": 0,
            "hosted_model_calls": 0,
            "missing_tasks": 0,
            "proposed_cross_task_concepts": len(proposals),
            "protected_accesses": 0,
            "silent_tasks": 0,
            "single_task_hypotheses": len(single_task),
            "source_task_reopens": 0,
            "status": completion,
            "task_rows": task_rows,
            "test_input_accesses": 0,
            "test_output_accesses": 0,
            "training_prefix_opens": 12,
            "unresolved_tasks": 0,
        },
    )
    write_json("evidence-index.json", evidence_index({"evidence-index.json"}))
    print(
        canonical(
            {
                "dispositions": dict(sorted(dispositions.items())),
                "evidence_index": digest(TARGET / "evidence-index.json"),
                "result": "ISSUE_1467_SCIENTIFIC_RUN_COMPLETE",
                "terminal_token": completion,
            }
        )
        .decode()
        .strip()
    )


def seal() -> None:
    if not TARGET.is_dir() or not (TARGET / "evidence-index.json").is_file():
        raise RuntimeError("SCIENTIFIC_EVIDENCE_MISSING")
    if git_text("status", "--porcelain"):
        raise RuntimeError("SEAL_REQUIRES_COMMITTED_SCIENTIFIC_RUN")
    run_commit = git_text("rev-parse", "HEAD")
    harness_commit = git_text("rev-parse", "HEAD^")
    harness_path = "research/issue_1467_semantic_recovery.py"
    index_path = "research/artifacts/issue-1467-semantic-recovery-v1/evidence-index.json"
    if git_text("rev-parse", f"{harness_commit}^") != BASELINE:
        raise RuntimeError("HARNESS_PARENT")
    write_json(
        "scientific-provenance.json",
        {
            "scientific_harness_blob_sha1": git_text(
                "rev-parse", f"{harness_commit}:{harness_path}"
            ),
            "scientific_harness_commit": harness_commit,
            "scientific_run_commit": run_commit,
            "scientific_run_index_blob_sha1": git_text("rev-parse", f"{run_commit}:{index_path}"),
            "scientific_run_index_sha256": digest(TARGET / "evidence-index.json"),
        },
    )
    print(canonical({"result": "ISSUE_1467_PROVENANCE_SEALED"}).decode().strip())


def authenticate_scientific_provenance() -> dict[str, str]:
    provenance = load_json(TARGET / "scientific-provenance.json")
    harness = provenance["scientific_harness_commit"]
    run_commit = provenance["scientific_run_commit"]
    harness_path = "research/issue_1467_semantic_recovery.py"
    index_path = "research/artifacts/issue-1467-semantic-recovery-v1/evidence-index.json"
    if (
        git_text("rev-parse", f"{harness}^") != BASELINE
        or git_text("rev-parse", f"{run_commit}^") != harness
        or git_text("rev-parse", f"{harness}:{harness_path}")
        != provenance["scientific_harness_blob_sha1"]
        or git_text("rev-parse", f"{run_commit}:{index_path}")
        != provenance["scientific_run_index_blob_sha1"]
        or digest(TARGET / "evidence-index.json") != provenance["scientific_run_index_sha256"]
    ):
        raise RuntimeError("SCIENTIFIC_PROVENANCE")
    return provenance


def preserve() -> dict[str, Any]:
    preflight(active=False, exact_main=False, source_checkout=False)
    verify_index(TARGET, "evidence-index.json")
    provenance = authenticate_scientific_provenance()
    terminal = load_json(TARGET / "terminal-summary.json")
    custody = load_json(TARGET / "training-custody.json")
    zero = load_json(TARGET / "zero-effects.json")
    exactness = load_json(TARGET / "exactness-record.json")["rows"]
    proposals = load_json(TARGET / "concept-proposals.json")["rows"]
    facts = load_json(TARGET / "structural-facts.json")["rows"]
    hypotheses = load_json(TARGET / "hypothesis-ledger.json")
    candidates = load_json(TARGET / "candidate-ledger.json")["rows"]
    pair_rows = load_json(TARGET / "pair-execution-record.json")["rows"]
    if (
        terminal.get("analysis_runs") != 1
        or terminal.get("analysis_retries") != 0
        or terminal.get("classified_tasks") != 12
        or terminal.get("missing_tasks") != 0
        or terminal.get("duplicate_tasks") != 0
        or terminal.get("unresolved_tasks") != 0
        or terminal.get("silent_tasks") != 0
        or terminal.get("consolidation_passes") != 1
        or terminal.get("training_prefix_opens") != 12
        or any(value != 0 for value in zero.values())
    ):
        raise RuntimeError("PRESERVATION_TERMINAL")
    if (
        custody.get("training_prefix_opens") != 12
        or custody.get("issue_1458_source_task_reopens") != 0
        or custody.get("development_test_input_bytes_read") != 0
        or custody.get("development_test_output_bytes_read") != 0
        or custody.get("protected_bytes_read") != 0
    ):
        raise RuntimeError("PRESERVATION_CUSTODY")
    if (
        len(exactness) != 12
        or {row["task"] for row in exactness} != set(TASKS)
        or len(facts) != 12
        or hypotheses.get("facts_stored_separately") is not True
    ):
        raise RuntimeError("PRESERVATION_ANALYSIS_CARDINALITY")
    candidate_keys = [(row["task"], row["candidate_identity"]) for row in candidates]
    if len(candidate_keys) != len(set(candidate_keys)):
        raise RuntimeError("PRESERVATION_CANDIDATE_DUPLICATE")
    expected_counts = {row["path"]: row["training_pair_count"] for row in custody["rows"]}
    expected_pair_keys = {
        (task, candidate, pair)
        for task, candidate in candidate_keys
        for pair in range(expected_counts[task])
    }
    actual_pair_keys = [(row["task"], row["candidate_identity"], row["pair"]) for row in pair_rows]
    if (
        len(actual_pair_keys) != len(set(actual_pair_keys))
        or set(actual_pair_keys) != expected_pair_keys
    ):
        raise RuntimeError("PRESERVATION_PAIR_COVERAGE")
    for proposal in proposals:
        validate_proposal(proposal)
    if len(proposals) > MAX_CROSS_TASK_CONCEPTS:
        raise RuntimeError("PRESERVATION_PROPOSAL_BUDGET")
    return {
        "analysis_retries": 0,
        "analysis_runs": 1,
        "classified_tasks": 12,
        "consolidation_passes": 1,
        "protected_accesses": 0,
        "result": "PASS",
        "source_task_reopens": 0,
        "test_input_accesses": 0,
        "test_output_accesses": 0,
        "training_prefix_opens": 12,
        **provenance,
    }


def publish() -> None:
    preservation = preserve()
    commands = (
        (
            "python",
            "-m",
            "ruff",
            "check",
            "research/issue_1467_semantic_recovery.py",
            "tests/research/test_issue_1467_semantic_recovery.py",
        ),
        (
            "python",
            "-m",
            "pytest",
            "tests/research/test_issue_1467_semantic_recovery.py",
            "-q",
        ),
        ("python", "-m", "pytest", "-q"),
    )
    environment = {**os.environ, "PYTHONPATH": "src;."}
    rows = []
    for command in commands:
        result = subprocess.run(
            command,
            cwd=ENGINE,
            capture_output=True,
            text=True,
            env=environment,
            check=False,
        )
        rows.append(
            {
                "command": list(command),
                "returncode": result.returncode,
                "stderr_sha256": sha256_bytes(result.stderr.encode()),
                "stdout": result.stdout.strip(),
                "stdout_sha256": sha256_bytes(result.stdout.encode()),
            }
        )
    if any(row["returncode"] for row in rows):
        raise RuntimeError("PUBLICATION_VALIDATION")
    write_json(
        "preservation-record.json",
        {"post_scientific_run": preservation, "result": "PASS"},
    )
    write_json(
        "validation-record.json",
        {
            "analysis_reruns": 0,
            "result": "PASS",
            "rows": rows,
            "training_prefix_reopens": 0,
        },
    )
    write_json(
        "publication-evidence-index.json",
        evidence_index({"publication-evidence-index.json"}),
    )
    verify_index(TARGET, "publication-evidence-index.json")
    print(
        canonical(
            {
                "postpublication_preservation": preserve()["result"],
                "publication_evidence_index": digest(TARGET / "publication-evidence-index.json"),
                "result": "ISSUE_1467_PUBLICATION_PASS",
                "validation": "PASS",
            }
        )
        .decode()
        .strip()
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "mode", choices=("qualify", "preflight", "run", "seal", "preserve", "publish")
    )
    arguments = parser.parse_args()
    actions: dict[str, Callable[[], Any]] = {
        "qualify": lambda: print(canonical(qualify()).decode().strip()),
        "preflight": lambda: print(
            canonical(
                {
                    "authority": preflight(active=True, exact_main=True, source_checkout=True)[0],
                    "result": "ISSUE_1467_PREFLIGHT_PASS",
                }
            )
            .decode()
            .strip()
        ),
        "run": run,
        "seal": seal,
        "preserve": lambda: print(canonical(preserve()).decode().strip()),
        "publish": publish,
    }
    actions[arguments.mode]()


if __name__ == "__main__":
    main()
