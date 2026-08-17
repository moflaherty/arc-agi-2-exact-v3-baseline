"""Issue #1463 existing-vocabulary compositional synthesis and gap mining."""

from __future__ import annotations

import argparse
import ast
import base64
from collections import Counter
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import subprocess
import time
from typing import Any, Iterable

from arc_skill_engine._internal.exposed_strategy_v1.programs import (
    ExposedStrategyProgram,
)
from arc_skill_engine._internal.development_vocabulary_v4 import directed_ray_to_boundary
from research import issue_1460_cross_task_adjudication as predecessor
from research.issue_1450_high_leverage_vocabulary_tranche import read_training_only
from research.issue_1456_six_concept_core import (
    Authority,
    exact_color,
    grid_tokens,
    runtime_mask,
)
from research.issue_1458_training_exact_program_recovery import (
    RelationalProgram,
    Scene,
    anchor_points,
    build_scene,
    canonical,
    directions_for,
    execute_program,
    mismatch,
    program_grammar,
    sha256_bytes,
)


ISSUE = 1463
OWNER = "moflaherty"
SELECTION_COMMENT_ID = 5297528574
SELECTION = (
    "AUTHORIZE ISSUE 1463 CONCEPTARC TWELVE-TASK EXISTING-VOCABULARY "
    "COMPOSITIONAL SYNTHESIS AND GAP-MINING SPRINT \u2014 OPTION_1"
)
BASELINE = "dd7300e4e36974d697edb4af12457889590fca10"
PR_NUMBER = 1461
PR_SOURCE_HEAD = "2f4d85cbedf3df891ef0ac26d8796460b2d2ef78"
ENGINE = Path(__file__).resolve().parents[1]
TARGET = ENGINE / "research/artifacts/issue-1463-existing-vocabulary-synthesis-v1"
ISSUE_1456 = ENGINE / "research/artifacts/issue-1456-conceptarc-six-concept-core-v1"
ISSUE_1458 = ENGINE / "research/artifacts/issue-1458-conceptarc-program-recovery-v1"
ISSUE_1460 = ENGINE / "research/artifacts/issue-1460-cross-task-adjudication-v1"
INVENTORY_1435 = (
    ENGINE
    / "research/artifacts/issue-1435-conceptarc-vocabulary-mining-v1"
    / "vocabulary-surface-inventory.json"
)

TASKS = predecessor.TASKS
SOURCE_TASKS = predecessor.SOURCE_TASKS
PROTECTED_TASKS = predecessor.PROTECTED_COLLISION_SENTINELS
MAX_CANDIDATES = 32_768
TOTAL_CANDIDATE_CEILING = 393_216
MAX_DEPTH = 7
TASK_SECONDS = 90.0
MAX_CONSTRUCTION_ROUNDS = 5
NONIMPROVING_ROUND_LIMIT = 2
REQUIRED_LABELS = {"DECISION_REQUIRED", "blocked", "codex-ready", "decision", "research"}
VERIFIED_CONCEPTS = (
    "ARC.MACRO.DIRECTED_RAY_TO_BOUNDARY.V0",
    "ARC.SCENE.HOLLOW_COMPONENT_INTERIOR.V0",
)
EXPECTED_1460 = {
    "evidence-index.json": "81fc7f3555c3a6de0442af2ca6f009c277ff9334714d48c7e0775134e0523943",
    "publication-evidence-index.json": "172b6f0da1265b76fb8d8fbe7c3922f265983be9cdcf08399934fdb3dad37f79",
}
EXPECTED_1460_SCIENTIFIC_INDEX_SHA256 = (
    "329bd215012ec082283797dfec4ccb8774fcd491a8c97736fd525ca01699e1f4"
)
EXPECTED_1435_INVENTORY = (
    "8687e609b6cf9df671f7d86e7d3760505ca7ce1ad4b22f4843ac7864529f043a"
)
SCIENTIFIC_HARNESS_COMMIT: str | None = (
    "459646ac2a217daeccc50364412491dae7cc0eb9"
)
SCIENTIFIC_HARNESS_BLOB_SHA1: str | None = (
    "2a013cbcc5e328005fac35218543ecac90a5c1b8"
)
SCIENTIFIC_RUN_COMMIT: str | None = "7b20180076b8bd865b46155e81dc9d2fcbc4831c"
SCIENTIFIC_RUN_INDEX_BLOB_SHA1: str | None = (
    "a641e1ad2137186fa95a19e9dab24d6b5cdb1ea0"
)
SCIENTIFIC_RUN_INDEX_SHA256: str | None = (
    "1523201671c0748fd5b974f3cbeca16e8bc03510ef3a69be1a09607c0579f25d"
)

GRID_TRANSFORMS = (
    "rotate_90",
    "rotate_180",
    "rotate_270",
    "reflect_rows",
    "reflect_columns",
    "transpose",
    "crop_nonbackground",
    "concatenate_reflect_rows_after",
    "concatenate_reflect_rows_before",
    "concatenate_reflect_columns_after",
    "concatenate_reflect_columns_before",
)
COLOR_SELECTORS = (
    "background",
    "unique_nonbackground",
    "least_frequent_nonbackground",
    "most_frequent_nonbackground",
    "minimum_nonbackground",
    "maximum_nonbackground",
    "unique_singleton_color",
    "unique_max_area_component_color",
)
COMPONENT_SELECTORS = (
    "all_components",
    "unique_component",
    "unique_max_area",
    "unique_min_area",
    "all_hollow",
    "all_solid",
    "unique_hollow",
    "unique_solid",
    "unique_border_touching",
    "unique_interior",
    "unique_adjacent",
    "unique_aligned",
    "unique_container",
)
SCENE_EDIT_OPERATORS = (
    "fill_interior",
    "erase_interior",
    "fill_component_bbox",
    "erase_component",
    "recolor_component",
    "outline_component_bbox",
)
ANCHOR_TRANSFORMS = (
    "all",
    "center_cells",
    "top_edge",
    "bottom_edge",
    "left_edge",
    "right_edge",
    "corners",
)
DIRECTION_POLICIES = (
    "fixed_up",
    "fixed_right",
    "fixed_down",
    "fixed_left",
    "cardinal_all",
    "diagonal_all",
    "horizontal_pair",
    "vertical_pair",
    "main_diagonal_pair",
    "anti_diagonal_pair",
    "all_eight",
    "nearest_cardinal",
    "nearest_cardinal_unique",
    "farthest_cardinal",
    "farthest_cardinal_unique",
    "along_major_axis",
    "along_minor_axis",
)
ZERO_PARAMETER_STRATEGIES = (
    "unique_asymmetric_stacked_square",
    "invert_foreground_bbox",
    "reflecting_row_cycle",
    "pinwheel_quadrants",
    "expand_singleton_to_nearest_corner",
    "rank_nonbackground_colors_by_frequency",
    "rank_all_nonbackground_colors_by_frequency",
    "four_way_reflect",
    "hollow_solid_rectangles",
    "extract_reflected_panel",
    "complete_least_frequent_reflection_orbit",
    "decorate_two_by_two_blocks",
    "continue_diagonal_up_right",
    "continue_bottom_pattern_diagonally_up",
    "move_singleton_color_to_border",
    "tile_mask_with_complement",
    "extend_edges_with_zero_corners",
    "repeat_rows_to_square",
    "grow_prefix_triangle",
    "propagate_top_row_checkerboard",
    "complete_open_rectangle_bottom",
    "fill_frame_quadrants_from_markers",
    "extract_unique_quadrant",
    "fill_reflection_from_left_outline",
    "extract_unique_most_frequent_color_block",
    "tile_zero_cells_by_input_mask",
    "tile_cells_by_same_color_mask",
    "replace_marker_block_from_external_quadrants",
    "drop_foreground_one_row",
    "render_nested_layers_from_line_lengths",
    "compress_nested_rectangles_to_unit_layers",
    "resolve_uniform_line_crossing",
    "reconstruct_missing_periodic_region",
    "complement_foreground_with_paired_color",
    "pack_separator_quadrants",
    "repeat_pattern_by_marker_count",
    "erase_first_obstacle_beyond_directed_segment",
)
ONE_PARAMETER_STRATEGIES = (
    "shift_foreground_down_and_recolor",
    "repeat_rows_to_one_and_a_half_height",
    "draw_reflected_diagonal_ray_to_barrier",
    "recolor_alternating_diagonal_chains",
    "recolor_bottom_half_of_vertical_runs",
    "fill_between_edge_markers",
    "extend_orthogonal_segments_to_crossing",
    "translate_foreground_left_onto_color",
    "project_u_centers_to_bottom",
    "fill_horizontal_gaps",
)
TWO_PARAMETER_STRATEGIES = (
    "recolor_all",
    "expand_cells_to_two_by_two",
    "fill_outlined_rectangles_by_area_parity",
    "left_border_frame_diagonal",
)
THREE_PARAMETER_STRATEGIES = (
    "connect_typed_points_with_elbow",
    "fill_outlined_rectangles_by_interior_area",
)

