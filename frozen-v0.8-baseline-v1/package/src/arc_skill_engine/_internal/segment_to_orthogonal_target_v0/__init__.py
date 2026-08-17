"""Private Issue #1477 segment-to-orthogonal-target strategy."""

from .model import (
    ComponentPartition,
    ComponentSelector,
    SegmentPaintColorPolicy,
    TargetSelector,
)
from .strategy import segment_to_orthogonal_target


__all__ = [
    "ComponentPartition",
    "ComponentSelector",
    "SegmentPaintColorPolicy",
    "TargetSelector",
    "segment_to_orthogonal_target",
]
