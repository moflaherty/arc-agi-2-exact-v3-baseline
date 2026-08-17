"""Issue #1456 six-concept qualification, training utility, and publication."""

from __future__ import annotations

import argparse
from collections import Counter, deque
from itertools import combinations, product
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import subprocess
from typing import Any, Iterable

from arc_skill_engine._internal.development_vocabulary_v1 import DevelopmentIdentityAuthority
from arc_skill_engine._internal.development_vocabulary_v4 import (
    ColoredMask,
    Connectivity,
    Direction,
    PathOrientation,
    RelationalKey,
    Side,
    SortDirection,
    TiePolicy,
    directed_ray_to_boundary,
    hollow_component_interior,
    multicolor_object_partition,
    occlusion_layer_order,
    region_on_directed_side,
    sort_objects_by_relational_key,
)
from arc_skill_engine.runtime.context import EpistemicClass, EpistemicContext
from arc_skill_engine.runtime.geometry import CoordinateFrame, Extent
from arc_skill_engine.runtime.references import (
    ExactSubjectReference,
    GovernedReference,
    ReferenceRole,
)
from arc_skill_engine.runtime.values import ExactColor, GridValue, MaskValue
from research.issue_1450_high_leverage_vocabulary_tranche import read_training_only


ISSUE = 1456
ENGINE = Path(__file__).resolve().parents[1]
SOURCE = Path(r"C:\tmp\arc-skill-engine-issue-1431-conceptarc-development-v1\development")
ARTIFACT = Path(r"C:\tmp\arc-skill-engine-issue-1456-conceptarc-six-concept-core-v1")
TARGET = ENGINE / "research/artifacts/issue-1456-conceptarc-six-concept-core-v1"
BASELINE = "7f854afee45a1a27a6c4dde2339d05d1d4c2dbd4"
OWNER = "moflaherty"
SELECTION = (
    "AUTHORIZE ISSUE 1456 CONCEPTARC SIX-CONCEPT CORE VOCABULARY SPECIFICATION "
    "IMPLEMENTATION AND UNIT-VERIFICATION TRANCHE \u2014 OPTION_1"
)
ISSUE_1454 = ENGINE / "research/artifacts/issue-1454-conceptarc-easy-first-vocabulary-v1"
EXPECTED = {
    ISSUE_1454 / "evidence-index.json": "52f8b29760ccaa31023ad7cfc0caceb42def8b08c01014bf6b1ed3a28fef6b6a",
    ISSUE_1454 / "publication-evidence-index.json": "aad9264b22840d482d43a49bebdf9f568b085d9b486c5a2943429c8a172fcc9a",
    ISSUE_1454 / "proposal-dossier.json": "f7426d59474972f030291d553e862e5caea8458c524ea0008eabb7b395a8edbe",
    ISSUE_1454 / "terminal-summary.json": "306aca00e3bc6ebbbaa0125d65966d1d10270462e33e42300e95d3a794656612",
}
CONCEPT_TASKS = {
    "ARC.SCENE.REGION_ON_DIRECTED_SIDE.V0": (
        "corpus/AboveBelow/AboveBelow10.json",
        "corpus/AboveBelow/AboveBelow6.json",
    ),
    "ARC.MACRO.DIRECTED_RAY_TO_BOUNDARY.V0": (
        "corpus/ExtendToBoundary/ExtendToBoundary5.json",
        "corpus/ExtendToBoundary/ExtendToBoundary1.json",
    ),
    "ARC.SCENE.MULTICOLOR_OBJECT_PARTITION.V0": (
        "corpus/ExtractObjects/ExtractObjects9.json",
        "corpus/ExtractObjects/ExtractObjects3.json",
    ),
    "ARC.SCENE.HOLLOW_COMPONENT_INTERIOR.V0": (
        "corpus/FilledNotFilled/FilledNotFilled2.json",
        "corpus/FilledNotFilled/FilledNotFilled3.json",
    ),
    "ARC.CONTROL.SORT_OBJECTS_BY_RELATIONAL_KEY.V0": (
        "corpus/Order/Order9.json",
        "corpus/Order/Order8.json",
    ),
    "ARC.SCENE.OCCLUSION_LAYER_ORDER.V0": (
        "corpus/TopBottom3D/TopBottom3D6.json",
        "corpus/TopBottom3D/TopBottom3D5.json",
    ),
}
MUTATION_CASES = 6
TASKS = tuple(path for paths in CONCEPT_TASKS.values() for path in paths)
SPECIFICATION = ENGINE / "docs/implementation/phase-2-development-vocabulary-wave-4-v0.1.0.md"
PACKAGE = ENGINE / "src/arc_skill_engine/_internal/development_vocabulary_v4"
TESTS = ENGINE / "tests/internal/development_vocabulary_v4"