Grid = list[list[int]]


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
        raise RuntimeError(f"INDEX_SCHEMA:{root}:{name}")
    for row in index.get("rows", []):
        path = root / row["path"]
        if path.stat().st_size != row["bytes"] or digest(path) != row["sha256"]:
            raise RuntimeError(f"INDEX_MEMBER:{root}:{name}:{row['path']}")


def _evidence_index(excluded: set[str]) -> dict[str, Any]:
    return {
        "rows": [
            {"bytes": path.stat().st_size, "path": path.name, "sha256": digest(path)}
            for path in sorted(TARGET.iterdir(), key=lambda item: item.name)
            if path.is_file() and path.name not in excluded
        ],
        "self_excluding": True,
        "verification_errors": 0,
    }


def authenticate_authority(*, require_active: bool, require_remote_baseline: bool) -> dict[str, Any]:
    issue = gh_json(f"repos/moflaherty/arc-skill-engine/issues/{ISSUE}")
    comment = gh_json(
        f"repos/moflaherty/arc-skill-engine/issues/comments/{SELECTION_COMMENT_ID}"
    )
    pull = gh_json(f"repos/moflaherty/arc-skill-engine/pulls/{PR_NUMBER}")
    main = gh_json("repos/moflaherty/arc-skill-engine/git/ref/heads/main")
    checks = gh_json(f"repos/moflaherty/arc-skill-engine/commits/{BASELINE}/check-runs")
    labels = {row["name"] for row in issue["labels"]}
    if (
        issue["user"]["login"] != OWNER
        or issue["author_association"] != "OWNER"
        or issue["comments"] != 1
        or not REQUIRED_LABELS <= labels
    ):
        raise RuntimeError("ISSUE_AUTHORITY")
    if require_active and issue["state"] != "open":
        raise RuntimeError("ACTIVE_ISSUE_AUTHORITY")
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
        or pull.get("merged_by", {}).get("login") != OWNER
        or len(validate) != 1
        or validate[0]["status"] != "completed"
        or validate[0]["conclusion"] != "success"
    ):
        raise RuntimeError("MERGED_BASELINE")
    remote_main = main["object"]["sha"]
    if require_remote_baseline and remote_main != BASELINE:
        raise RuntimeError("GOVERNED_MAIN_ADVANCED_BEFORE_RUN")
    if not require_remote_baseline:
        comparison = gh_json(
            f"repos/moflaherty/arc-skill-engine/compare/{BASELINE}...{remote_main}"
        )
        if (
            comparison.get("status") not in {"ahead", "identical"}
            or comparison.get("base_commit", {}).get("sha") != BASELINE
        ):
            raise RuntimeError("GOVERNED_BASELINE_NOT_MAIN_ANCESTOR")
    head = git_text("rev-parse", "HEAD")
    if subprocess.run(
        ("git", "merge-base", "--is-ancestor", BASELINE, head),
        cwd=ENGINE,
        check=False,
    ).returncode:
        raise RuntimeError("BASELINE_NOT_ANCESTOR")
    return {
        "authority_issue": ISSUE,
        "baseline_commit": BASELINE,
        "engine_commit": head,
        "governed_main_at_authentication": remote_main,
        "issue_comment_count": issue["comments"],
        "labels": sorted(labels),
        "merged_pr": PR_NUMBER,
        "merged_pr_source_head": PR_SOURCE_HEAD,
        "owner": OWNER,
        "repository_health_validate_check_id": validate[0]["id"],
        "repository_health_validate_conclusion": "SUCCESS",
        "selection": SELECTION,
        "selection_comment_id": SELECTION_COMMENT_ID,
    }


def authenticate_predecessors() -> dict[str, Any]:
    for name, expected in EXPECTED_1460.items():
        if digest(ISSUE_1460 / name) != expected:
            raise RuntimeError(f"ISSUE_1460_IDENTITY:{name}")
    verify_index(ISSUE_1460, "evidence-index.json")
    verify_index(ISSUE_1460, "publication-evidence-index.json")
    validation_1460 = load_json(ISSUE_1460 / "validation-record.json")
    if (
        validation_1460.get("preservation", {}).get("scientific_run_index_sha256")
        != EXPECTED_1460_SCIENTIFIC_INDEX_SHA256
        or validation_1460.get("result") != "PASS"
        or validation_1460.get("preservation", {}).get("result") != "PASS"
    ):
        raise RuntimeError("ISSUE_1460_PRESERVATION")
    frozen = program_grammar()
    grammar_record = load_json(ISSUE_1458 / "grammar-record.json")
    if (
        len(frozen) != 1024
        or grammar_record.get("candidate_count") != 1024
        or [row.identity for row in frozen]
        != [row["program_identity"] for row in grammar_record["programs"]]
    ):
        raise RuntimeError("ISSUE_1458_GRAMMAR_IDENTITY")
    predecessor.load_frozen_candidates()
    lifecycle = {
        row["namespaced_id"]: row["lifecycle"]
        for row in load_json(ISSUE_1456 / "lifecycle-ledger.json")["rows"]
    }
    if any(lifecycle.get(name) != "UNIT_VERIFIED" for name in VERIFIED_CONCEPTS):
        raise RuntimeError("ISSUE_1456_LIFECYCLE")
    return {
        "issue_1456_unit_verified_concepts": list(VERIFIED_CONCEPTS),
        "issue_1458_frozen_grammar_count": len(frozen),
        "issue_1458_grammar_sha256": digest(ISSUE_1458 / "grammar-record.json"),
        "issue_1460_evidence_index_sha256": EXPECTED_1460["evidence-index.json"],
        "issue_1460_publication_index_sha256": EXPECTED_1460[
            "publication-evidence-index.json"
        ],
        "issue_1460_scientific_run_index_sha256": EXPECTED_1460_SCIENTIFIC_INDEX_SHA256,
        "issue_1460_source_head": PR_SOURCE_HEAD,
    }


