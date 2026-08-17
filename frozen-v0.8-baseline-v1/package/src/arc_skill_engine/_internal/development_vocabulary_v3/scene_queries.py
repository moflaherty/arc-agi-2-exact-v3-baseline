"""Strict private scene queries approved by Issue #1437 OPTION_1."""

from __future__ import annotations

from arc_skill_engine._internal.development_vocabulary_v1 import Axis
from arc_skill_engine._internal.development_vocabulary_v1._construction import require_mask
from arc_skill_engine.runtime.values import MaskValue

from .model import ShapeTransform

Point = tuple[int, int]
ShapeSignature = tuple[Point, ...]


_APPROVED_TRANSFORM_GROUPS = frozenset(
    {
        frozenset({ShapeTransform.IDENTITY}),
        frozenset({ShapeTransform.IDENTITY, ShapeTransform.ROTATE_180}),
        frozenset(
            {
                ShapeTransform.IDENTITY,
                ShapeTransform.ROTATE_90,
                ShapeTransform.ROTATE_180,
                ShapeTransform.ROTATE_270,
            }
        ),
        frozenset({ShapeTransform.IDENTITY, ShapeTransform.REFLECT_ROWS}),
        frozenset({ShapeTransform.IDENTITY, ShapeTransform.REFLECT_COLUMNS}),
        frozenset({ShapeTransform.IDENTITY, ShapeTransform.REFLECT_MAIN_DIAGONAL}),
        frozenset({ShapeTransform.IDENTITY, ShapeTransform.REFLECT_ANTI_DIAGONAL}),
        frozenset(ShapeTransform),
    }
)


def _points(mask: MaskValue) -> frozenset[Point]:
    mask = require_mask(mask)
    points = frozenset(
        (row, column)
        for row in range(mask.extent.height)
        for column in range(mask.extent.width)
        if mask.cells[row][column]
    )
    if not points:
        raise ValueError("shape queries require nonempty masks")
    return points


def _require_compatible_masks(masks: tuple[MaskValue, ...]) -> None:
    if type(masks) is not tuple or not masks:
        raise ValueError("shape queries require one nonempty exact mask tuple")
    if any(type(mask) is not MaskValue for mask in masks):
        raise TypeError("shape query members must be exact MaskValue instances")
    first = masks[0]
    for mask in masks[1:]:
        if mask.extent != first.extent or mask.frame != first.frame:
            raise ValueError("all masks must share one exact extent and frame")
        if mask.context != first.context or mask.runtime_revision != first.runtime_revision:
            raise ValueError("all masks must share one exact context and runtime revision")


def relative_spatial_order(masks: tuple[MaskValue, ...], axis: Axis) -> tuple[tuple[int, int], ...]:
    """Return only strict non-overlapping bounding-interval order edges.

    Overlapping intervals are incomparable and therefore contribute no edge.
    """

    _require_compatible_masks(masks)
    if type(axis) is not Axis:
        raise TypeError("axis must be one exact Axis")
    intervals: list[tuple[int, int]] = []
    for mask in masks:
        points = _points(mask)
        values = [point[0] if axis is Axis.ROWS else point[1] for point in points]
        intervals.append((min(values), max(values) + 1))
    edges: list[tuple[int, int]] = []
    for left in range(len(intervals)):
        for right in range(left + 1, len(intervals)):
            if intervals[left][1] <= intervals[right][0]:
                edges.append((left, right))
            elif intervals[right][1] <= intervals[left][0]:
                edges.append((right, left))
    return tuple(sorted(edges))


def _normalize(points: frozenset[Point]) -> ShapeSignature:
    top = min(row for row, _ in points)
    left = min(column for _, column in points)
    return tuple(sorted((row - top, column - left) for row, column in points))


def _transform(points: frozenset[Point], transform: ShapeTransform) -> ShapeSignature:
    if transform is ShapeTransform.IDENTITY:
        transformed = points
    elif transform is ShapeTransform.ROTATE_90:
        transformed = frozenset((column, -row) for row, column in points)
    elif transform is ShapeTransform.ROTATE_180:
        transformed = frozenset((-row, -column) for row, column in points)
    elif transform is ShapeTransform.ROTATE_270:
        transformed = frozenset((-column, row) for row, column in points)
    elif transform is ShapeTransform.REFLECT_ROWS:
        transformed = frozenset((-row, column) for row, column in points)
    elif transform is ShapeTransform.REFLECT_COLUMNS:
        transformed = frozenset((row, -column) for row, column in points)
    elif transform is ShapeTransform.REFLECT_MAIN_DIAGONAL:
        transformed = frozenset((column, row) for row, column in points)
    else:
        transformed = frozenset((-column, -row) for row, column in points)
    return _normalize(transformed)


def canonical_shape_signature(
    points: frozenset[Point], transforms: frozenset[ShapeTransform]
) -> ShapeSignature:
    """Canonicalize nonempty points under one approved explicit transform group."""

    if type(points) is not frozenset or not points:
        raise ValueError("canonical shape requires one nonempty exact point set")
    if any(
        type(point) is not tuple
        or len(point) != 2
        or any(type(value) is not int for value in point)
        for point in points
    ):
        raise TypeError("canonical shape points must be exact integer pairs")
    if type(transforms) is not frozenset or transforms not in _APPROVED_TRANSFORM_GROUPS:
        raise ValueError("transform set must be one explicit approved finite bijection group")
    return min(_transform(points, transform) for transform in transforms)


def shape_equivalence_partition(
    masks: tuple[MaskValue, ...], transforms: frozenset[ShapeTransform]
) -> tuple[tuple[int, ...], ...]:
    """Partition same-frame masks by translation-normalized exact shape."""

    _require_compatible_masks(masks)
    signatures = [canonical_shape_signature(_points(mask), transforms) for mask in masks]
    classes: dict[ShapeSignature, list[int]] = {}
    for index, signature in enumerate(signatures):
        classes.setdefault(signature, []).append(index)
    return tuple(sorted((tuple(indexes) for indexes in classes.values()), key=lambda row: row[0]))