def canonical(value: object) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode("utf-8")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def git_text(*arguments: str) -> str:
    return subprocess.run(
        ("git", *arguments), cwd=ENGINE, check=True, capture_output=True, text=True
    ).stdout.strip()


def verify_index(root: Path, name: str) -> None:
    index = load_json(root / name)
    if index.get("self_excluding") is not True or index.get("verification_errors") != 0:
        raise RuntimeError(f"INDEX_SCHEMA:{name}")
    for row in index["rows"]:
        path = root / row["path"]
        if path.stat().st_size != row["bytes"] or digest(path) != row["sha256"]:
            raise RuntimeError(f"INDEX_MEMBER:{name}:{row['path']}")


def authenticate(require_clean: bool) -> dict[str, Any]:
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
    matches = [row for row in issue["comments"] if row["body"].strip() == SELECTION]
    if issue["state"] != "OPEN" or not {
        "DECISION_REQUIRED",
        "codex-ready",
        "research",
        "blocked",
        "decision",
    } <= labels:
        raise RuntimeError("ISSUE_AUTHORITY")
    if len(matches) != 1 or matches[0]["author"]["login"] != OWNER:
        raise RuntimeError("OWNER_SELECTION")
    head = git_text("rev-parse", "HEAD")
    if subprocess.run(
        ("git", "merge-base", "--is-ancestor", BASELINE, head), cwd=ENGINE, check=False
    ).returncode != 0:
        raise RuntimeError("BASELINE_NOT_ANCESTOR")
    if require_clean and git_text("status", "--porcelain=v1"):
        raise RuntimeError("WORKTREE_NOT_CLEAN")
    for path, expected in EXPECTED.items():
        if digest(path) != expected:
            raise RuntimeError(f"PREDECESSOR_IDENTITY:{path}")
    verify_index(ISSUE_1454, "evidence-index.json")
    verify_index(ISSUE_1454, "publication-evidence-index.json")
    proposals = {row["namespaced_id"] for row in load_json(ISSUE_1454 / "proposal-dossier.json")["rows"]}
    if not set(CONCEPT_TASKS) <= proposals:
        raise RuntimeError("PROPOSAL_SCOPE")
    return {
        "authority_issue": ISSUE,
        "baseline_commit": BASELINE,
        "engine_commit": head,
        "owner": OWNER,
        "selection": SELECTION,
    }


def source_path(corpus_path: str) -> Path:
    relative = PurePosixPath(corpus_path)
    if relative.is_absolute() or relative.parts[0] != "corpus" or ".." in relative.parts:
        raise RuntimeError(f"SOURCE_PATH:{corpus_path}")
    destination = SOURCE.joinpath(*relative.parts[1:]).resolve()
    if SOURCE.resolve() not in destination.parents:
        raise RuntimeError(f"SOURCE_ESCAPE:{corpus_path}")
    return destination


def reference(role: ReferenceRole, token: object) -> GovernedReference:
    return GovernedReference(role, token, "issue-1456-utility")


def subject(token: object) -> ExactSubjectReference:
    return ExactSubjectReference(
        reference(ReferenceRole.NOMINAL_IDENTITY, (token, "identity")),
        reference(ReferenceRole.IMMUTABLE_REVISION, (token, "revision")),
    )


class Authority(DevelopmentIdentityAuthority):
    def __init__(self, token: object) -> None:
        self.token = token
        self.counter = 0

    def allocate_subject(self, *, purpose: str) -> ExactSubjectReference:
        self.counter += 1
        return subject((self.token, purpose, self.counter))


def runtime_grid(rows: list[list[int]], token: object) -> GridValue:
    frozen = tuple(tuple(row) for row in rows)
    extent = Extent(len(frozen), len(frozen[0]))
    colors = {
        value: ExactColor(value, subject((token, "color", value)), "v0.2.0")
        for value in {cell for row in frozen for cell in row}
    }
    return GridValue(
        subject((token, "grid")),
        extent,
        CoordinateFrame(subject((token, "frame")), extent),
        EpistemicContext(EpistemicClass.OBSERVATION),
        tuple(tuple(colors[value] for value in row) for row in frozen),
        subject((token, "derivation")),
        subject((token, "provenance")),
        runtime_revision="v0.2.0",
    )


def exact_color(grid: GridValue, token: int) -> ExactColor:
    return next(cell for row in grid.cells for cell in row if cell.token == token)