def inventory_surfaces() -> list[dict[str, str]]:
    roots = (
        *(ENGINE / "src/arc_skill_engine/_internal" / f"development_vocabulary_v{version}" for version in range(1, 5)),
        ENGINE / "src/arc_skill_engine/primitives",
        ENGINE / "src/arc_skill_engine/_internal/component_relation_v1",
        ENGINE / "src/arc_skill_engine/_internal/exposed_strategy_v1",
        ENGINE / "src/arc_skill_engine/_internal/geometric_completion_v1",
        ENGINE / "src/arc_skill_engine/_internal/local_rewrite_v1",
        ENGINE / "src/arc_skill_engine/_internal/mass_rearrangement_v1",
        ENGINE / "src/arc_skill_engine/_internal/subgrid_extraction_v1",
        ENGINE / "src/arc_skill_engine/_internal/topology_render_v1",
    )
    rows: list[dict[str, str]] = []
    for root in roots:
        for path in sorted(root.glob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            relative = path.relative_to(ENGINE).as_posix()
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and not node.name.startswith("_"):
                    rows.append(
                        {
                            "kind": "class" if isinstance(node, ast.ClassDef) else "function",
                            "path": relative,
                            "symbol": node.name,
                        }
                    )
                if (
                    isinstance(node, ast.Compare)
                    and len(node.ops) == 1
                    and isinstance(node.ops[0], ast.Eq)
                    and len(node.comparators) == 1
                    and isinstance(node.comparators[0], ast.Constant)
                    and isinstance(node.comparators[0].value, str)
                    and "_" in node.comparators[0].value
                ):
                    rows.append(
                        {
                            "kind": "strategy_literal",
                            "path": relative,
                            "symbol": node.comparators[0].value,
                        }
                    )
    unique = {json.dumps(row, sort_keys=True): row for row in rows}
    return sorted(unique.values(), key=lambda row: (row["kind"], row["symbol"], row["path"]))


def inventory_record() -> dict[str, Any]:
    if digest(INVENTORY_1435) != EXPECTED_1435_INVENTORY:
        raise RuntimeError("ISSUE_1435_INVENTORY_IDENTITY")
    rows = inventory_surfaces()
    files = sorted({row["path"] for row in rows})
    return {
        "governed_commit": BASELINE,
        "inventory_count": len(rows),
        "inventory_rows": rows,
        "issue_1435_inventory_sha256": EXPECTED_1435_INVENTORY,
        "source_files": [
            {"path": name, "sha256": digest(ENGINE / name)} for name in files
        ],
        "unit_verified_concepts": list(VERIFIED_CONCEPTS),
    }


@dataclass(frozen=True, slots=True)
class TypedProgram:
    """Private evidence-only typed composition; never a runtime or corpus format."""

    family: str
    operator: str
    arguments: tuple[str, ...] = ()
    component_selector: str | None = None
    connectivity: int | None = None
    anchor_transform: str | None = None
    direction_policy: str | None = None
    include_source: bool | None = None
    include_boundary: bool | None = None
    predicate: str | None = None
    depth: int = 1

    def __post_init__(self) -> None:
        if self.family not in {"strategy", "grid_transform", "scene_edit", "ray_edit", "conditional"}:
            raise ValueError("unknown typed program family")
        if not 1 <= self.depth <= MAX_DEPTH:
            raise ValueError("typed program depth outside frozen ceiling")
        if self.family == "strategy" and self.component_selector is not None:
            raise ValueError("strategy cannot carry a component selector")
        if self.family in {"scene_edit", "ray_edit"} and self.component_selector not in COMPONENT_SELECTORS:
            raise ValueError("scene program requires a governed component selector")
        if self.family == "ray_edit" and (
            self.anchor_transform not in ANCHOR_TRANSFORMS
            or self.direction_policy not in DIRECTION_POLICIES
            or type(self.include_source) is not bool
            or type(self.include_boundary) is not bool
        ):
            raise ValueError("ray program fields are inconsistent")
        if self.family == "conditional" and self.predicate not in {
            "has_hollow_component",
            "component_count_even",
            "height_greater_than_width",
        }:
            raise ValueError("conditional predicate is not governed")

    @property
    def identity(self) -> str:
        return sha256_bytes(canonical(asdict(self)))

    @property
    def description_length(self) -> int:
        return len(canonical(asdict(self)))


@dataclass(frozen=True, slots=True)
class Candidate:
    stage: int
    order: int
    identity: str
    description_length: int
    dependencies: tuple[str, ...]
    frozen_program: RelationalProgram | None = None
    typed_program: TypedProgram | None = None

    @property
    def record(self) -> dict[str, Any]:
        program = self.frozen_program if self.frozen_program is not None else self.typed_program
        assert program is not None
        return {
            "dependencies": list(self.dependencies),
            "description_length": self.description_length,
            "identity": self.identity,
            "order": self.order,
            "program": asdict(program),
            "stage": self.stage,
        }


def _typed_dependencies(program: TypedProgram) -> tuple[str, ...]:
    if program.family == "strategy":
        return ("existing_strategy_literal", f"ExposedStrategyProgram.{program.operator}")
    if program.family == "grid_transform":
        mapping = {
            "rotate_90": "quarter_turn_grid_rotation",
            "rotate_180": "quarter_turn_grid_rotation",
            "rotate_270": "quarter_turn_grid_rotation",
            "reflect_rows": "reflect_grid",
            "reflect_columns": "reflect_grid",
            "transpose": "quarter_turn_grid_rotation",
            "crop_nonbackground": "bounding_rectangle_mask+crop",
        }
        return (mapping.get(program.operator, "reflect_and_concatenate"),)
    if program.family == "ray_edit":
        return (
            "ARC.MACRO.DIRECTED_RAY_TO_BOUNDARY.V0",
            "monochrome_components_four",
            "exact_mask_union",
            "masked_overwrite",
        )
    if program.family == "conditional":
        return ("bounded_relational_conditional", "component_count_or_shape_query")
    return (
        "ARC.SCENE.HOLLOW_COMPONENT_INTERIOR.V0",
        "bounding_rectangle_mask",
        "exact_mask_difference",
        "masked_overwrite",
    )


def broad_grammar() -> tuple[TypedProgram, ...]:
    """Return the closed task-agnostic Stage-2 grammar in deterministic order."""

    programs: list[TypedProgram] = []
    programs.extend(
        TypedProgram("grid_transform", operator, depth=2)
        for operator in GRID_TRANSFORMS
    )
    programs.extend(
        TypedProgram("strategy", strategy, depth=2)
        for strategy in ZERO_PARAMETER_STRATEGIES
    )
    programs.extend(
        TypedProgram("strategy", strategy, (selector,), depth=3)
        for strategy in ONE_PARAMETER_STRATEGIES
        for selector in COLOR_SELECTORS
    )
    programs.extend(
        TypedProgram("strategy", strategy, (left, right), depth=4)
        for strategy in TWO_PARAMETER_STRATEGIES
        for left in COLOR_SELECTORS
        for right in COLOR_SELECTORS
        if left != right
    )
    programs.extend(
        TypedProgram("strategy", strategy, (first, second, third), depth=5)
        for strategy in THREE_PARAMETER_STRATEGIES
        for first in COLOR_SELECTORS
        for second in COLOR_SELECTORS
        for third in COLOR_SELECTORS
        if len({first, second, third}) == 3
    )
    paint_colors = (
        "component_color",
        "background",
        "unique_nonbackground",
        "least_frequent_nonbackground",
    )
    for selector in COMPONENT_SELECTORS:
        for connectivity in (4, 8):
            for operator in ("erase_interior", "erase_component"):
                programs.append(
                    TypedProgram(
                        "scene_edit",
                        operator,
                        component_selector=selector,
                        connectivity=connectivity,
                        depth=5,
                    )
                )
            for operator in (
                "fill_interior",
                "fill_component_bbox",
                "recolor_component",
                "outline_component_bbox",
            ):
                programs.extend(
                    TypedProgram(
                        "scene_edit",
                        operator,
                        (color,),
                        component_selector=selector,
                        connectivity=connectivity,
                        depth=6,
                    )
                    for color in paint_colors
                )
    ray_selectors = (
        "all_components",
        "unique_component",
        "unique_max_area",
        "unique_min_area",
        "unique_hollow",
        "unique_solid",
        "unique_border_touching",
        "unique_aligned",
    )
    for selector in ray_selectors:
        for anchor in ANCHOR_TRANSFORMS:
            for direction in DIRECTION_POLICIES:
                for include_source, include_boundary in ((True, True), (False, True)):
                    programs.append(
                        TypedProgram(
                            "ray_edit",
                            "render_selected_component_rays",
                            component_selector=selector,
                            anchor_transform=anchor,
                            direction_policy=direction,
                            include_source=include_source,
                            include_boundary=include_boundary,
                            depth=7,
                        )
                    )
    for predicate in (
        "has_hollow_component",
        "component_count_even",
        "height_greater_than_width",
    ):
        programs.extend(
            (
                TypedProgram(
                    "conditional",
                    "choose_grid_transform",
                    ("reflect_rows", "reflect_columns"),
                    predicate=predicate,
                    depth=4,
                ),
                TypedProgram(
                    "conditional",
                    "choose_grid_transform",
                    ("rotate_90", "rotate_270"),
                    predicate=predicate,
                    depth=4,
                ),
            )
        )
    identities = [program.identity for program in programs]
    if len(identities) != len(set(identities)):
        raise RuntimeError("BROAD_GRAMMAR_DUPLICATE_PROGRAM")
    if len(programs) + 1024 > MAX_CANDIDATES:
        raise RuntimeError("BROAD_GRAMMAR_BUDGET")
    return tuple(programs)


def candidate_grammar() -> tuple[Candidate, ...]:
    frozen = program_grammar()
    candidates = [
        Candidate(
            stage=1,
            order=order,
            identity=program.identity,
            description_length=program.description_length,
            dependencies=(
                "ARC.MACRO.DIRECTED_RAY_TO_BOUNDARY.V0"
                if program.family == "directed_ray"
                else "ARC.SCENE.HOLLOW_COMPONENT_INTERIOR.V0",
                "existing_scene_and_mask_queries",
            ),
            frozen_program=program,
        )
        for order, program in enumerate(frozen)
    ]
    for typed in broad_grammar():
        candidates.append(
            Candidate(
                stage=2,
                order=len(candidates),
                identity=typed.identity,
                description_length=typed.description_length,
                dependencies=_typed_dependencies(typed),
                typed_program=typed,
            )
        )
    identities = [candidate.identity for candidate in candidates]
    if len(identities) != len(set(identities)):
        raise RuntimeError("COMPLETE_GRAMMAR_DUPLICATE_PROGRAM")
    if len(candidates) > MAX_CANDIDATES:
        raise RuntimeError("COMPLETE_GRAMMAR_BUDGET")
    return tuple(candidates)


def grammar_record(candidates: tuple[Candidate, ...]) -> dict[str, Any]:
    stage_counts = Counter(candidate.stage for candidate in candidates)
    families = Counter(
        "issue_1458_frozen"
        if candidate.stage == 1
        else candidate.typed_program.family  # type: ignore[union-attr]
        for candidate in candidates
    )
    return {
        "candidate_order": "stage_then_nested_lexical_constructor_order",
        "candidate_task_dispatch": 0,
        "complete_candidate_count": len(candidates),
        "composition_depth_ceiling": MAX_DEPTH,
        "families": dict(sorted(families.items())),
        "fixed_coordinates": 0,
        "frozen_before_training_boundary": True,
        "group_name_dispatch": 0,
        "known_answers": 0,
        "output_literal_memorization": 0,
        "programs": [candidate.record for candidate in candidates],
        "stage_counts": {str(key): value for key, value in sorted(stage_counts.items())},
        "task_candidate_ceiling": MAX_CANDIDATES,
        "test_values": 0,
        "typed_grammar": {
            "cell_queries": ["color_at", "mask_membership"],
            "scene_queries": [
                "monochrome_components_four",
                "hollow_component_interior_connectivity_4_or_8",
                "component_count",
                "component_area_extrema",
                "component_alignment",
                "component_adjacency",
                "component_containment",
                "component_boundary_contact",
            ],
            "render_operations": [
                "translation_via_existing_strategy",
                "reflection",
                "quarter_turn_rotation",
                "directed_ray_rendering",
                "masked_overwrite",
                "crop",
                "concatenate",
                "fill",
                "erase",
                "exact_comparison",
            ],
            "bounded_conditionals": [
                "has_hollow_component",
                "component_count_even",
                "height_greater_than_width",
            ],
        },
    }


def _unique(values: Iterable[int], message: str) -> int:
    rows = tuple(values)
    if len(rows) != 1:
        raise ValueError(message)
    return rows[0]


def component_indexes(scene: Scene, selector: str, connectivity: int) -> tuple[int, ...]:
    indexes = tuple(range(len(scene.components)))
    if not indexes:
        raise ValueError("component selector requires a nonempty scene")
    if selector == "all_components":
        return indexes
    if selector == "unique_component":
        return (_unique(indexes, "component is not unique"),)
    if selector in {"unique_max_area", "unique_min_area"}:
        areas = [row["area"] for row in scene.components]
        extreme = max(areas) if selector == "unique_max_area" else min(areas)
        return (_unique((index for index, area in enumerate(areas) if area == extreme), "area extreme is not unique"),)
    if selector in {"all_hollow", "unique_hollow"}:
        selected = tuple(index for index in indexes if scene.interiors[index, connectivity])
        if selector == "unique_hollow":
            return (_unique(selected, "hollow component is not unique"),)
        if not selected:
            raise ValueError("no hollow component")
        return selected
    if selector in {"all_solid", "unique_solid"}:
        selected = tuple(index for index in indexes if not scene.interiors[index, connectivity])
        if selector == "unique_solid":
            return (_unique(selected, "solid component is not unique"),)
        if not selected:
            raise ValueError("no solid component")
        return selected
    height, width = len(scene.raw), len(scene.raw[0])
    if selector in {"unique_border_touching", "unique_interior"}:
        selected = []
        for index, component in enumerate(scene.components):
            r0, r1, c0, c1 = component["bounds"]
            touches = r0 == 0 or c0 == 0 or r1 == height or c1 == width
            if touches == (selector == "unique_border_touching"):
                selected.append(index)
        return (_unique(selected, "boundary relation is not unique"),)
    cell_sets = [set(component["cells"]) for component in scene.components]
    if selector == "unique_adjacent":
        selected = []
        for index, cells in enumerate(cell_sets):
            neighbors = {
                (row + dr, column + dc)
                for row, column in cells
                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))
            }
            if any(neighbors & other for other_index, other in enumerate(cell_sets) if other_index != index):
                selected.append(index)
        return (_unique(selected, "adjacency relation is not unique"),)
    if selector == "unique_aligned":
        selected = []
        for index, component in enumerate(scene.components):
            r0, r1, c0, c1 = component["bounds"]
            aligned = 0
            for other_index, other in enumerate(scene.components):
                if other_index == index:
                    continue
                or0, or1, oc0, oc1 = other["bounds"]
                if max(r0, or0) < min(r1, or1) or max(c0, oc0) < min(c1, oc1):
                    aligned += 1
            if aligned == len(scene.components) - 1:
                selected.append(index)
        return (_unique(selected, "alignment relation is not unique"),)
    if selector == "unique_container":
        selected = []
        for index in indexes:
            interior = set(scene.interiors[index, connectivity])
            if any(other <= interior for other_index, other in enumerate(cell_sets) if other_index != index):
                selected.append(index)
        return (_unique(selected, "containment relation is not unique"),)
    raise ValueError(f"unknown component selector: {selector}")


