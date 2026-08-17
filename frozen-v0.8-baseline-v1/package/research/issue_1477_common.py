"""Shared deterministic support for the two Issue #1477 scientific lanes."""

from __future__ import annotations

from collections import Counter, deque
import hashlib
import json
from pathlib import Path
import subprocess
from typing import Any

from arc_skill_engine._internal.development_vocabulary_v1 import (
    DevelopmentIdentityAuthority,
)
from arc_skill_engine.runtime.context import EpistemicClass, EpistemicContext
from arc_skill_engine.runtime.geometry import CoordinateFrame, Extent
from arc_skill_engine.runtime.references import (
    ExactSubjectReference,
    GovernedReference,
    ReferenceRole,
)
from arc_skill_engine.runtime.values import ExactColor, GridValue, MaskValue


Grid = list[list[int]]
Point = tuple[int, int]
_FOUR = ((-1, 0), (1, 0), (0, -1), (0, 1))


def canonical(value: object) -> bytes:
    return (
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        + "\n"
    ).encode("utf-8")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def digest(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def load_json(path: Path) -> Any:
    return json.loads(path.read_bytes())


def write_json(root: Path, name: str, value: object) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(canonical(value))


def evidence_index(root: Path, excluded: frozenset[str] = frozenset()) -> dict[str, Any]:
    return {
        "rows": [
            {"bytes": path.stat().st_size, "path": path.name, "sha256": digest(path)}
            for path in sorted(root.iterdir(), key=lambda item: item.name)
            if path.is_file() and path.name not in excluded
        ],
        "self_excluding": True,
        "verification_errors": 0,
    }


def governed_head(root: Path) -> str:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout.strip()
    if len(result) != 40 or any(character not in "0123456789abcdef" for character in result):
        raise RuntimeError("SCIENTIFIC_HARNESS_COMMIT_IDENTITY")
    return result


def reference(role: ReferenceRole, token: object) -> GovernedReference:
    return GovernedReference(role, token, "issue-1477-training-validation")


def subject(token: object) -> ExactSubjectReference:
    return ExactSubjectReference(
        reference(ReferenceRole.NOMINAL_IDENTITY, (token, "identity")),
        reference(ReferenceRole.IMMUTABLE_REVISION, (token, "revision")),
    )


class Authority(DevelopmentIdentityAuthority):
    def __init__(self, lane: str, task: str, pair: int) -> None:
        self.lane = lane
        self.task = task
        self.pair = pair
        self.counter = 0

    def allocate_subject(self, *, purpose: str) -> ExactSubjectReference:
        self.counter += 1
        return subject((1477, self.lane, self.task, self.pair, purpose, self.counter))


def validate_grid(rows: Grid) -> None:
    if (
        type(rows) is not list
        or not rows
        or any(type(row) is not list or not row for row in rows)
        or len({len(row) for row in rows}) != 1
        or any(type(cell) is not int for row in rows for cell in row)
    ):
        raise ValueError("training grid must be one nonempty rectangular integer grid")


def background_token(rows: Grid) -> int:
    validate_grid(rows)
    counts = Counter(cell for row in rows for cell in row)
    frequency = max(counts.values())
    candidates = [token for token, count in counts.items() if count == frequency]
    if len(candidates) != 1:
        raise ValueError("training validation requires one explicit unique modal background")
    return candidates[0]


def raw_components(rows: Grid, background: int) -> tuple[tuple[frozenset[Point], int], ...]:
    validate_grid(rows)
    remaining = {
        (row, column)
        for row, values in enumerate(rows)
        for column, value in enumerate(values)
        if value != background
    }
    result = []
    while remaining:
        start = min(remaining)
        token = rows[start[0]][start[1]]
        remaining.remove(start)
        points = {start}
        queue = deque([start])
        while queue:
            row, column = queue.popleft()
            for delta_row, delta_column in _FOUR:
                neighbor = row + delta_row, column + delta_column
                if neighbor in remaining and rows[neighbor[0]][neighbor[1]] == token:
                    remaining.remove(neighbor)
                    points.add(neighbor)
                    queue.append(neighbor)
        result.append((frozenset(points), token))
    return tuple(result)


def exact_grid(rows: Grid, lane: str, task: str, pair: int) -> GridValue:
    validate_grid(rows)
    extent = Extent(len(rows), len(rows[0]))
    colors = {
        token: ExactColor(token, subject((lane, task, pair, "color", token)), "v0.2.0")
        for token in {cell for row in rows for cell in row}
    }
    return GridValue(
        subject((lane, task, pair, "grid")),
        extent,
        CoordinateFrame(subject((lane, task, pair, "frame")), extent),
        EpistemicContext(EpistemicClass.OBSERVATION),
        tuple(tuple(colors[cell] for cell in row) for row in rows),
        subject((lane, task, pair, "derivation")),
        subject((lane, task, pair, "provenance")),
        runtime_revision="v0.2.0",
    )


def exact_color(grid: GridValue, token: int) -> ExactColor:
    matches = {
        cell
        for row in grid.cells
        for cell in row
        if type(cell.token) is int and cell.token == token
    }
    if len(matches) != 1:
        raise ValueError("exact training color identity must be unique")
    return matches.pop()


def mask(grid: GridValue, points: frozenset[Point], token: object) -> MaskValue:
    return MaskValue(
        subject((token, "mask")),
        grid.extent,
        grid.frame,
        grid.context,
        tuple(
            tuple((row, column) in points for column in range(grid.extent.width))
            for row in range(grid.extent.height)
        ),
        subject((token, "derivation")),
        subject((token, "provenance")),
        runtime_revision="v0.2.0",
    )


def integer_tokens(grid: GridValue) -> Grid:
    return [[cell.token for cell in row] for row in grid.cells]


def mismatch(expected: Grid, actual: Grid) -> dict[str, Any]:
    changes = [
        {"row": row, "column": column, "expected": expected_value, "actual": actual_value}
        for row, (expected_row, actual_row) in enumerate(zip(expected, actual, strict=True))
        for column, (expected_value, actual_value) in enumerate(
            zip(expected_row, actual_row, strict=True)
        )
        if expected_value != actual_value
    ]
    return {"cell_mismatch_count": len(changes), "samples": changes[:32]}
