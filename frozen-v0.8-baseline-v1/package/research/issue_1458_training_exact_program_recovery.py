"""Issue #1458 bounded training-only exact-program recovery sprint."""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import time
from typing import Any, Iterable, Literal

from arc_skill_engine._internal.development_vocabulary_v4 import (
    Connectivity,
    Direction,
    directed_ray_to_boundary,
    hollow_component_interior,
)
from research.issue_1450_high_leverage_vocabulary_tranche import read_training_only
from research.issue_1456_six_concept_core import (
    Authority,
    background,
    exact_color,
    grid_tokens,
    mask_points,
    monochrome_components,
    runtime_grid,
    runtime_mask,
)


ISSUE = 1458
OWNER = "moflaherty"
SELECTION = (
    "AUTHORIZE ISSUE 1458 CONCEPTARC DIRECTED-RAY AND HOLLOW-INTERIOR "
    "TRAINING-EXACT PROGRAM RECOVERY SPRINT \u2014 OPTION_1"
)
BASELINE = "251f51b1aa997192b3411412240418fed58fff2a"
ENGINE = Path(__file__).resolve().parents[1]
SOURCE = Path(r"C:\tmp\arc-skill-engine-issue-1431-conceptarc-development-v1\development")
TARGET = ENGINE / "research/artifacts/issue-1458-conceptarc-program-recovery-v1"
ISSUE_1456 = ENGINE / "research/artifacts/issue-1456-conceptarc-six-concept-core-v1"
TASKS = (
    "corpus/ExtendToBoundary/ExtendToBoundary5.json",
    "corpus/ExtendToBoundary/ExtendToBoundary1.json",
    "corpus/FilledNotFilled/FilledNotFilled2.json",
    "corpus/FilledNotFilled/FilledNotFilled3.json",
)
EXPECTED_1456 = {
    "evidence-index.json": "77c1073145adc9cc2ab1fb793a35ec9036a2cb217d906f85e7d7092f441bcd6f",
    "publication-evidence-index.json": "5f790a11f567a7d9408dbbc046b9c1068c7cc6c9be02a31c1dd2ff88c2f5d28a",
    "cross-task-utility-matrix.json": "976904794eb286a56392ec985671ce0aee4909aab6c00c837ca0df558e04fce2",
    "lifecycle-ledger.json": "b1465892ed022661c9afff4e487eca15c640ab1d73bedbabfa61dbe15098f081",
    "unit-qualification.json": "bfd03d3dd2d381ddc51b23008468175e73b1e8fd5fc708fbc3863649d2e19b97",
    "terminal-summary.json": "9d05dd5ed8ce11c1468cbaa3d632d73d162fa50ffc5b81b3abe4268fc20fc064",
}
VERIFIED_CONCEPTS = (
    "ARC.MACRO.DIRECTED_RAY_TO_BOUNDARY.V0",
    "ARC.SCENE.HOLLOW_COMPONENT_INTERIOR.V0",
)
EXCLUDED_CONCEPTS = (
    "ARC.CONTROL.SORT_OBJECTS_BY_RELATIONAL_KEY.V0",
    "ARC.SCENE.MULTICOLOR_OBJECT_PARTITION.V0",
    "ARC.SCENE.OCCLUSION_LAYER_ORDER.V0",
    "ARC.SCENE.REGION_ON_DIRECTED_SIDE.V0",
)
MAX_CANDIDATES = 1024
MAX_DEPTH = 6
TASK_SECONDS = 60.0
REQUIRED_LABELS = {
    "DECISION_REQUIRED",
    "blocked",
    "codex-ready",
    "decision",
    "research",
}


Grid = list[list[int]]
ProgramFamily = Literal["directed_ray", "hollow_interior"]