def resolve_color(scene: Scene, selector: str) -> int:
    counts = Counter(cell for row in scene.raw for cell in row)
    nonbackground = {color: count for color, count in counts.items() if color != scene.background}
    if selector == "background":
        return scene.background
    if not nonbackground:
        raise ValueError("color selector requires foreground")
    if selector == "unique_nonbackground":
        return _unique(nonbackground, "nonbackground color is not unique")
    if selector in {"least_frequent_nonbackground", "most_frequent_nonbackground"}:
        extreme = min(nonbackground.values()) if selector.startswith("least") else max(nonbackground.values())
        return _unique((color for color, count in nonbackground.items() if count == extreme), "frequency extreme is not unique")
    if selector == "minimum_nonbackground":
        return min(nonbackground)
    if selector == "maximum_nonbackground":
        return max(nonbackground)
    if selector == "unique_singleton_color":
        return _unique((color for color, count in nonbackground.items() if count == 1), "singleton color is not unique")
    if selector == "unique_max_area_component_color":
        areas = [component["area"] for component in scene.components]
        extreme = max(areas)
        index = _unique((index for index, area in enumerate(areas) if area == extreme), "max-area component is not unique")
        return scene.components[index]["color"]
    raise ValueError(f"unknown color selector: {selector}")


def transform_grid(rows: Grid, operator: str, background: int) -> Grid:
    if operator == "rotate_90":
        return [list(row) for row in zip(*reversed(rows), strict=True)]
    if operator == "rotate_180":
        return [list(reversed(row)) for row in reversed(rows)]
    if operator == "rotate_270":
        return [list(row) for row in reversed(list(zip(*rows, strict=True)))]
    if operator == "reflect_rows":
        return [list(row) for row in reversed(rows)]
    if operator == "reflect_columns":
        return [list(reversed(row)) for row in rows]
    if operator == "transpose":
        return [list(row) for row in zip(*rows, strict=True)]
    if operator == "crop_nonbackground":
        points = [
            (row, column)
            for row, values in enumerate(rows)
            for column, cell in enumerate(values)
            if cell != background
        ]
        if not points:
            raise ValueError("crop requires foreground")
        r0, r1 = min(row for row, _ in points), max(row for row, _ in points) + 1
        c0, c1 = min(column for _, column in points), max(column for _, column in points) + 1
        return [values[c0:c1] for values in rows[r0:r1]]
    if operator.startswith("concatenate_reflect_rows"):
        reflected = [list(row) for row in reversed(rows)]
        return reflected + [list(row) for row in rows] if operator.endswith("before") else [list(row) for row in rows] + reflected
    if operator.startswith("concatenate_reflect_columns"):
        reflected = [list(reversed(row)) for row in rows]
        return [
            (right + list(left) if operator.endswith("before") else list(left) + right)
            for left, right in zip(rows, reflected, strict=True)
        ]
    raise ValueError(f"unknown grid transform: {operator}")


def _paint_color(scene: Scene, component: dict[str, Any], selector: str) -> int:
    return component["color"] if selector == "component_color" else resolve_color(scene, selector)


def execute_scene_edit(program: TypedProgram, scene: Scene) -> Grid:
    assert program.component_selector is not None
    connectivity = program.connectivity or 4
    indexes = component_indexes(scene, program.component_selector, connectivity)
    output = [list(row) for row in scene.raw]
    for index in indexes:
        component = scene.components[index]
        if program.operator.startswith("erase"):
            color = scene.background
        else:
            if len(program.arguments) != 1:
                raise ValueError("paint operation requires one color selector")
            color = _paint_color(scene, component, program.arguments[0])
        r0, r1, c0, c1 = component["bounds"]
        if program.operator in {"fill_interior", "erase_interior"}:
            points = scene.interiors[index, connectivity]
            if not points:
                raise ValueError("interior edit requires nonempty interior")
        elif program.operator in {"erase_component", "recolor_component"}:
            points = component["cells"]
        elif program.operator == "fill_component_bbox":
            points = tuple((row, column) for row in range(r0, r1) for column in range(c0, c1))
        elif program.operator == "outline_component_bbox":
            points = tuple(
                (row, column)
                for row in range(r0, r1)
                for column in range(c0, c1)
                if row in (r0, r1 - 1) or column in (c0, c1 - 1)
            )
        else:
            raise ValueError(f"unknown scene edit: {program.operator}")
        for row, column in points:
            output[row][column] = color
    return output


def execute_ray_edit(program: TypedProgram, scene: Scene, token: object) -> Grid:
    assert program.component_selector is not None
    assert program.anchor_transform is not None
    assert program.direction_policy is not None
    indexes = component_indexes(scene, program.component_selector, 4)
    output = [list(row) for row in scene.raw]
    for index in indexes:
        component = scene.components[index]
        anchors = anchor_points(component, program.anchor_transform)
        directions = directions_for(scene, component, program.direction_policy)
        anchor_mask = runtime_mask(scene.grid, anchors, (token, program.identity, index, "anchors"))
        rendered = directed_ray_to_boundary(
            scene.grid,
            anchor_mask,
            directions,
            exact_color(scene.grid, component["color"]),
            bool(program.include_source),
            bool(program.include_boundary),
            Authority((token, program.identity, index, "ray")),
        )
        rendered_rows = grid_tokens(rendered)
        for row in range(len(output)):
            for column in range(len(output[0])):
                if rendered_rows[row][column] != scene.raw[row][column]:
                    output[row][column] = rendered_rows[row][column]
    return output