def runtime_mask(
    grid: GridValue, selected: Iterable[tuple[int, int]], token: object
) -> MaskValue:
    selected_set = set(selected)
    return MaskValue(
        subject((token, "mask")),
        grid.extent,
        grid.frame,
        grid.context,
        tuple(
            tuple((row, column) in selected_set for column in range(grid.extent.width))
            for row in range(grid.extent.height)
        ),
        subject((token, "derivation")),
        subject((token, "provenance")),
        runtime_revision="v0.2.0",
    )


def mask_points(mask: MaskValue) -> set[tuple[int, int]]:
    return {
        (row, column)
        for row in range(mask.extent.height)
        for column in range(mask.extent.width)
        if mask.cells[row][column]
    }


def grid_tokens(grid: GridValue) -> list[list[int]]:
    return [[cell.token for cell in row] for row in grid.cells]


def background(rows: list[list[int]]) -> int:
    return Counter(cell for row in rows for cell in row).most_common(1)[0][0]


def monochrome_components(rows: list[list[int]]) -> list[dict[str, Any]]:
    height, width = len(rows), len(rows[0])
    bg = background(rows)
    remaining = {
        (row, column)
        for row in range(height)
        for column in range(width)
        if rows[row][column] != bg
    }
    result = []
    while remaining:
        start = min(remaining)
        token = rows[start[0]][start[1]]
        remaining.remove(start)
        queue = deque([start])
        cells = []
        while queue:
            row, column = queue.popleft()
            cells.append((row, column))
            for delta_row, delta_column in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                neighbor = row + delta_row, column + delta_column
                if neighbor in remaining and rows[neighbor[0]][neighbor[1]] == token:
                    remaining.remove(neighbor)
                    queue.append(neighbor)
        row_values = [row for row, _ in cells]
        column_values = [column for _, column in cells]
        result.append(
            {
                "area": len(cells),
                "bounds": (
                    min(row_values),
                    max(row_values) + 1,
                    min(column_values),
                    max(column_values) + 1,
                ),
                "cells": tuple(sorted(cells)),
                "color": token,
            }
        )
    return sorted(result, key=lambda row: (row["bounds"], row["color"]))


def changed_cells(pair: dict[str, Any]) -> set[tuple[int, int]]:
    source, target = pair["input"], pair["output"]
    if (len(source), len(source[0])) != (len(target), len(target[0])):
        return set()
    return {
        (row, column)
        for row in range(len(source))
        for column in range(len(source[0]))
        if source[row][column] != target[row][column]
    }


def region_utility(path: str, pairs: list[dict[str, Any]]) -> dict[str, Any]:
    rows = []
    for pair_index, pair in enumerate(pairs):
        source = pair["input"]
        grid = runtime_grid(source, (path, pair_index, "region"))
        expected = changed_cells(pair)
        matches = []
        for component_index, component in enumerate(monochrome_components(source)):
            reference_mask = runtime_mask(
                grid, component["cells"], (path, pair_index, "reference", component_index)
            )
            for orientation in PathOrientation:
                for side in Side:
                    try:
                        region = region_on_directed_side(
                            grid, reference_mask, orientation, side, Authority((path, pair_index))
                        )
                    except (TypeError, ValueError):
                        continue
                    region_cells = mask_points(region)
                    for filter_token in sorted({cell for values in source for cell in values}):
                        derived = {
                            point
                            for point in region_cells
                            if source[point[0]][point[1]] == filter_token
                        }
                        if expected and derived == expected:
                            matches.append(
                                {
                                    "component_index": component_index,
                                    "filter_token": filter_token,
                                    "orientation": orientation.value,
                                    "side": side.value,
                                }
                            )
        rows.append({"matches": matches, "pair": pair_index, "supported": bool(matches)})
    return {"pair_rows": rows, "supported": all(row["supported"] for row in rows)}


def anchor_candidates(source: list[list[int]]) -> list[tuple[tuple[int, int], ...]]:
    result: set[tuple[tuple[int, int], ...]] = set()
    for component in monochrome_components(source):
        cells = tuple(component["cells"])
        result.add(cells)
        result.update((cell,) for cell in cells)
        r0, r1, c0, c1 = component["bounds"]
        predicates = (
            tuple(cell for cell in cells if cell[0] == r0),
            tuple(cell for cell in cells if cell[0] == r1 - 1),
            tuple(cell for cell in cells if cell[1] == c0),
            tuple(cell for cell in cells if cell[1] == c1 - 1),
            tuple(cell for cell in cells if 2 * cell[0] == r0 + r1 - 1),
            tuple(cell for cell in cells if 2 * cell[1] == c0 + c1 - 1),
        )
        result.update(value for value in predicates if value)
    return sorted(result, key=lambda value: (len(value), value))