def canonical(value: object) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        + "\n"
    ).encode("utf-8")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def digest(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(name: str, value: object) -> None:
    (TARGET / name).write_bytes(canonical(value))


def git_text(*arguments: str) -> str:
    return subprocess.run(
        ("git", *arguments),
        cwd=ENGINE,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def verify_index(root: Path, name: str) -> None:
    index = load_json(root / name)
    if index.get("self_excluding") is not True or index.get("verification_errors") != 0:
        raise RuntimeError(f"INDEX_SCHEMA:{name}")
    for row in index["rows"]:
        path = root / row["path"]
        if path.stat().st_size != row["bytes"] or digest(path) != row["sha256"]:
            raise RuntimeError(f"INDEX_MEMBER:{name}:{row['path']}")


def authenticate() -> dict[str, Any]:
    issue = json.loads(
        subprocess.run(
            (
                "gh",
                "issue",
                "view",
                str(ISSUE),
                "--repo",
                "moflaherty/arc-skill-engine",
                "--json",
                "state,labels,comments",
            ),
            check=True,
            capture_output=True,
        ).stdout.decode("utf-8")
    )
    labels = {row["name"] for row in issue["labels"]}
    matches = [row for row in issue["comments"] if row["body"] == SELECTION]
    if issue["state"] != "OPEN" or not REQUIRED_LABELS <= labels:
        raise RuntimeError("ISSUE_AUTHORITY")
    if (
        len(matches) != 1
        or matches[0]["author"]["login"] != OWNER
        or matches[0].get("authorAssociation") != "OWNER"
        or matches[0]["body"].count("\u2014") != 1
    ):
        raise RuntimeError("OWNER_SELECTION")
    head = git_text("rev-parse", "HEAD")
    if (
        subprocess.run(
            ("git", "merge-base", "--is-ancestor", BASELINE, head),
            cwd=ENGINE,
            check=False,
        ).returncode
        != 0
    ):
        raise RuntimeError("BASELINE_NOT_ANCESTOR")
    for name, expected in EXPECTED_1456.items():
        if digest(ISSUE_1456 / name) != expected:
            raise RuntimeError(f"PREDECESSOR_IDENTITY:{name}")
    verify_index(ISSUE_1456, "evidence-index.json")
    verify_index(ISSUE_1456, "publication-evidence-index.json")
    lifecycle = {
        row["namespaced_id"]: row["lifecycle"]
        for row in load_json(ISSUE_1456 / "lifecycle-ledger.json")["rows"]
    }
    if any(lifecycle.get(name) != "UNIT_VERIFIED" for name in VERIFIED_CONCEPTS):
        raise RuntimeError("VERIFIED_CONCEPT_LIFECYCLE")
    if any(
        lifecycle.get(name) != "PROPOSED_WITH_NEGATIVE_EVIDENCE"
        for name in EXCLUDED_CONCEPTS
    ):
        raise RuntimeError("EXCLUDED_CONCEPT_LIFECYCLE")
    return {
        "authority_issue": ISSUE,
        "baseline_commit": BASELINE,
        "engine_commit": head,
        "labels": sorted(labels),
        "owner": OWNER,
        "selection": SELECTION,
        "selection_comment_id": matches[0]["id"],
        "task_allowlist": list(TASKS),
        "verified_concepts": list(VERIFIED_CONCEPTS),
        "excluded_concepts": list(EXCLUDED_CONCEPTS),
    }


def source_path(corpus_path: str) -> Path:
    relative = PurePosixPath(corpus_path)
    if relative.is_absolute() or relative.parts[0] != "corpus" or ".." in relative.parts:
        raise RuntimeError(f"SOURCE_PATH:{corpus_path}")
    destination = SOURCE.joinpath(*relative.parts[1:]).resolve()
    if SOURCE.resolve() not in destination.parents:
        raise RuntimeError(f"SOURCE_ESCAPE:{corpus_path}")
    return destination


@dataclass(frozen=True, slots=True)
class RelationalProgram:
    """One task-agnostic, non-emitting program in the closed Issue #1458 grammar."""

    family: ProgramFamily
    selector: str
    transform: str
    connectivity: int | None = None
    direction_policy: str | None = None
    include_source: bool | None = None
    include_boundary: bool | None = None
    depth: int = 5

    def __post_init__(self) -> None:
        if self.depth > MAX_DEPTH:
            raise ValueError("program depth exceeds the approved ceiling")
        if self.family == "directed_ray":
            if self.connectivity is not None or self.direction_policy is None:
                raise ValueError("directed-ray program fields are inconsistent")
            if type(self.include_source) is not bool or type(self.include_boundary) is not bool:
                raise TypeError("directed-ray endpoint policies must be exact booleans")
        elif self.family == "hollow_interior":
            if self.connectivity not in (4, 8) or self.direction_policy is not None:
                raise ValueError("hollow-interior program fields are inconsistent")
            if self.include_source is not None or self.include_boundary is not None:
                raise ValueError("hollow-interior programs have no ray endpoint policies")
        else:
            raise ValueError("unknown program family")

    @property
    def identity(self) -> str:
        return sha256_bytes(canonical(asdict(self)))

    @property
    def description_length(self) -> int:
        return len(canonical(asdict(self)))


@dataclass(slots=True)
class Scene:
    raw: Grid
    grid: Any
    background: int
    components: list[dict[str, Any]]
    component_masks: tuple[Any, ...]
    interiors: dict[tuple[int, int], frozenset[tuple[int, int]]]


def _unique_index(indexes: Iterable[int]) -> int:
    values = tuple(indexes)
    if len(values) != 1:
        raise ValueError("relational selector is not unique")
    return values[0]


def build_scene(rows: Grid, token: object) -> Scene:
    grid = runtime_grid(rows, token)
    components = monochrome_components(rows)
    masks = tuple(
        runtime_mask(grid, component["cells"], (token, "component", index))
        for index, component in enumerate(components)
    )
    interiors: dict[tuple[int, int], frozenset[tuple[int, int]]] = {}
    for index, mask in enumerate(masks):
        for connectivity in Connectivity:
            interior = hollow_component_interior(
                grid,
                mask,
                connectivity,
                Authority((token, "interior", index, connectivity.value)),
            )
            interiors[index, connectivity.value] = frozenset(mask_points(interior))
    return Scene(rows, grid, background(rows), components, masks, interiors)


def select_component(scene: Scene, selector: str, connectivity: int) -> int:
    indexes = tuple(range(len(scene.components)))
    if selector == "unique_component":
        return _unique_index(indexes)
    if selector == "unique_solid":
        return _unique_index(
            index for index in indexes if not scene.interiors[index, connectivity]
        )
    if selector == "unique_hollow":
        return _unique_index(
            index for index in indexes if scene.interiors[index, connectivity]
        )
    if selector == "unique_max_area":
        extreme = max(component["area"] for component in scene.components)
        return _unique_index(
            index
            for index, component in enumerate(scene.components)
            if component["area"] == extreme
        )
    if selector == "unique_min_area":
        extreme = min(component["area"] for component in scene.components)
        return _unique_index(
            index
            for index, component in enumerate(scene.components)
            if component["area"] == extreme
        )
    if selector == "unique_max_interior":
        sizes = [len(scene.interiors[index, connectivity]) for index in indexes]
        extreme = max(sizes)
        if extreme == 0:
            raise ValueError("no nonempty interior")
        return _unique_index(index for index, size in enumerate(sizes) if size == extreme)
    raise ValueError(f"unknown component selector: {selector}")


def anchor_points(component: dict[str, Any], transform: str) -> tuple[tuple[int, int], ...]:
    cells = tuple(component["cells"])
    selected = set(cells)
    r0, r1, c0, c1 = component["bounds"]
    center_rows = {value for value in range(r0, r1) if 2 * value in (r0 + r1 - 2, r0 + r1 - 1)}
    center_columns = {
        value for value in range(c0, c1) if 2 * value in (c0 + c1 - 2, c0 + c1 - 1)
    }
    predicates = {
        "all": lambda point: True,
        "center_cells": lambda point: point[0] in center_rows and point[1] in center_columns,
        "center_row": lambda point: point[0] in center_rows,
        "center_column": lambda point: point[1] in center_columns,
        "top_edge": lambda point: point[0] == r0,
        "bottom_edge": lambda point: point[0] == r1 - 1,
        "left_edge": lambda point: point[1] == c0,
        "right_edge": lambda point: point[1] == c1 - 1,
        "corners": lambda point: point[0] in (r0, r1 - 1)
        and point[1] in (c0, c1 - 1),
    }
    if transform not in predicates:
        raise ValueError(f"unknown anchor transform: {transform}")
    result = tuple(sorted(point for point in selected if predicates[transform](point)))
    if not result:
        raise ValueError("relational anchor transform produced an empty mask")
    return result


STATIC_DIRECTIONS: dict[str, tuple[Direction, ...]] = {
    **{f"fixed_{direction.value}": (direction,) for direction in Direction},
    "cardinal_all": (Direction.UP, Direction.RIGHT, Direction.DOWN, Direction.LEFT),
    "diagonal_all": (
        Direction.UP_RIGHT,
        Direction.DOWN_RIGHT,
        Direction.DOWN_LEFT,
        Direction.UP_LEFT,
    ),
    "horizontal_pair": (Direction.RIGHT, Direction.LEFT),
    "vertical_pair": (Direction.UP, Direction.DOWN),
    "main_diagonal_pair": (Direction.DOWN_RIGHT, Direction.UP_LEFT),
    "anti_diagonal_pair": (Direction.UP_RIGHT, Direction.DOWN_LEFT),
    "all_eight": tuple(Direction),
}


def directions_for(
    scene: Scene, component: dict[str, Any], policy: str
) -> tuple[Direction, ...]:
    if policy in STATIC_DIRECTIONS:
        return STATIC_DIRECTIONS[policy]
    r0, r1, c0, c1 = component["bounds"]
    distances = {
        Direction.UP: r0,
        Direction.RIGHT: len(scene.raw[0]) - c1,
        Direction.DOWN: len(scene.raw) - r1,
        Direction.LEFT: c0,
    }
    if policy in ("nearest_cardinal", "nearest_cardinal_unique"):
        extreme = min(distances.values())
    elif policy in ("farthest_cardinal", "farthest_cardinal_unique"):
        extreme = max(distances.values())
    elif policy == "along_major_axis":
        height, width = r1 - r0, c1 - c0
        if height == width:
            raise ValueError("component has no unique major axis")
        return (
            (Direction.UP, Direction.DOWN)
            if height > width
            else (Direction.RIGHT, Direction.LEFT)
        )
    elif policy == "along_minor_axis":
        height, width = r1 - r0, c1 - c0
        if height == width:
            raise ValueError("component has no unique minor axis")
        return (
            (Direction.RIGHT, Direction.LEFT)
            if height > width
            else (Direction.UP, Direction.DOWN)
        )
    else:
        raise ValueError(f"unknown direction policy: {policy}")
    selected = tuple(direction for direction, distance in distances.items() if distance == extreme)
    if policy.endswith("_unique") and len(selected) != 1:
        raise ValueError("boundary relation is not unique")
    return selected


def _bbox(points: Iterable[tuple[int, int]]) -> tuple[int, int, int, int]:
    values = tuple(points)
    if not values:
        raise ValueError("bounding box requires nonempty points")
    rows = [row for row, _ in values]
    columns = [column for _, column in values]
    return min(rows), max(rows) + 1, min(columns), max(columns) + 1


def _crop(rows: Grid, bounds: tuple[int, int, int, int]) -> Grid:
    r0, r1, c0, c1 = bounds
    if r0 >= r1 or c0 >= c1:
        raise ValueError("crop bounds are empty")
    return [row[c0:c1] for row in rows[r0:r1]]


def execute_hollow(program: RelationalProgram, scene: Scene) -> Grid:
    assert program.connectivity is not None
    index = select_component(scene, program.selector, program.connectivity)
    component = scene.components[index]
    component_points = set(component["cells"])
    interior_points = set(scene.interiors[index, program.connectivity])
    component_bounds = component["bounds"]
    if program.transform.startswith("interior_bbox"):
        bounds = _bbox(interior_points)
    else:
        bounds = component_bounds
    r0, r1, c0, c1 = bounds
    if program.transform == "component_bbox_blank":
        return [[scene.background for _ in range(c0, c1)] for _ in range(r0, r1)]
    if program.transform == "component_bbox_original":
        return _crop(scene.raw, component_bounds)
    if program.transform == "component_bbox_component_only":
        return [
            [
                scene.raw[row][column]
                if (row, column) in component_points
                else scene.background
                for column in range(c0, c1)
            ]
            for row in range(r0, r1)
        ]
    if program.transform == "component_bbox_interior_original":
        return [
            [
                scene.raw[row][column]
                if (row, column) in interior_points
                else scene.background
                for column in range(c0, c1)
            ]
            for row in range(r0, r1)
        ]
    if program.transform == "component_bbox_without_component":
        return [
            [
                scene.raw[row][column]
                if (row, column) not in component_points
                else scene.background
                for column in range(c0, c1)
            ]
            for row in range(r0, r1)
        ]
    if program.transform == "component_bbox_filled":
        return [[component["color"] for _ in range(c0, c1)] for _ in range(r0, r1)]
    if program.transform == "interior_bbox_original":
        return _crop(scene.raw, bounds)
    if program.transform == "interior_bbox_blank":
        return [[scene.background for _ in range(c0, c1)] for _ in range(r0, r1)]
    if program.transform == "interior_bbox_component_color":
        return [[component["color"] for _ in range(c0, c1)] for _ in range(r0, r1)]
    if program.transform == "interior_bbox_masked_original":
        return [
            [
                scene.raw[row][column]
                if (row, column) in interior_points
                else scene.background
                for column in range(c0, c1)
            ]
            for row in range(r0, r1)
        ]
    raise ValueError(f"unknown hollow transform: {program.transform}")


def execute_ray(program: RelationalProgram, scene: Scene, token: object) -> Grid:
    index = select_component(scene, program.selector, 4)
    component = scene.components[index]
    anchors = anchor_points(component, program.transform)
    colors = {scene.raw[row][column] for row, column in component["cells"]}
    if len(colors) != 1:
        raise ValueError("ray component is not monochrome")
    assert program.direction_policy is not None
    directions = directions_for(scene, component, program.direction_policy)
    anchor_mask = runtime_mask(scene.grid, anchors, (token, "anchors", program.identity))
    rendered = directed_ray_to_boundary(
        scene.grid,
        anchor_mask,
        directions,
        exact_color(scene.grid, next(iter(colors))),
        bool(program.include_source),
        bool(program.include_boundary),
        Authority((token, "ray", program.identity)),
    )
    return grid_tokens(rendered)


def execute_program(program: RelationalProgram, scene: Scene, token: object) -> Grid:
    if program.family == "hollow_interior":
        return execute_hollow(program, scene)
    return execute_ray(program, scene, token)


def program_grammar() -> tuple[RelationalProgram, ...]:
    programs: list[RelationalProgram] = []
    hollow_selectors = (
        "unique_hollow",
        "unique_solid",
        "unique_max_interior",
        "unique_max_area",
        "unique_min_area",
    )
    hollow_transforms = (
        "component_bbox_blank",
        "component_bbox_original",
        "component_bbox_component_only",
        "component_bbox_interior_original",
        "component_bbox_without_component",
        "component_bbox_filled",
        "interior_bbox_original",
        "interior_bbox_blank",
        "interior_bbox_component_color",
        "interior_bbox_masked_original",
    )
    for selector in hollow_selectors:
        for connectivity in (4, 8):
            for transform in hollow_transforms:
                programs.append(
                    RelationalProgram(
                        "hollow_interior",
                        selector,
                        transform,
                        connectivity=connectivity,
                    )
                )
    anchor_transforms = (
        "all",
        "center_cells",
        "center_row",
        "center_column",
        "top_edge",
        "bottom_edge",
        "left_edge",
        "right_edge",
        "corners",
    )
    direction_policies = tuple(STATIC_DIRECTIONS) + (
        "nearest_cardinal",
        "nearest_cardinal_unique",
        "farthest_cardinal",
        "farthest_cardinal_unique",
        "along_major_axis",
        "along_minor_axis",
    )
    for selector in ("unique_component", "unique_max_area"):
        endpoint_policies = (
            ((True, True), (False, True), (True, False), (False, False))
            if selector == "unique_component"
            else ((True, True),)
        )
        for include_source, include_boundary in endpoint_policies:
            for transform in anchor_transforms:
                for direction_policy in direction_policies:
                    programs.append(
                        RelationalProgram(
                            "directed_ray",
                            selector,
                            transform,
                            direction_policy=direction_policy,
                            include_source=include_source,
                            include_boundary=include_boundary,
                        )
                    )
                    if len(programs) == MAX_CANDIDATES:
                        return tuple(programs)
    return tuple(programs)


def mismatch(predicted: Grid, expected: Grid) -> dict[str, Any] | None:
    predicted_shape = (
        len(predicted),
        len(predicted[0]) if predicted and predicted[0] else 0,
    )
    expected_shape = (len(expected), len(expected[0]))
    if predicted_shape != expected_shape:
        return {
            "kind": "shape",
            "predicted": list(predicted_shape),
            "expected": list(expected_shape),
        }
    differences = [
        (row, column)
        for row in range(expected_shape[0])
        for column in range(expected_shape[1])
        if predicted[row][column] != expected[row][column]
    ]
    if differences:
        first = differences[0]
        return {
            "difference_count": len(differences),
            "expected": expected[first[0]][first[1]],
            "first_relational_position": list(first),
            "kind": "cells",
            "predicted": predicted[first[0]][first[1]],
        }
    return None


@dataclass(slots=True)
class Evaluation:
    prediction: Grid | None
    error: str | None


def evaluate_task(
    path: str,
    pairs: list[dict[str, Any]],
    programs: tuple[RelationalProgram, ...],
) -> dict[str, Any]:
    started = time.monotonic()
    deadline = started + TASK_SECONDS
    scenes = [build_scene(pair["input"], (path, "scene", index)) for index, pair in enumerate(pairs)]
    cache: dict[tuple[int, int], Evaluation] = {}
    pair_executions = 0

    def evaluate(program_index: int, pair_index: int) -> Evaluation:
        nonlocal pair_executions
        key = program_index, pair_index
        if key in cache:
            return cache[key]
        if time.monotonic() > deadline:
            raise TimeoutError("task wall-time budget exhausted")
        pair_executions += 1
        try:
            prediction = execute_program(
                programs[program_index],
                scenes[pair_index],
                (path, "candidate", program_index, "pair", pair_index),
            )
            result = Evaluation(prediction, None)
        except (AssertionError, IndexError, KeyError, TypeError, ValueError) as error:
            result = Evaluation(None, f"{type(error).__name__}:{error}")
        cache[key] = result
        return result

    exact_indexes: list[int] = []
    candidate_rows = []
    timed_out = False
    for program_index, program in enumerate(programs):
        first_failure: dict[str, Any] | None = None
        try:
            for pair_index, pair in enumerate(pairs):
                result = evaluate(program_index, pair_index)
                if result.error is not None:
                    first_failure = {
                        "error": result.error,
                        "kind": "inapplicable",
                        "pair": pair_index,
                    }
                    break
                assert result.prediction is not None
                diagnostic = mismatch(result.prediction, pair["output"])
                if diagnostic is not None:
                    first_failure = {**diagnostic, "pair": pair_index}
                    break
        except TimeoutError:
            timed_out = True
            break
        if first_failure is None:
            exact_indexes.append(program_index)
        candidate_rows.append(
            {
                "candidate_index": program_index,
                "first_failure": first_failure,
                "program_identity": program.identity,
                "training_exact": first_failure is None,
            }
        )

    leave_one_out = []
    if not timed_out and exact_indexes:
        for held_out in range(len(pairs)):
            prediction_classes: dict[str, dict[str, Any]] = {}
            survivor_count = 0
            try:
                for program_index, program in enumerate(programs):
                    reconstructs = True
                    for pair_index, pair in enumerate(pairs):
                        if pair_index == held_out:
                            continue
                        result = evaluate(program_index, pair_index)
                        if result.error is not None or result.prediction != pair["output"]:
                            reconstructs = False
                            break
                    if not reconstructs:
                        continue
                    survivor_count += 1
                    result = evaluate(program_index, held_out)
                    if result.error is not None or result.prediction is None:
                        identity = sha256_bytes(canonical({"error": result.error}))
                        row = {
                            "error": result.error,
                            "matches_expected": False,
                            "programs": [],
                        }
                    else:
                        identity = sha256_bytes(canonical(result.prediction))
                        row = {
                            "error": None,
                            "matches_expected": result.prediction == pairs[held_out]["output"],
                            "programs": [],
                        }
                    prediction_classes.setdefault(identity, row)["programs"].append(
                        program.identity
                    )
            except TimeoutError:
                timed_out = True
                break
            leave_one_out.append(
                {
                    "held_out_pair": held_out,
                    "prediction_class_count": len(prediction_classes),
                    "prediction_classes": [
                        {
                            "identity": identity,
                            "matches_expected": row["matches_expected"],
                            "program_count": len(row["programs"]),
                        }
                        for identity, row in sorted(prediction_classes.items())
                    ],
                    "reconstruction_survivors": survivor_count,
                }
            )

    stable = bool(exact_indexes) and not timed_out and all(
        row["prediction_class_count"] == 1
        and row["prediction_classes"][0]["matches_expected"]
        for row in leave_one_out
    )
    if timed_out:
        disposition = "TIMED_OUT"
    elif not exact_indexes:
        disposition = "EXHAUSTED"
    elif stable:
        disposition = "TRAINING_EXACT_STABLE_PROGRAM_PROPOSED"
    else:
        disposition = "TRAINING_EXACT_AMBIGUOUS_PROGRAMS_QUARANTINED"
    exact_programs = sorted(
        (programs[index] for index in exact_indexes),
        key=lambda program: (program.description_length, program.identity),
    )
    return {
        "candidate_pair_executions": pair_executions,
        "candidate_rows": candidate_rows,
        "candidates_completed": len(candidate_rows),
        "candidates_generated": len(programs),
        "disposition": disposition,
        "elapsed_seconds": round(time.monotonic() - started, 6),
        "exact_program_count": len(exact_programs),
        "exact_programs": [
            {
                **asdict(program),
                "description_length": program.description_length,
                "program_identity": program.identity,
            }
            for program in exact_programs
        ],
        "leave_one_out": leave_one_out,
        "path": path,
        "stable": stable,
        "timed_out": timed_out,
        "training_pair_count": len(pairs),
    }


def _evidence_index(excluded: set[str]) -> dict[str, Any]:
    rows = []
    for path in sorted(TARGET.iterdir()):
        if path.is_file() and path.name not in excluded:
            rows.append(
                {
                    "bytes": path.stat().st_size,
                    "path": path.name,
                    "sha256": digest(path),
                }
            )
    return {
        "rows": rows,
        "self_excluding": True,
        "verification_errors": 0,
    }


def run() -> None:
    authority = authenticate()
    if TARGET.exists():
        raise RuntimeError("EVIDENCE_ROOT_ALREADY_EXISTS")
    custody_by_path = {
        row["path"]: row
        for row in load_json(ISSUE_1456 / "training-custody.json")["rows"]
    }
    if set(TASKS) - set(custody_by_path):
        raise RuntimeError("TASK_CUSTODY_SCOPE")
    for path in TASKS:
        member = custody_by_path[path]
        source = source_path(path)
        if not source.is_file() or source.stat().st_size != (
            member["training_prefix_bytes_read"] + member["test_suffix_bytes_unread"]
        ):
            raise RuntimeError(f"SOURCE_METADATA:{path}")
    programs = program_grammar()
    if len(programs) > MAX_CANDIDATES or len({row.identity for row in programs}) != len(programs):
        raise RuntimeError("GRAMMAR_CARDINALITY")
    if any(program.depth > MAX_DEPTH for program in programs):
        raise RuntimeError("GRAMMAR_DEPTH")
    TARGET.mkdir(parents=False)
    write_json("authority-authentication.json", authority)
    write_json(
        "grammar-record.json",
        {
            "candidate_ceiling": MAX_CANDIDATES,
            "candidate_count": len(programs),
            "composition_depth_ceiling": MAX_DEPTH,
            "families": sorted({program.family for program in programs}),
            "fixed_coordinates": 0,
            "group_dispatch": 0,
            "known_answers": 0,
            "output_shape_memorization": 0,
            "programs": [
                {**asdict(program), "program_identity": program.identity}
                for program in programs
            ],
            "task_dispatch": 0,
            "test_values": 0,
        },
    )
    write_json(
        "training-prefix-boundary-marker.json",
        {
            **authority,
            "candidate_ceiling_per_task": MAX_CANDIDATES,
            "development_test_access_authorized": False,
            "per_task_seconds": TASK_SECONDS,
            "protected_access_authorized": False,
            "scientific_run_ceiling": 1,
            "task_count": len(TASKS),
            "training_prefix_open_ceiling": len(TASKS),
        },
    )
    pairs_by_path: dict[str, list[dict[str, Any]]] = {}
    custody_rows = []
    for path in TASKS:
        member = custody_by_path[path]
        pairs, bytes_read, prefix_sha256 = read_training_only(source_path(path))
        if (
            bytes_read != member["training_prefix_bytes_read"]
            or prefix_sha256 != member["training_prefix_sha256"]
            or len(pairs) != member["training_pair_count"]
        ):
            raise RuntimeError(f"TRAINING_CUSTODY:{path}")
        pairs_by_path[path] = pairs
        custody_rows.append(
            {
                "path": path,
                "test_suffix_bytes_unread": member["test_suffix_bytes_unread"],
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
            "protected_bytes_read": 0,
            "rows": custody_rows,
            "training_prefix_opens": len(custody_rows),
        },
    )
    results = [evaluate_task(path, pairs_by_path[path], programs) for path in TASKS]
    candidate_rows = [
        {
            "candidate_pair_executions": row["candidate_pair_executions"],
            "candidate_rows": row["candidate_rows"],
            "candidates_completed": row["candidates_completed"],
            "candidates_generated": row["candidates_generated"],
            "path": row["path"],
        }
        for row in results
    ]
    write_json("candidate-mismatch-ledger.json", {"task_rows": candidate_rows})
    write_json(
        "exactness-record.json",
        {
            "task_rows": [
                {
                    "disposition": row["disposition"],
                    "exact_program_count": row["exact_program_count"],
                    "exact_programs": row["exact_programs"],
                    "path": row["path"],
                    "training_pair_count": row["training_pair_count"],
                }
                for row in results
            ]
        },
    )
    write_json(
        "leave-one-out-record.json",
        {
            "task_rows": [
                {"leave_one_out": row["leave_one_out"], "path": row["path"]}
                for row in results
            ]
        },
    )
    write_json(
        "ambiguity-record.json",
        {
            "task_rows": [
                {
                    "exact_program_count": row["exact_program_count"],
                    "path": row["path"],
                    "stable": row["stable"],
                    "terminal_prediction_class_counts": [
                        fold["prediction_class_count"] for fold in row["leave_one_out"]
                    ],
                }
                for row in results
            ]
        },
    )
    proposals = []
    for row in results:
        if row["disposition"] != "TRAINING_EXACT_STABLE_PROGRAM_PROPOSED":
            continue
        selected = row["exact_programs"][0]
        proposals.append(
            {
                "admission_authorized": False,
                "corpus_insertion_authorized": False,
                "default_solver_integration_authorized": False,
                "lifecycle": "PROPOSED",
                "path": row["path"],
                "program": selected,
                "runtime_emission_authorized": False,
                "test_prediction_authorized": False,
            }
        )
    write_json("program-proposals.json", {"rows": proposals})
    write_json(
        "negative-results.json",
        {
            "rows": [
                {
                    "disposition": row["disposition"],
                    "exact_program_count": row["exact_program_count"],
                    "path": row["path"],
                    "timed_out": row["timed_out"],
                }
                for row in results
                if row["disposition"]
                != "TRAINING_EXACT_STABLE_PROGRAM_PROPOSED"
            ]
        },
    )
    counts = {disposition: 0 for disposition in (
        "TRAINING_EXACT_STABLE_PROGRAM_PROPOSED",
        "TRAINING_EXACT_AMBIGUOUS_PROGRAMS_QUARANTINED",
        "EXHAUSTED",
        "TIMED_OUT",
        "ONTOLOGY_DECISION_REQUIRED",
    )}
    for row in results:
        counts[row["disposition"]] += 1
    write_json(
        "zero-effects.json",
        {
            "admitted_vocabulary_changes": 0,
            "corpus_insertions": 0,
            "default_solver_integrations": 0,
            "experiment_split_changes": 0,
            "hosted_model_calls": 0,
            "paper_claim_changes": 0,
            "protected_accesses": 0,
            "public_api_changes": 0,
            "runtime_emissions": 0,
            "test_input_accesses": 0,
            "test_output_accesses": 0,
        },
    )
    write_json(
        "terminal-summary.json",
        {
            "candidate_ceiling_per_task": MAX_CANDIDATES,
            "classification_counts": counts,
            "classified_tasks": len(results),
            "duplicate_tasks": 0,
            "missing_tasks": 0,
            "program_proposals": len(proposals),
            "scientific_retries": 0,
            "scientific_runs": 1,
            "task_rows": [
                {
                    "candidate_pair_executions": row["candidate_pair_executions"],
                    "candidates_completed": row["candidates_completed"],
                    "disposition": row["disposition"],
                    "elapsed_seconds": row["elapsed_seconds"],
                    "exact_program_count": row["exact_program_count"],
                    "path": row["path"],
                }
                for row in results
            ],
            "training_prefix_opens": len(custody_rows),
            "unresolved_tasks": 0,
        },
    )
    write_json("evidence-index.json", _evidence_index({"evidence-index.json"}))
    print(
        canonical(
            {
                "classifications": counts,
                "evidence_index": digest(TARGET / "evidence-index.json"),
                "result": "ISSUE_1458_SCIENTIFIC_RUN_COMPLETE",
            }
        )
        .decode()
        .strip()
    )


def publish() -> None:
    if not TARGET.is_dir():
        raise RuntimeError("EVIDENCE_ROOT_MISSING")
    verify_index(TARGET, "evidence-index.json")
    expected = {
        "ambiguity-record.json",
        "authority-authentication.json",
        "candidate-mismatch-ledger.json",
        "evidence-index.json",
        "exactness-record.json",
        "grammar-record.json",
        "leave-one-out-record.json",
        "negative-results.json",
        "program-proposals.json",
        "terminal-summary.json",
        "training-custody.json",
        "training-prefix-boundary-marker.json",
        "zero-effects.json",
    }
    if {path.name for path in TARGET.iterdir() if path.is_file()} != expected:
        raise RuntimeError("PREPUBLICATION_SCOPE")
    commands = (
        (
            "python",
            "-m",
            "ruff",
            "check",
            "research/issue_1458_training_exact_program_recovery.py",
            "tests/research/test_issue_1458_training_exact_program_recovery.py",
        ),
        (
            "python",
            "-m",
            "pytest",
            "tests/research/test_issue_1458_training_exact_program_recovery.py",
            "-q",
        ),
        ("python", "-m", "pytest", "-q"),
    )
    rows = []
    environment = {**os.environ, "PYTHONPATH": "src;."}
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
    if any(row["returncode"] != 0 for row in rows):
        raise RuntimeError("PUBLICATION_VALIDATION")
    write_json(
        "validation-record.json",
        {
            "result": "PASS",
            "rows": rows,
            "scientific_reruns": 0,
            "training_prefix_reopens": 0,
        },
    )
    write_json(
        "publication-evidence-index.json",
        _evidence_index({"publication-evidence-index.json"}),
    )
    verify_index(TARGET, "publication-evidence-index.json")
    print(
        canonical(
            {
                "publication_evidence_index": digest(
                    TARGET / "publication-evidence-index.json"
                ),
                "result": "ISSUE_1458_PUBLICATION_PASS",
                "validation": "PASS",
            }
        )
        .decode()
        .strip()
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("run", "publish"))
    arguments = parser.parse_args()
    if arguments.mode == "run":
        run()
    else:
        publish()


if __name__ == "__main__":
    main()