def execute_typed(program: TypedProgram, scene: Scene, token: object) -> Grid:
    if program.family == "grid_transform":
        return transform_grid(scene.raw, program.operator, scene.background)
    if program.family == "strategy":
        parameters = tuple(resolve_color(scene, selector) for selector in program.arguments)
        return [list(row) for row in ExposedStrategyProgram(program.operator, parameters).evaluate(scene.raw)]
    if program.family == "scene_edit":
        return execute_scene_edit(program, scene)
    if program.family == "ray_edit":
        return execute_ray_edit(program, scene, token)
    if program.family == "conditional":
        assert program.predicate is not None and len(program.arguments) == 2
        if program.predicate == "has_hollow_component":
            predicate = any(scene.interiors[index, 4] for index in range(len(scene.components)))
        elif program.predicate == "component_count_even":
            predicate = len(scene.components) % 2 == 0
        else:
            predicate = len(scene.raw) > len(scene.raw[0])
        return transform_grid(
            scene.raw,
            program.arguments[0] if predicate else program.arguments[1],
            scene.background,
        )
    raise ValueError("unknown typed program family")


def execute_candidate(candidate: Candidate, scene: Scene, token: object) -> Grid:
    if candidate.frozen_program is not None:
        return execute_program(candidate.frozen_program, scene, token)
    assert candidate.typed_program is not None
    return execute_typed(candidate.typed_program, scene, token)


def qualify_grammar(candidates: tuple[Candidate, ...]) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []

    def check(name: str, condition: bool, evidence: object) -> None:
        if not condition:
            raise RuntimeError(f"GRAMMAR_QUALIFICATION:{name}:{evidence}")
        checks.append({"evidence": evidence, "name": name, "result": "PASS"})

    second = candidate_grammar()
    check(
        "deterministic_candidate_order",
        [row.identity for row in candidates] == [row.identity for row in second],
        sha256_bytes(canonical([row.identity for row in candidates])),
    )
    check(
        "budget_and_depth",
        len(candidates) <= MAX_CANDIDATES
        and max(
            row.frozen_program.depth
            if row.frozen_program is not None
            else row.typed_program.depth  # type: ignore[union-attr]
            for row in candidates
        )
        <= MAX_DEPTH,
        {"candidate_count": len(candidates), "depth_ceiling": MAX_DEPTH},
    )
    serialized = canonical([row.record for row in candidates]).decode("utf-8")
    hostile_tokens = (*TASKS, *SOURCE_TASKS, *PROTECTED_TASKS, "ExtendToBoundary", "FilledNotFilled")
    check(
        "hostile_dispatch_rejection",
        not any(token in serialized for token in hostile_tokens),
        {"fixed_coordinates": 0, "group_or_task_tokens": 0, "output_literals": 0},
    )
    ring = [
        [0, 0, 0, 0, 0],
        [0, 2, 2, 2, 0],
        [0, 2, 0, 2, 0],
        [0, 2, 2, 2, 0],
        [0, 0, 0, 0, 0],
    ]
    ring_scene = build_scene(ring, (ISSUE, "qualification", "ring"))
    fill = TypedProgram(
        "scene_edit",
        "fill_interior",
        ("component_color",),
        component_selector="unique_hollow",
        connectivity=4,
        depth=6,
    )
    filled = execute_typed(fill, ring_scene, (ISSUE, "qualification", "fill"))
    check("synthetic_fill_positive", filled[2][2] == 2, sha256_bytes(canonical(filled)))
    ray_input = [[0, 0, 0], [0, 3, 0], [0, 0, 0]]
    ray_scene = build_scene(ray_input, (ISSUE, "qualification", "ray-scene"))
    ray = TypedProgram(
        "ray_edit",
        "render_selected_component_rays",
        component_selector="unique_component",
        anchor_transform="all",
        direction_policy="fixed_right",
        include_source=True,
        include_boundary=True,
        depth=7,
    )
    rendered = execute_typed(ray, ray_scene, (ISSUE, "qualification", "ray"))
    check("synthetic_ray_positive", rendered[1] == [0, 3, 3], sha256_bytes(canonical(rendered)))
    reflected = transform_grid([[1, 2], [3, 4]], "reflect_columns", 0)
    check("synthetic_transform_positive", reflected == [[2, 1], [4, 3]], reflected)
    rejected = 0
    tie_scene = build_scene(
        [[0, 1, 0], [0, 0, 0], [0, 2, 0]],
        (ISSUE, "qualification", "tie"),
    )
    for operation in (
        lambda: component_indexes(tie_scene, "unique_max_area", 4),
        lambda: transform_grid([[0, 0], [0, 0]], "crop_nonbackground", 0),
        lambda: TypedProgram("scene_edit", "erase_component", depth=8),
    ):
        try:
            operation()
        except (TypeError, ValueError):
            rejected += 1
    check("counterexample_and_type_rejection", rejected == 3, {"rejections": rejected})
    return {
        "checks": checks,
        "construction_rounds": 1,
        "hosted_model_calls": 0,
        "improving_rounds": 1,
        "maximum_construction_rounds": MAX_CONSTRUCTION_ROUNDS,
        "nonimproving_round_limit": NONIMPROVING_ROUND_LIMIT,
        "nonimproving_rounds": 0,
        "result": "PASS",
        "training_data_accessed": False,
    }


def preflight(
    *, require_active: bool, require_remote_baseline: bool, require_source_checkout: bool
) -> tuple[
    dict[str, Any],
    dict[str, Any],
    dict[str, dict[str, Any]],
    dict[str, Any],
    tuple[Candidate, ...],
    dict[str, Any],
]:
    authority = authenticate_authority(
        require_active=require_active, require_remote_baseline=require_remote_baseline
    )
    authority.update(authenticate_predecessors())
    split_record, source_metadata = predecessor.authenticate_split_and_source(
        require_source_checkout=require_source_checkout
    )
    if tuple(split_record["allowlist_paths"]) != TASKS:
        raise RuntimeError("ALLOWLIST_ORDER")
    if set(TASKS) & (set(SOURCE_TASKS) | set(PROTECTED_TASKS)):
        raise RuntimeError("ALLOWLIST_COLLISION")
    inventory = inventory_record()
    candidates = candidate_grammar()
    qualification = qualify_grammar(candidates)
    return authority, split_record, source_metadata, inventory, candidates, qualification


def _grid_identity(grid: Grid) -> str:
    return sha256_bytes(canonical(grid))


def _mismatch_score(diagnostic: dict[str, Any] | None, error: dict[str, str] | None) -> int:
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
    candidate: Candidate,
    task: str,
    scenes: list[Scene],
    pairs: list[dict[str, Any]],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    pair_rows = []
    total_score = 0
    for pair_index, (scene, pair) in enumerate(zip(scenes, pairs, strict=True)):
        error = None
        predicted_identity = None
        diagnostic = None
        try:
            predicted = execute_candidate(
                candidate,
                scene,
                (ISSUE, task, candidate.identity, pair_index),
            )
            predicted_identity = _grid_identity(predicted)
            diagnostic = mismatch(predicted, pair["output"])
        except (AssertionError, IndexError, KeyError, TypeError, ValueError) as exception:
            error = {"message": str(exception), "type": type(exception).__name__}
        total_score += _mismatch_score(diagnostic, error)
        pair_rows.append(
            {
                "candidate_identity": candidate.identity,
                "error": error,
                "expected_identity": _grid_identity(pair["output"]),
                "mismatch": diagnostic,
                "pair": pair_index,
                "prediction_identity": predicted_identity,
                "stage": candidate.stage,
                "task": task,
            }
        )
    exact = all(row["error"] is None and row["mismatch"] is None for row in pair_rows)
    return (
        {
            "candidate_identity": candidate.identity,
            "description_length": candidate.description_length,
            "error_pairs": sum(row["error"] is not None for row in pair_rows),
            "exact": exact,
            "mismatch_pairs": sum(row["mismatch"] is not None for row in pair_rows),
            "order": candidate.order,
            "pair_executions": len(pair_rows),
            "stage": candidate.stage,
            "task": task,
            "total_mismatch_score": total_score,
        },
        pair_rows,
    )


