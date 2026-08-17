"""Issue #1475 private connected-component fill-state strategy."""

from .model import ComponentPartition, ComponentSelector
from .strategy import component_fill_state_inversion

__all__ = [
    "ComponentPartition",
    "ComponentSelector",
    "component_fill_state_inversion",
]
