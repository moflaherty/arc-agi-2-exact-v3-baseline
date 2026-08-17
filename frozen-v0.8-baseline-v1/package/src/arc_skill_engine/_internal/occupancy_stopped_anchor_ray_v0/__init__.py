"""Private Issue #1477 occupancy-stopped anchor-ray strategy."""

from .model import AnchorRaySpec, AnchorSelector, RayDirection, RayPaintColorPolicy
from .strategy import occupancy_stopped_anchor_ray


__all__ = [
    "AnchorRaySpec",
    "AnchorSelector",
    "RayDirection",
    "RayPaintColorPolicy",
    "occupancy_stopped_anchor_ray",
]