def leave_one_out(
    task: str,
    candidate_rows: list[dict[str, Any]],
    pair_rows: list[dict[str, Any]],
    pair_count: int,
) -> dict[str, Any]:
    observations: dict[str, dict[int, dict[str, Any]]] = {}
    for row in pair_rows:
        observations.setdefault(row["candidate_identity"], {})[row["pair"]] = row
    folds = []
    for held_out in range(pair_count):
        classes: dict[str, list[str]] = {}
        eligible = 0
        expected = next(
            row["expected_identity"] for row in pair_rows if row["pair"] == held_out
        )
        for candidate in candidate_rows:
            identity = candidate["candidate_identity"]
            rows = observations[identity]
            if all(
                rows[index]["error"] is None and rows[index]["mismatch"] is None
                for index in range(pair_count)
                if index != held_out
            ):
                eligible += 1
                prediction = rows[held_out]["prediction_identity"]
                if prediction is not None:
                    classes.setdefault(prediction, []).append(identity)
        class_rows = [
            {
                "correct": identity == expected,
                "member_count": len(members),
                "member_programs": members,
                "prediction_identity": identity,
            }
            for identity, members in sorted(classes.items())
        ]
        folds.append(
            {
                "correct_unique_prediction_class": len(classes) == 1 and expected in classes,
                "eligible_reconstructions": eligible,
                "held_out_pair": held_out,
                "prediction_class_count": len(classes),
                "prediction_classes": class_rows,
            }
        )
    return {
        "folds": folds,
        "pair_count": pair_count,
        "stable": bool(folds) and all(row["correct_unique_prediction_class"] for row in folds),
        "task": task,
    }


def structural_facts(task: str, pairs: list[dict[str, Any]], scenes: list[Scene]) -> dict[str, Any]:
    rows = []
    for index, (pair, scene) in enumerate(zip(pairs, scenes, strict=True)):
        output = pair["output"]
        same_shape = len(scene.raw) == len(output) and len(scene.raw[0]) == len(output[0])
        rows.append(
            {
                "background": scene.background,
                "component_count": len(scene.components),
                "hollow_component_count_4": sum(
                    bool(scene.interiors[component, 4]) for component in range(len(scene.components))
                ),
                "hollow_component_count_8": sum(
                    bool(scene.interiors[component, 8]) for component in range(len(scene.components))
                ),
                "input_colors": sorted({cell for values in scene.raw for cell in values}),
                "input_shape": [len(scene.raw), len(scene.raw[0])],
                "output_colors": sorted({cell for values in output for cell in values}),
                "output_shape": [len(output), len(output[0])],
                "pair": index,
                "same_shape": same_shape,
                "same_shape_changed_cells": (
                    sum(
                        scene.raw[row][column] != output[row][column]
                        for row in range(len(output))
                        for column in range(len(output[0]))
                    )
                    if same_shape
                    else None
                ),
            }
        )
    return {"facts": rows, "hypotheses": [], "task": task}


def classify_task(
    *, exact_candidates: list[Candidate], loo: dict[str, Any], timed_out: bool
) -> str:
    if exact_candidates:
        return (
            "TRAINING_EXACT_STABLE_PROGRAM_PROPOSED"
            if loo["stable"]
            else "TRAINING_EXACT_AMBIGUOUS_PROGRAMS_QUARANTINED"
        )
    return "TIMED_OUT_GAP_RECORDED" if timed_out else "EXISTING_VOCABULARY_EXHAUSTED_GAP_RECORDED"


def run() -> None:
    (
        authority,
        split_record,
        source_metadata,
        inventory,
        candidates,
        qualification,
    ) = preflight(
        require_active=True,
        require_remote_baseline=True,
        require_source_checkout=True,
    )
    if TARGET.exists():
        raise RuntimeError("EVIDENCE_ROOT_ALREADY_EXISTS")
    if git_text("status", "--porcelain"):
        raise RuntimeError("SCIENTIFIC_RUN_REQUIRES_CLEAN_FROZEN_HEAD")
    TARGET.mkdir(parents=False)
    write_json("authority-authentication.json", authority)
    write_json("inventory-record.json", inventory)
    write_json("grammar-record.json", grammar_record(candidates))
    write_json("qualification-record.json", qualification)
    write_json("split-role-authentication.json", split_record)
    write_json(
        "training-prefix-boundary-marker.json",
        {
            **authority,
            "composition_depth_ceiling": MAX_DEPTH,
            "frozen_candidate_count": len(candidates),
            "grammar_sha256": digest(TARGET / "grammar-record.json"),
            "hosted_model_calls_authorized": 0,
            "issue_1458_source_task_reopens_authorized": 0,
            "per_task_candidate_ceiling": MAX_CANDIDATES,
            "per_task_seconds": TASK_SECONDS,
            "protected_access_authorized": False,
            "scientific_retries_authorized": 0,
            "scientific_runs_authorized": 1,
            "task_count": len(TASKS),
            "test_input_access_authorized": False,
            "test_output_access_authorized": False,
            "total_candidate_ceiling": TOTAL_CANDIDATE_CEILING,
            "training_prefix_open_ceiling": len(TASKS),
        },
    )

    pairs_by_task: dict[str, list[dict[str, Any]]] = {}
    custody_rows = []
    for task in TASKS:
        expected = source_metadata[task]
        pairs, bytes_read, prefix_sha256 = read_training_only(predecessor.source_path(task))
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

    candidate_by_identity = {candidate.identity: candidate for candidate in candidates}
    all_candidate_rows: list[dict[str, Any]] = []
    all_pair_rows: list[dict[str, Any]] = []
    exactness_rows = []
    loo_rows = []
    ambiguity_rows = []
    gap_rows = []
    mismatch_rows = []
    task_rows = []
    exact_tasks_by_candidate: dict[str, list[str]] = {}
    total_candidates = 0
    for task in TASKS:
        started = time.monotonic()
        deadline = started + TASK_SECONDS
        pairs = pairs_by_task[task]
        scenes = [
            build_scene(pair["input"], (ISSUE, task, "scene", index))
            for index, pair in enumerate(pairs)
        ]
        facts = structural_facts(task, pairs, scenes)
        task_candidate_rows: list[dict[str, Any]] = []
        task_pair_rows: list[dict[str, Any]] = []
        timed_out = False
        stop_reason = "GRAMMAR_EXHAUSTED"
        for stage in (1, 2):
            for candidate in (row for row in candidates if row.stage == stage):
                if time.monotonic() >= deadline:
                    timed_out = True
                    stop_reason = "TASK_WALL_TIME_EXHAUSTED"
                    break
                candidate_row, pair_rows = evaluate_candidate(
                    candidate, task, scenes, pairs
                )
                task_candidate_rows.append(candidate_row)
                task_pair_rows.extend(pair_rows)
            if timed_out:
                break
        elapsed = time.monotonic() - started
        total_candidates += len(task_candidate_rows)
        all_candidate_rows.extend(task_candidate_rows)
        all_pair_rows.extend(task_pair_rows)
        loo = leave_one_out(
            task,
            task_candidate_rows,
            task_pair_rows,
            len(pairs),
        )
        loo_rows.append(loo)
        exact_candidates = [
            candidate_by_identity[row["candidate_identity"]]
            for row in task_candidate_rows
            if row["exact"]
        ]
        for candidate in exact_candidates:
            exact_tasks_by_candidate.setdefault(candidate.identity, []).append(task)
        disposition = classify_task(
            exact_candidates=exact_candidates, loo=loo, timed_out=timed_out
        )
        selected = min(
            exact_candidates,
            key=lambda row: (row.description_length, row.order),
            default=None,
        )
        exactness_rows.append(
            {
                "disposition": disposition,
                "exact_program_count": len(exact_candidates),
                "exact_programs": [row.record for row in exact_candidates],
                "proposed_program": (
                    selected.record
                    if selected is not None
                    and disposition == "TRAINING_EXACT_STABLE_PROGRAM_PROPOSED"
                    else None
                ),
                "task": task,
                "training_pair_count": len(pairs),
            }
        )
        if exact_candidates:
            ambiguity_rows.append(
                {
                    "disposition": disposition,
                    "exact_program_count": len(exact_candidates),
                    "fold_prediction_class_counts": [
                        row["prediction_class_count"] for row in loo["folds"]
                    ],
                    "quarantined": disposition
                    == "TRAINING_EXACT_AMBIGUOUS_PROGRAMS_QUARANTINED",
                    "task": task,
                }
            )
        ranked = sorted(
            task_candidate_rows,
            key=lambda row: (
                row["total_mismatch_score"],
                row["description_length"],
                row["order"],
            ),
        )
        pair_by_candidate: dict[str, list[dict[str, Any]]] = {}
        for row in task_pair_rows:
            pair_by_candidate.setdefault(row["candidate_identity"], []).append(row)
        signatures = Counter()
        for row in task_pair_rows:
            if row["error"] is not None:
                signature = f"error:{row['error']['type']}"
            elif row["mismatch"] is None:
                signature = "exact"
            else:
                signature = f"mismatch:{row['mismatch']['kind']}"
            signatures[signature] += 1
        best = [
            {
                "candidate_identity": row["candidate_identity"],
                "description_length": row["description_length"],
                "pair_diagnostics": pair_by_candidate[row["candidate_identity"]],
                "stage": row["stage"],
                "total_mismatch_score": row["total_mismatch_score"],
            }
            for row in ranked[:10]
        ]
        mismatch_rows.append(
            {
                "best_candidate_diagnostics": best,
                "diagnostic_signature_counts": dict(sorted(signatures.items())),
                "full_pair_diagnostics_record": "pair-execution-record.json",
                "task": task,
            }
        )
        if not exact_candidates:
            first = best[0]["pair_diagnostics"] if best else []
            if any(row["error"] is not None for row in first):
                relation = "candidate_precondition_or_relational_selection"
                hypothesis = "existing selectors or their bounded control compositions did not establish all required relations"
            elif any(
                row["mismatch"] is not None and row["mismatch"]["kind"] == "shape"
                for row in first
            ):
                relation = "output_extent_or_crop_concatenation_relation"
                hypothesis = "existing crop, transform, and concatenate compositions did not derive the required extent"
            else:
                relation = "cell_selection_color_or_render_relation"
                hypothesis = "existing mask, selection, fill, erase, and ray compositions did not reproduce the required changed cells"
            gap_rows.append(
                {
                    **facts,
                    "best_mismatch_signatures": best,
                    "disposition": disposition,
                    "evidence_only": True,
                    "first_unsatisfied_relation": relation,
                    "missing_capability_hypotheses": [hypothesis],
                    "primitive_proposal_created": False,
                }
            )
        task_rows.append(
            {
                "candidate_count": len(task_candidate_rows),
                "disposition": disposition,
                "elapsed_seconds": round(elapsed, 6),
                "exact_program_count": len(exact_candidates),
                "leave_one_out_stable": loo["stable"],
                "pair_executions": len(task_pair_rows),
                "path": task,
                "stop_reason": stop_reason,
                "timed_out": timed_out,
            }
        )

    if total_candidates > TOTAL_CANDIDATE_CEILING:
        raise RuntimeError("TOTAL_CANDIDATE_BUDGET")
    if len(task_rows) != len(TASKS) or {row["path"] for row in task_rows} != set(TASKS):
        raise RuntimeError("TASK_CLASSIFICATION_CARDINALITY")
    reusable_rows = []
    for identity, solved_tasks in sorted(exact_tasks_by_candidate.items()):
        if len(solved_tasks) >= 2:
            candidate = candidate_by_identity[identity]
            reusable_rows.append(
                {
                    "candidate_identity": identity,
                    "emission_authorized": False,
                    "normalized_program": candidate.record["program"],
                    "solved_task_count": len(solved_tasks),
                    "tasks": solved_tasks,
                }
            )
    dispositions = Counter(row["disposition"] for row in task_rows)
    completion = (
        "COMPLETE"
        if dispositions == {"TRAINING_EXACT_STABLE_PROGRAM_PROPOSED": len(TASKS)}
        else "COMPLETE_WITH_FINDINGS"
    )
    write_json(
        "candidate-ledger.json",
        {
            "rows": all_candidate_rows,
            "task_program_evaluations": total_candidates,
            "unique_program_identities_executed": len(
                {row["candidate_identity"] for row in all_candidate_rows}
            ),
        },
    )
    write_json(
        "pair-execution-record.json",
        {
            "diagnostics_retained_for_every_executed_candidate_pair": True,
            "row_count": len(all_pair_rows),
            "rows": all_pair_rows,
        },
    )
    write_json("mismatch-record.json", {"rows": mismatch_rows})
    write_json("exactness-record.json", {"rows": exactness_rows})
    write_json("leave-one-out-record.json", {"rows": loo_rows})
    write_json("ambiguity-record.json", {"rows": ambiguity_rows})
    write_json(
        "reusable-composition-record.json",
        {"non_emitting": True, "rows": reusable_rows},
    )
    write_json("gap-record.json", {"rows": gap_rows})
    write_json(
        "zero-effects.json",
        {
            "admitted_vocabulary_changes": 0,
            "corpus_insertions": 0,
            "default_solver_integrations": 0,
            "experiment_split_changes": 0,
            "fixed_coordinate_dispatches": 0,
            "hosted_model_calls": 0,
            "issue_1458_source_task_reopens": 0,
            "new_primitive_semantics": 0,
            "output_literal_dispatches": 0,
            "paper_claim_changes": 0,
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
            "classified_tasks": len(task_rows),
            "completion_state": completion,
            "disposition_counts": dict(sorted(dispositions.items())),
            "duplicate_tasks": 0,
            "hosted_model_calls": 0,
            "missing_tasks": 0,
            "protected_accesses": 0,
            "reusable_composition_candidates": len(reusable_rows),
            "scientific_retries": 0,
            "scientific_runs": 1,
            "silent_tasks": 0,
            "source_task_reopens": 0,
            "status": completion,
            "task_rows": task_rows,
            "test_input_accesses": 0,
            "test_output_accesses": 0,
            "total_pair_executions": len(all_pair_rows),
            "task_program_evaluations": total_candidates,
            "training_prefix_opens": len(custody_rows),
            "unique_program_identities_executed": len(
                {row["candidate_identity"] for row in all_candidate_rows}
            ),
            "unresolved_tasks": 0,
        },
    )
    write_json("evidence-index.json", _evidence_index({"evidence-index.json"}))
    print(
        canonical(
            {
                "dispositions": dict(sorted(dispositions.items())),
                "evidence_index": digest(TARGET / "evidence-index.json"),
                "result": "ISSUE_1463_SCIENTIFIC_RUN_COMPLETE",
                "terminal_token": completion,
            }
        ).decode().strip()
    )