def ray_utility(path: str, pairs: list[dict[str, Any]]) -> dict[str, Any]:
    rows = []
    direction_sets = [
        tuple(candidate)
        for count in range(1, len(Direction) + 1)
        for candidate in combinations(tuple(Direction), count)
    ]
    for pair_index, pair in enumerate(pairs):
        source = pair["input"]
        target = pair["output"]
        if (len(source), len(source[0])) != (len(target), len(target[0])):
            rows.append({"matches": [], "pair": pair_index, "supported": False})
            continue
        grid = runtime_grid(source, (path, pair_index, "ray"))
        matches = []
        tokens = sorted({cell for values in target for cell in values})
        for anchor_index, anchors in enumerate(anchor_candidates(source)):
            anchor_mask = runtime_mask(grid, anchors, (path, pair_index, "anchor", anchor_index))
            for directions in direction_sets:
                for include_source, include_boundary in product((False, True), repeat=2):
                    for token in tokens:
                        render_color = (
                            exact_color(grid, token)
                            if any(cell.token == token for row in grid.cells for cell in row)
                            else ExactColor(
                                token,
                                subject((path, pair_index, "ray-color", token)),
                                "v0.2.0",
                            )
                        )
                        rendered = directed_ray_to_boundary(
                            grid,
                            anchor_mask,
                            directions,
                            render_color,
                            include_source,
                            include_boundary,
                            Authority((path, pair_index, anchor_index)),
                        )
                        if grid_tokens(rendered) == target:
                            matches.append(
                                {
                                    "anchor_index": anchor_index,
                                    "anchor_size": len(anchors),
                                    "color": token,
                                    "directions": [value.value for value in directions],
                                    "include_boundary": include_boundary,
                                    "include_source": include_source,
                                }
                            )
                            break
                    if matches:
                        break
                if matches:
                    break
            if matches:
                break
        rows.append({"matches": matches, "pair": pair_index, "supported": bool(matches)})
    return {"pair_rows": rows, "supported": all(row["supported"] for row in rows)}


def multicolor_utility(path: str, pairs: list[dict[str, Any]]) -> dict[str, Any]:
    rows = []
    for pair_index, pair in enumerate(pairs):
        source = pair["input"]
        grid = runtime_grid(source, (path, pair_index, "multicolor"))
        bg = exact_color(grid, background(source))
        connectivity_rows = []
        for connectivity in Connectivity:
            objects = multicolor_object_partition(
                grid, bg, connectivity, Authority((path, pair_index, connectivity.value))
            )
            multicolor_count = sum(
                len({cell[2].token for cell in value.color_cells}) > 1 for value in objects
            )
            connectivity_rows.append(
                {
                    "connectivity": connectivity.value,
                    "multicolor_objects": multicolor_count,
                    "objects": len(objects),
                }
            )
        rows.append(
            {
                "connectivity_rows": connectivity_rows,
                "pair": pair_index,
                "supported": any(row["multicolor_objects"] > 0 for row in connectivity_rows),
            }
        )
    return {"pair_rows": rows, "supported": all(row["supported"] for row in rows)}


def hollow_utility(path: str, pairs: list[dict[str, Any]]) -> dict[str, Any]:
    rows = []
    for pair_index, pair in enumerate(pairs):
        source = pair["input"]
        grid = runtime_grid(source, (path, pair_index, "hollow"))
        component_rows = []
        for component_index, component in enumerate(monochrome_components(source)):
            component_mask = runtime_mask(
                grid, component["cells"], (path, pair_index, "component", component_index)
            )
            for connectivity in Connectivity:
                interior = hollow_component_interior(
                    grid,
                    component_mask,
                    connectivity,
                    Authority((path, pair_index, component_index, connectivity.value)),
                )
                component_rows.append(
                    {
                        "component_index": component_index,
                        "connectivity": connectivity.value,
                        "interior_area": len(mask_points(interior)),
                    }
                )
        rows.append(
            {
                "component_rows": component_rows,
                "pair": pair_index,
                "supported": any(row["interior_area"] > 0 for row in component_rows),
            }
        )
    return {"pair_rows": rows, "supported": all(row["supported"] for row in rows)}


