"""Private control surfaces approved by Issue #1456 OPTION_1."""

from __future__ import annotations

from .model import (
    MulticolorObject,
    ObjectValue,
    RelationalKey,
    SortDirection,
    TiePolicy,
)
from arc_skill_engine.runtime.values import MaskValue


def _mask(value: ObjectValue) -> MaskValue:
    if type(value) is MaskValue:
        return value
    if type(value) is MulticolorObject:
        return value.mask
    raise TypeError("object collection members must be exact masks or multicolor objects")


def sort_objects_by_relational_key(
    objects: tuple[ObjectValue, ...],
    key: RelationalKey,
    direction: SortDirection,
    ties: TiePolicy,
) -> tuple[ObjectValue, ...]:
    """Stably order same-frame objects by explicit exact scalar or tuple keys."""

    if type(objects) is not tuple or not objects:
        raise ValueError("object sorting requires one nonempty exact tuple")
    masks = tuple(_mask(value) for value in objects)
    first = masks[0]
    for mask in masks[1:]:
        if mask.extent != first.extent or mask.frame != first.frame:
            raise ValueError("sorted objects must share one exact extent and frame")
        if mask.context != first.context or mask.runtime_revision != first.runtime_revision:
            raise ValueError("sorted objects must share one exact context and runtime revision")
    if type(key) is not RelationalKey or len(key.values) != len(objects):
        raise ValueError("relational key must define exactly one value per object")
    if type(direction) is not SortDirection:
        raise TypeError("sort direction must be one exact SortDirection")
    if type(ties) is not TiePolicy:
        raise TypeError("tie policy must be one exact TiePolicy")
    normalized = key.normalized()
    counts: dict[tuple[int, ...], int] = {}
    for value in normalized:
        counts[value] = counts.get(value, 0) + 1
    if ties is TiePolicy.REJECT and any(count > 1 for count in counts.values()):
        raise ValueError("relational sort key contains an unresolved tie")
    ordered_keys = sorted(counts, reverse=direction is SortDirection.DESCENDING)
    result = []
    for value in ordered_keys:
        result.extend(objects[index] for index, candidate in enumerate(normalized) if candidate == value)
    return tuple(result)