def authenticate_scientific_manifest() -> dict[str, str]:
    required = {
        "scientific_harness_commit": SCIENTIFIC_HARNESS_COMMIT,
        "scientific_harness_blob_sha1": SCIENTIFIC_HARNESS_BLOB_SHA1,
        "scientific_run_commit": SCIENTIFIC_RUN_COMMIT,
        "scientific_run_index_blob_sha1": SCIENTIFIC_RUN_INDEX_BLOB_SHA1,
        "scientific_run_index_sha256": SCIENTIFIC_RUN_INDEX_SHA256,
    }
    if any(value is None for value in required.values()):
        raise RuntimeError("SCIENTIFIC_PROVENANCE_NOT_SEALED")
    harness_path = "research/issue_1463_existing_vocabulary_synthesis.py"
    harness_commit = gh_json(
        f"repos/moflaherty/arc-skill-engine/commits/{SCIENTIFIC_HARNESS_COMMIT}"
    )
    harness_content = gh_json(
        f"repos/moflaherty/arc-skill-engine/contents/{harness_path}"
        f"?ref={SCIENTIFIC_HARNESS_COMMIT}"
    )
    if (
        len(harness_commit.get("parents", [])) != 1
        or harness_commit["parents"][0]["sha"] != BASELINE
        or harness_content.get("path") != harness_path
        or harness_content.get("sha") != SCIENTIFIC_HARNESS_BLOB_SHA1
    ):
        raise RuntimeError("SCIENTIFIC_HARNESS_PROVENANCE")
    run_commit = gh_json(
        f"repos/moflaherty/arc-skill-engine/commits/{SCIENTIFIC_RUN_COMMIT}"
    )
    if (
        len(run_commit.get("parents", [])) != 1
        or run_commit["parents"][0]["sha"] != SCIENTIFIC_HARNESS_COMMIT
    ):
        raise RuntimeError("SCIENTIFIC_RUN_COMMIT_PROVENANCE")
    index_path = (
        "research/artifacts/issue-1463-existing-vocabulary-synthesis-v1/"
        "evidence-index.json"
    )
    content = gh_json(
        f"repos/moflaherty/arc-skill-engine/contents/{index_path}"
        f"?ref={SCIENTIFIC_RUN_COMMIT}"
    )
    if (
        content.get("path") != index_path
        or content.get("sha") != SCIENTIFIC_RUN_INDEX_BLOB_SHA1
        or content.get("encoding") != "base64"
    ):
        raise RuntimeError("SCIENTIFIC_RUN_INDEX_PROVENANCE")
    index_bytes = base64.b64decode("".join(content["content"].split()), validate=True)
    if sha256_bytes(index_bytes) != SCIENTIFIC_RUN_INDEX_SHA256:
        raise RuntimeError("SCIENTIFIC_RUN_INDEX_IDENTITY")
    index = json.loads(index_bytes)
    if index.get("self_excluding") is not True or index.get("verification_errors") != 0:
        raise RuntimeError("SCIENTIFIC_RUN_INDEX_SCHEMA")
    for row in index["rows"]:
        path = TARGET / row["path"]
        if path.stat().st_size != row["bytes"] or digest(path) != row["sha256"]:
            raise RuntimeError(f"SCIENTIFIC_RUN_ARTIFACT:{row['path']}")
    return {key: str(value) for key, value in required.items()}


def validate_pair_key_coverage(
    candidate_keys: list[tuple[str, str]],
    pair_rows: list[dict[str, Any]],
    expected_pair_counts: dict[str, int],
) -> None:
    expected = {
        (task, candidate, pair)
        for task, candidate in candidate_keys
        for pair in range(expected_pair_counts[task])
    }
    actual = [
        (row["task"], row["candidate_identity"], row["pair"])
        for row in pair_rows
    ]
    if len(actual) != len(set(actual)) or set(actual) != expected:
        raise RuntimeError("PRESERVATION_EXACT_PAIR_KEY_COVERAGE")