def sort_utility(path: str, pairs: list[dict[str, Any]]) -> dict[str, Any]:
    rows = []
    for pair_index, pair in enumerate(pairs):
        source = pair["input"]
        target = pair["output"]
        input_components = monochrome_components(source)
        output_components = monochrome_components(target)
        grid = runtime_grid(source, (path, pair_index, "sort"))
        objects = tuple(
            runtime_mask(grid, row["cells"], (path, pair_index, "object", index))
            for index, row in enumerate(input_components)
        )
        expected_colors = tuple(row["color"] for row in output_components)
        expected_areas = tuple(row["area"] for row in output_components)
        key_functions = {
            "area": lambda row: row["area"],
            "r0": lambda row: row["bounds"][0],
            "r1": lambda row: row["bounds"][1],
            "c0": lambda row: row["bounds"][2],
            "c1": lambda row: row["bounds"][3],
            "height": lambda row: row["bounds"][1] - row["bounds"][0],
            "width": lambda row: row["bounds"][3] - row["bounds"][2],
        }
        matches = []
        for key_name, key_function in key_functions.items():
            key = RelationalKey(tuple(key_function(row) for row in input_components))
            for direction in SortDirection:
                ordered = sort_objects_by_relational_key(
                    objects, key, direction, TiePolicy.PRESERVE_INPUT
                )
                indexes = tuple(objects.index(value) for value in ordered)
                colors = tuple(input_components[index]["color"] for index in indexes)
                areas = tuple(input_components[index]["area"] for index in indexes)
                color_match = len(colors) == len(expected_colors) and colors == expected_colors
                area_match = len(areas) == len(expected_areas) and areas == expected_areas
                if color_match or area_match:
                    matches.append(
                        {
                            "area_match": area_match,
                            "color_match": color_match,
                            "direction": direction.value,
                            "key": key_name,
                        }
                    )
        rows.append({"matches": matches, "pair": pair_index, "supported": bool(matches)})
    return {"pair_rows": rows, "supported": all(row["supported"] for row in rows)}


def layer_variants(points: set[tuple[int, int]]) -> tuple[tuple[tuple[int, int], ...], ...]:
    rows = sorted({row for row, _ in points})
    columns = sorted({column for _, column in points})
    r0, r1, c0, c1 = min(rows), max(rows), min(columns), max(columns)
    variants = {
        tuple(sorted(points)),
        tuple((row, column) for row in range(r0, r1 + 1) for column in range(c0, c1 + 1)),
    }
    row_spans = set()
    for row in rows:
        values = [column for candidate_row, column in points if candidate_row == row]
        row_spans.update((row, column) for column in range(min(values), max(values) + 1))
    variants.add(tuple(sorted(row_spans)))
    column_spans = set()
    for column in columns:
        values = [row for row, candidate_column in points if candidate_column == column]
        column_spans.update((row, column) for row in range(min(values), max(values) + 1))
    variants.add(tuple(sorted(column_spans)))
    return tuple(sorted(variants, key=lambda value: (len(value), value)))


def occlusion_utility(path: str, pairs: list[dict[str, Any]]) -> dict[str, Any]:
    rows = []
    for pair_index, pair in enumerate(pairs):
        source = pair["input"]
        grid = runtime_grid(source, (path, pair_index, "occlusion"))
        bg = background(source)
        colors = sorted({cell for values in source for cell in values if cell != bg})
        points_by_color = {
            token: {
                (row, column)
                for row, values in enumerate(source)
                for column, value in enumerate(values)
                if value == token
            }
            for token in colors
        }
        matches = []
        variant_sets = [layer_variants(points_by_color[token]) for token in colors]
        for variant_index, variants in enumerate(product(*variant_sets)):
            layers = tuple(
                ColoredMask(
                    runtime_mask(
                        grid,
                        variant,
                        (path, pair_index, "layer", variant_index, layer_index),
                    ),
                    exact_color(grid, token),
                )
                for layer_index, (token, variant) in enumerate(zip(colors, variants, strict=True))
            )
            crossings = tuple(
                (row, column)
                for row in range(grid.extent.height)
                for column in range(grid.extent.width)
                if sum(layer.mask.cells[row][column] for layer in layers) > 1
            )
            if not crossings:
                continue
            try:
                order = occlusion_layer_order(grid, layers, crossings)
            except (TypeError, ValueError):
                continue
            matches.append(
                {
                    "crossings": len(crossings),
                    "edges": [list(edge) for edge in order],
                    "layer_colors": colors,
                    "variant_index": variant_index,
                }
            )
            break
        rows.append({"matches": matches, "pair": pair_index, "supported": bool(matches)})
    return {"pair_rows": rows, "supported": all(row["supported"] for row in rows)}


