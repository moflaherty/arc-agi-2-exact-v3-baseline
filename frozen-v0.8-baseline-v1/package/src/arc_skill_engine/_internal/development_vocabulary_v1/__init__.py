"""Private Phase 2 development vocabulary; no public or admission authority."""

from .macros import periodic_extension_to_extent, reflect_and_concatenate, reflect_grid
from .model import Axis, ConcatenationPlacement, DevelopmentIdentityAuthority, MonochromeComponent
from .operations import axis_aligned_segment_mask, concatenate_grids, exact_mask_union
from .scene_queries import exact_color_equality_mask, monochrome_components_four

__all__ = [
    "Axis",
    "ConcatenationPlacement",
    "DevelopmentIdentityAuthority",
    "MonochromeComponent",
    "axis_aligned_segment_mask",
    "concatenate_grids",
    "exact_color_equality_mask",
    "exact_mask_union",
    "monochrome_components_four",
    "periodic_extension_to_extent",
    "reflect_and_concatenate",
    "reflect_grid",
]
