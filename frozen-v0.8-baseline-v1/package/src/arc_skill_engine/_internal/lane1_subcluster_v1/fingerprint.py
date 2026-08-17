"""Task-ID-independent observable fingerprints for same-shape tasks."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from typing import Any

Grid = list[list[int]]


def _geometry(grid: Grid, name: str) -> Grid:
    if name == "identity":
        return grid
    if name == "rotate90":
        return [list(row) for row in zip(*grid[::-1])]
    if name == "rotate180":
        return [row[::-1] for row in grid[::-1]]
    if name == "rotate270":
        return [list(row) for row in zip(*grid)][::-1]
    if name == "reflect_rows":
        return grid[::-1]
    if name == "reflect_columns":
        return [row[::-1] for row in grid]
    if name == "transpose":
        return [list(row) for row in zip(*grid)]
    if name == "anti_transpose":
        return [list(row) for row in zip(*[row[::-1] for row in grid[::-1]])]
    raise ValueError("unknown geometry")


def _global_mapping(source: Grid, target: Grid) -> bool:
    mapping: dict[int, int] = {}
    for source_row, target_row in zip(source, target):
        for left, right in zip(source_row, target_row):
            if mapping.setdefault(left, right) != right:
                return False
    return True


def _changed_components(source: Grid, target: Grid) -> int:
    points = {
        (row, column)
        for row in range(len(source))
        for column in range(len(source[0]))
        if source[row][column] != target[row][column]
    }
    components = 0
    while points:
        components += 1
        stack = [points.pop()]
        while stack:
            row, column = stack.pop()
            for neighbor in ((row - 1, column), (row + 1, column), (row, column - 1), (row, column + 1)):
                if neighbor in points:
                    points.remove(neighbor)
                    stack.append(neighbor)
    return components


def fingerprint(task: dict[str, Any]) -> dict[str, Any]:
    pair_rows = []
    for pair in task["train"]:
        source, target = pair["input"], pair["output"]
        matches = [
            name
            for name in (
                "identity",
                "rotate90",
                "rotate180",
                "rotate270",
                "reflect_rows",
                "reflect_columns",
                "transpose",
                "anti_transpose",
            )
            if _geometry(source, name) == target
        ]
        row_multisets_equal = Counter(tuple(row) for row in source) == Counter(tuple(row) for row in target)
        column_multisets_equal = Counter(zip(*source)) == Counter(zip(*target))
        changed = sum(left != right for a, b in zip(source, target) for left, right in zip(a, b))
        pair_rows.append(
            {
                "dihedral_matches": matches,
                "global_mapping": _global_mapping(source, target),
                "row_multisets_equal": row_multisets_equal,
                "column_multisets_equal": column_multisets_equal,
                "color_counts_equal": Counter(cell for row in source for cell in row)
                == Counter(cell for row in target for cell in row),
                "changed_fraction_band": (
                    "ZERO"
                    if changed == 0
                    else "SPARSE"
                    if changed <= len(source) * len(source[0]) // 4
                    else "MEDIUM"
                    if changed <= len(source) * len(source[0]) // 2
                    else "DENSE"
                ),
                "changed_components_band": min(_changed_components(source, target), 4),
            }
        )
    invariant = {
        key: values.pop() if len(values := {json.dumps(row[key], sort_keys=True) for row in pair_rows}) == 1 else "MIXED"
        for key in pair_rows[0]
    }
    for key in ("dihedral_matches",):
        if invariant[key] != "MIXED":
            invariant[key] = json.loads(invariant[key])
    for key in ("global_mapping", "row_multisets_equal", "column_multisets_equal", "color_counts_equal"):
        if invariant[key] != "MIXED":
            invariant[key] = json.loads(invariant[key])
    cluster_key = "|".join(
        (
            f"dihedral={','.join(invariant['dihedral_matches']) if isinstance(invariant['dihedral_matches'], list) else invariant['dihedral_matches']}",
            f"mapping={invariant['global_mapping']}",
            f"rows={invariant['row_multisets_equal']}",
            f"columns={invariant['column_multisets_equal']}",
            f"counts={invariant['color_counts_equal']}",
            f"density={invariant['changed_fraction_band']}",
            f"components={invariant['changed_components_band']}",
        )
    )
    return {"cluster_key": cluster_key, "invariant": invariant, "pairs": pair_rows}


def split_role(task_id: str, split_salt: str = "issue-1262-v1") -> str:
    value = hashlib.sha256(f"{split_salt}:{task_id}".encode()).digest()[0]
    return "CHECK" if value % 4 == 0 else "FIT"