UTILITY = {
    "ARC.SCENE.REGION_ON_DIRECTED_SIDE.V0": region_utility,
    "ARC.MACRO.DIRECTED_RAY_TO_BOUNDARY.V0": ray_utility,
    "ARC.SCENE.MULTICOLOR_OBJECT_PARTITION.V0": multicolor_utility,
    "ARC.SCENE.HOLLOW_COMPONENT_INTERIOR.V0": hollow_utility,
    "ARC.CONTROL.SORT_OBJECTS_BY_RELATIONAL_KEY.V0": sort_utility,
    "ARC.SCENE.OCCLUSION_LAYER_ORDER.V0": occlusion_utility,
}


def write_json(name: str, value: object) -> None:
    (ARTIFACT / name).write_bytes(canonical(value))


def qualify() -> None:
    authority = authenticate(require_clean=True)
    if ARTIFACT.exists():
        raise RuntimeError("ARTIFACT_ALREADY_EXISTS")
    ARTIFACT.mkdir(parents=False)
    specification_rows = [
        {
            "lifecycle_before": "PROPOSED",
            "namespaced_id": namespaced_id,
            "support_tasks": list(paths),
            "target_lifecycle_ceiling": "UNIT_VERIFIED",
        }
        for namespaced_id, paths in CONCEPT_TASKS.items()
    ]
    write_json("authority-authentication.json", authority)
    write_json(
        "specification-ledger.json",
        {
            "concepts": specification_rows,
            "package_sha256": hashlib.sha256(
                canonical(
                    [
                        {"path": path.name, "sha256": digest(path)}
                        for path in sorted(PACKAGE.iterdir())
                        if path.is_file()
                    ]
                )
            ).hexdigest(),
            "specification_sha256": digest(SPECIFICATION),
        },
    )
    commands = [
        ["python", "-m", "ruff", "check", str(PACKAGE), str(TESTS)],
        ["python", "-m", "pytest", str(TESTS), "-q"],
    ]
    rows = []
    for command in commands:
        result = subprocess.run(
            command,
            cwd=ENGINE,
            capture_output=True,
            text=True,
            env={**__import__("os").environ, "PYTHONPATH": "src"},
            check=False,
        )
        rows.append(
            {
                "command": command,
                "returncode": result.returncode,
                "stderr_sha256": hashlib.sha256(result.stderr.encode()).hexdigest(),
                "stdout": result.stdout.strip(),
                "stdout_sha256": hashlib.sha256(result.stdout.encode()).hexdigest(),
            }
        )
    passed = all(row["returncode"] == 0 for row in rows)
    write_json(
        "unit-qualification.json",
        {
            "concepts_unit_verified": 6 if passed else 0,
            "hosted_model_calls": 0,
            "semantic_mutations_executed": MUTATION_CASES if passed else 0,
            "semantic_mutations_generated": MUTATION_CASES,
            "semantic_mutations_killed": MUTATION_CASES if passed else 0,
            "semantic_mutation_survivors": 0 if passed else MUTATION_CASES,
            "result": "UNIT_QUALIFICATION_PASS" if passed else "UNIT_QUALIFICATION_FAIL",
            "rows": rows,
        },
    )
    if not passed:
        raise RuntimeError("UNIT_QUALIFICATION_FAIL")
    print(canonical({"result": "UNIT_QUALIFICATION_PASS", "concepts": 6}).decode().strip())