def preserve() -> dict[str, Any]:
    preflight(
        require_active=False,
        require_remote_baseline=False,
        require_source_checkout=False,
    )
    if not TARGET.is_dir():
        raise RuntimeError("EVIDENCE_ROOT_MISSING")
    verify_index(TARGET, "evidence-index.json")
    if digest(TARGET / "evidence-index.json") != SCIENTIFIC_RUN_INDEX_SHA256:
        raise RuntimeError("SCIENTIFIC_INDEX_DIGEST_DRIFT")
    scientific = authenticate_scientific_manifest()
    terminal = load_json(TARGET / "terminal-summary.json")
    zero = load_json(TARGET / "zero-effects.json")
    custody = load_json(TARGET / "training-custody.json")
    inventory = load_json(TARGET / "inventory-record.json")
    grammar = load_json(TARGET / "grammar-record.json")
    candidate_ledger = load_json(TARGET / "candidate-ledger.json")
    candidates = candidate_ledger["rows"]
    pair_rows = load_json(TARGET / "pair-execution-record.json")["rows"]
    exactness = load_json(TARGET / "exactness-record.json")["rows"]
    loo = {row["task"]: row for row in load_json(TARGET / "leave-one-out-record.json")["rows"]}
    task_program_evaluations = terminal.get(
        "task_program_evaluations",
        terminal.get("total_unique_executable_candidates"),
    )
    unique_program_identities = terminal.get(
        "unique_program_identities_executed",
        len({row["candidate_identity"] for row in candidates}),
    )
    inventory_strategy_literals = sum(
        row["kind"] == "strategy_literal" for row in inventory["inventory_rows"]
    )
    instantiated_strategy_literals = len(
        {
            row["program"]["operator"]
            for row in grammar["programs"]
            if row["stage"] == 2 and row["program"]["family"] == "strategy"
        }
    )
    if "total_unique_executable_candidates" in terminal:
        errata = load_json(TARGET / "evidence-errata.json")
        if (
            errata.get("original_field") != "total_unique_executable_candidates"
            or errata.get("original_value") != task_program_evaluations
            or errata.get("corrected_label") != "task_program_evaluations"
            or errata.get("corrected_value") != task_program_evaluations
            or errata.get("unique_program_identities_executed")
            != unique_program_identities
            or candidate_ledger.get("total_unique_executable_candidates")
            != task_program_evaluations
            or errata.get("exhaustion_scope")
            != "FROZEN_ISSUE_1463_GRAMMAR_ONLY"
            or errata.get("inventoried_strategy_literals")
            != inventory_strategy_literals
            or errata.get("instantiated_strategy_literals")
            != instantiated_strategy_literals
            or errata.get("uninstantiated_strategy_literals")
            != inventory_strategy_literals - instantiated_strategy_literals
        ):
            raise RuntimeError("PRESERVATION_STATISTIC_ERRATUM")
    if (
        terminal.get("scientific_runs") != 1
        or terminal.get("scientific_retries") != 0
        or terminal.get("training_prefix_opens") != 12
        or terminal.get("classified_tasks") != 12
        or terminal.get("missing_tasks") != 0
        or terminal.get("duplicate_tasks") != 0
        or terminal.get("silent_tasks") != 0
        or terminal.get("unresolved_tasks") != 0
        or task_program_evaluations != len(candidates)
        or task_program_evaluations > TOTAL_CANDIDATE_CEILING
        or unique_program_identities
        != len({row["candidate_identity"] for row in candidates})
        or unique_program_identities > MAX_CANDIDATES
        or any(value != 0 for value in zero.values())
    ):
        raise RuntimeError("PRESERVATION_TERMINAL_INVARIANT")
    if (
        custody.get("training_prefix_opens") != 12
        or [row["path"] for row in custody.get("rows", [])] != list(TASKS)
        or custody.get("development_test_input_bytes_read") != 0
        or custody.get("development_test_output_bytes_read") != 0
        or custody.get("protected_bytes_read") != 0
        or custody.get("issue_1458_source_task_reopens") != 0
    ):
        raise RuntimeError("PRESERVATION_CUSTODY_INVARIANT")
    candidate_keys = [(row["task"], row["candidate_identity"]) for row in candidates]
    if len(candidate_keys) != len(set(candidate_keys)):
        raise RuntimeError("PRESERVATION_CANDIDATE_DUPLICATE")
    expected_pair_counts = {
        row["path"]: row["training_pair_count"] for row in custody["rows"]
    }
    validate_pair_key_coverage(candidate_keys, pair_rows, expected_pair_counts)
    pair_by_key: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in pair_rows:
        pair_by_key.setdefault((row["task"], row["candidate_identity"]), []).append(row)
    for row in candidates:
        if row["exact"] and any(
            pair["error"] is not None or pair["mismatch"] is not None
            for pair in pair_by_key[row["task"], row["candidate_identity"]]
        ):
            raise RuntimeError("PRESERVATION_FALSE_EXACTNESS")
    allowed = {
        "TRAINING_EXACT_STABLE_PROGRAM_PROPOSED",
        "TRAINING_EXACT_AMBIGUOUS_PROGRAMS_QUARANTINED",
        "EXISTING_VOCABULARY_EXHAUSTED_GAP_RECORDED",
        "TIMED_OUT_GAP_RECORDED",
        "ONTOLOGY_DECISION_REQUIRED",
    }
    if (
        len(exactness) != 12
        or {row["task"] for row in exactness} != set(TASKS)
        or any(row["disposition"] not in allowed for row in exactness)
    ):
        raise RuntimeError("PRESERVATION_CLASSIFICATION")
    for row in exactness:
        if row["disposition"] == "TRAINING_EXACT_STABLE_PROGRAM_PROPOSED" and (
            row["proposed_program"] is None or not loo[row["task"]]["stable"]
        ):
            raise RuntimeError("PRESERVATION_STABLE_PROPOSAL")
    return {
        "classified_tasks": 12,
        "exhaustion_scope": "FROZEN_ISSUE_1463_GRAMMAR_ONLY",
        "frozen_grammar_sha256": digest(TARGET / "grammar-record.json"),
        "instantiated_strategy_literals": instantiated_strategy_literals,
        "inventoried_strategy_literals": inventory_strategy_literals,
        "protected_accesses": 0,
        "result": "PASS",
        "scientific_retries": 0,
        "source_task_reopens": 0,
        "task_program_evaluations": task_program_evaluations,
        "test_input_accesses": 0,
        "test_output_accesses": 0,
        "training_prefix_opens": 12,
        "unique_program_identities_executed": unique_program_identities,
        **scientific,
    }


def publish() -> None:
    preservation = preserve()
    commands = (
        (
            "python",
            "-m",
            "ruff",
            "check",
            "research/issue_1463_existing_vocabulary_synthesis.py",
            "tests/research/test_issue_1463_existing_vocabulary_synthesis.py",
        ),
        (
            "python",
            "-m",
            "pytest",
            "tests/research/test_issue_1463_existing_vocabulary_synthesis.py",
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
    prior_runs = 0
    if (TARGET / "validation-record.json").is_file():
        prior_runs = load_json(TARGET / "validation-record.json").get(
            "publication_validation_runs", 1
        )
    write_json(
        "preservation-record.json",
        {"post_scientific_run": preservation, "result": "PASS"},
    )
    write_json(
        "validation-record.json",
        {
            "publication_validation_runs": prior_runs + 1,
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
    postpublication = preserve()
    print(
        canonical(
            {
                "postpublication_preservation": postpublication["result"],
                "publication_evidence_index": digest(
                    TARGET / "publication-evidence-index.json"
                ),
                "result": "ISSUE_1463_PUBLICATION_PASS",
                "validation": "PASS",
            }
        ).decode().strip()
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "mode", choices=("qualify", "preflight", "run", "preserve", "publish")
    )
    arguments = parser.parse_args()
    if arguments.mode == "qualify":
        candidates = candidate_grammar()
        print(
            canonical(
                {
                    "candidates": len(candidates),
                    "qualification": qualify_grammar(candidates)["result"],
                    "result": "ISSUE_1463_QUALIFICATION_PASS",
                }
            ).decode().strip()
        )
    elif arguments.mode == "preflight":
        authority, split, _, inventory, candidates, qualification = preflight(
            require_active=True,
            require_remote_baseline=True,
            require_source_checkout=True,
        )
        print(
            canonical(
                {
                    "authority_comment": authority["selection_comment_id"],
                    "candidates": len(candidates),
                    "inventory": inventory["inventory_count"],
                    "qualification": qualification["result"],
                    "result": "ISSUE_1463_PREFLIGHT_PASS",
                    "tasks": split["allowlist_count"],
                }
            ).decode().strip()
        )
    elif arguments.mode == "run":
        run()
    elif arguments.mode == "preserve":
        print(canonical(preserve()).decode().strip())
    else:
        publish()


if __name__ == "__main__":
    main()