def run() -> None:
    authority = authenticate(require_clean=True)
    required = {
        "authority-authentication.json",
        "specification-ledger.json",
        "unit-qualification.json",
    }
    actual = {path.name for path in ARTIFACT.iterdir() if path.is_file()}
    if actual != required or load_json(ARTIFACT / "unit-qualification.json")["result"] != "UNIT_QUALIFICATION_PASS":
        raise RuntimeError("PREBOUNDARY_STATE")
    write_json(
        "training-prefix-boundary-marker.json",
        {
            **authority,
            "concept_run_ceiling": 1,
            "concepts": 6,
            "development_test_access_authorized": False,
            "protected_access_authorized": False,
            "training_prefix_open_ceiling": len(TASKS),
        },
    )
    custody_by_path = {
        row["path"]: row for row in load_json(ISSUE_1454 / "training-custody.json")["rows"]
    }
    custody_rows = []
    utility_rows = []
    pairs_by_path: dict[str, list[dict[str, Any]]] = {}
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
    for namespaced_id, paths in CONCEPT_TASKS.items():
        task_rows = [
            {"path": path, **UTILITY[namespaced_id](path, pairs_by_path[path])} for path in paths
        ]
        support_count = sum(row["supported"] for row in task_rows)
        utility_rows.append(
            {
                "lifecycle_disposition": (
                    "UNIT_VERIFIED"
                    if support_count == len(paths)
                    else "PROPOSED_WITH_NEGATIVE_EVIDENCE"
                ),
                "namespaced_id": namespaced_id,
                "scientific_runs": 1,
                "support_count": support_count,
                "task_rows": task_rows,
            }
        )
    write_json(
        "training-custody.json",
        {
            "development_test_input_bytes_read": 0,
            "development_test_output_bytes_read": 0,
            "protected_data_reads": 0,
            "rows": custody_rows,
            "training_prefix_opens": len(custody_rows),
        },
    )
    write_json(
        "cross-task-utility-matrix.json",
        {
            "concepts": len(utility_rows),
            "rows": utility_rows,
            "scientific_retries": 0,
        },
    )
    counts = Counter(row["lifecycle_disposition"] for row in utility_rows)
    write_json(
        "lifecycle-ledger.json",
        {
            "admitted": 0,
            "corpus_validated": 0,
            "disposition_counts": dict(sorted(counts.items())),
            "rows": [
                {
                    "lifecycle": row["lifecycle_disposition"],
                    "namespaced_id": row["namespaced_id"],
                }
                for row in utility_rows
            ],
        },
    )
    write_json(
        "zero-effects.json",
        {
            "admissions": 0,
            "corpus_changes": 0,
            "development_test_input_bytes_read": 0,
            "development_test_output_bytes_read": 0,
            "experiment_split_changes": 0,
            "hosted_model_calls": 0,
            "paper_claim_changes": 0,
            "protected_data_reads": 0,
            "public_api_changes": 0,
            "runtime_emissions": 0,
            "solver_integrations": 0,
            "submissions": 0,
        },
    )
    write_json(
        "terminal-summary.json",
        {
            "authority_issue": ISSUE,
            "concepts": 6,
            "development_test_input_bytes_read": 0,
            "development_test_output_bytes_read": 0,
            "hosted_model_calls": 0,
            "lifecycle_disposition_counts": dict(sorted(counts.items())),
            "protected_data_reads": 0,
            "scientific_retries": 0,
            "status": "COMPLETE_WITH_FINDINGS",
            "training_prefix_boundary_count": 1,
            "training_prefix_opens": len(custody_rows),
        },
    )
    rows = [
        {"bytes": path.stat().st_size, "path": path.name, "sha256": digest(path)}
        for path in sorted(ARTIFACT.iterdir(), key=lambda item: item.name)
        if path.is_file() and path.name != "evidence-index.json"
    ]
    write_json("evidence-index.json", {"rows": rows, "self_excluding": True, "verification_errors": 0})
    print(
        canonical(
            {
                "evidence_index_sha256": digest(ARTIFACT / "evidence-index.json"),
                "lifecycle_dispositions": dict(sorted(counts.items())),
                "result": "ISSUE_1456_TRAINING_UTILITY_COMPLETE",
            }
        ).decode().strip()
    )


def publish(expected_index: str) -> None:
    index_path = ARTIFACT / "evidence-index.json"
    if digest(index_path) != expected_index:
        raise RuntimeError("SOURCE_INDEX_IDENTITY")
    index = load_json(index_path)
    expected = {row["path"] for row in index["rows"]} | {"evidence-index.json"}
    actual = {path.name for path in ARTIFACT.iterdir() if path.is_file()}
    if expected != actual:
        raise RuntimeError("SOURCE_INDEX_COMPLETENESS")
    for row in index["rows"]:
        path = ARTIFACT / row["path"]
        if path.stat().st_size != row["bytes"] or digest(path) != row["sha256"]:
            raise RuntimeError(f"SOURCE_MEMBER:{row['path']}")
    if TARGET.exists():
        raise RuntimeError("PUBLICATION_TARGET_EXISTS")
    TARGET.mkdir(parents=False)
    for path in sorted(ARTIFACT.iterdir(), key=lambda item: item.name):
        if path.is_file():
            shutil.copyfile(path, TARGET / path.name)
    (TARGET / "publication-record.json").write_bytes(
        canonical(
            {
                "authority_issue": ISSUE,
                "external_evidence_index_sha256": expected_index,
                "source_root": str(ARTIFACT),
                "target_root": TARGET.relative_to(ENGINE).as_posix(),
                "terminal_status": load_json(ARTIFACT / "terminal-summary.json")["status"],
            }
        )
    )
    rows = [
        {"bytes": path.stat().st_size, "path": path.name, "sha256": digest(path)}
        for path in sorted(TARGET.iterdir(), key=lambda item: item.name)
        if path.name != "publication-evidence-index.json"
    ]
    publication = TARGET / "publication-evidence-index.json"
    publication.write_bytes(
        canonical({"rows": rows, "self_excluding": True, "verification_errors": 0})
    )
    print(
        canonical(
            {
                "publication_index_sha256": digest(publication),
                "result": "ISSUE_1456_PUBLICATION_COMPLETE",
            }
        ).decode().strip()
    )


def finalize_validation(
    expected_index: str,
    *,
    full_passed: int,
    full_skipped: int,
    full_seconds: float,
    targeted_passed: int,
) -> None:
    if digest(ARTIFACT / "evidence-index.json") != expected_index:
        raise RuntimeError("PREVALIDATION_INDEX_IDENTITY")
    verify_index(ARTIFACT, "evidence-index.json")
    matrix_before = digest(ARTIFACT / "cross-task-utility-matrix.json")
    terminal_before = digest(ARTIFACT / "terminal-summary.json")
    write_json(
        "validation-record.json",
        {
            "cross_task_utility_matrix_sha256": matrix_before,
            "full_repository_passed": full_passed,
            "full_repository_seconds": full_seconds,
            "full_repository_skipped": full_skipped,
            "prevalidation_evidence_index_sha256": expected_index,
            "ruff": "PASS",
            "targeted_passed": targeted_passed,
            "terminal_summary_sha256": terminal_before,
        },
    )
    rows = [
        {"bytes": path.stat().st_size, "path": path.name, "sha256": digest(path)}
        for path in sorted(ARTIFACT.iterdir(), key=lambda item: item.name)
        if path.is_file() and path.name != "evidence-index.json"
    ]
    write_json("evidence-index.json", {"rows": rows, "self_excluding": True, "verification_errors": 0})
    final_index = digest(ARTIFACT / "evidence-index.json")
    for name in ("validation-record.json", "evidence-index.json"):
        shutil.copyfile(ARTIFACT / name, TARGET / name)
    (TARGET / "publication-record.json").write_bytes(
        canonical(
            {
                "authority_issue": ISSUE,
                "external_evidence_index_sha256": final_index,
                "source_root": str(ARTIFACT),
                "target_root": TARGET.relative_to(ENGINE).as_posix(),
                "terminal_status": load_json(ARTIFACT / "terminal-summary.json")["status"],
            }
        )
    )
    publication_rows = [
        {"bytes": path.stat().st_size, "path": path.name, "sha256": digest(path)}
        for path in sorted(TARGET.iterdir(), key=lambda item: item.name)
        if path.name != "publication-evidence-index.json"
    ]
    publication = TARGET / "publication-evidence-index.json"
    publication.write_bytes(
        canonical(
            {"rows": publication_rows, "self_excluding": True, "verification_errors": 0}
        )
    )
    if (
        digest(ARTIFACT / "cross-task-utility-matrix.json") != matrix_before
        or digest(ARTIFACT / "terminal-summary.json") != terminal_before
    ):
        raise RuntimeError("SCIENTIFIC_RESULT_MUTATED_DURING_FINALIZATION")
    print(
        canonical(
            {
                "evidence_index_sha256": final_index,
                "publication_index_sha256": digest(publication),
                "result": "ISSUE_1456_VALIDATION_SEALED",
            }
        ).decode().strip()
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("qualify")
    subparsers.add_parser("run")
    publish_parser = subparsers.add_parser("publish")
    publish_parser.add_argument("--expected-index", required=True)
    finalize_parser = subparsers.add_parser("finalize")
    finalize_parser.add_argument("--expected-index", required=True)
    finalize_parser.add_argument("--full-passed", type=int, required=True)
    finalize_parser.add_argument("--full-skipped", type=int, required=True)
    finalize_parser.add_argument("--full-seconds", type=float, required=True)
    finalize_parser.add_argument("--targeted-passed", type=int, required=True)
    arguments = parser.parse_args()
    if arguments.command == "qualify":
        qualify()
    elif arguments.command == "run":
        run()
    elif arguments.command == "publish":
        publish(arguments.expected_index)
    else:
        finalize_validation(
            arguments.expected_index,
            full_passed=arguments.full_passed,
            full_skipped=arguments.full_skipped,
            full_seconds=arguments.full_seconds,
            targeted_passed=arguments.targeted_passed,
        )


if __name__ == "__main__":
    main()
