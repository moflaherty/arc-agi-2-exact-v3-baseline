"""Append-only v0.2 codec with strict SparseEditProgram support."""

from __future__ import annotations

from arc_skill_engine._internal.candidate_corpus_v01 import decode_program as decode_v01
from arc_skill_engine._internal.candidate_corpus_v01 import encode_program as encode_v01
from arc_skill_engine._internal.sparse_edit_v1 import SparseEditProgram


STRATEGIES = frozenset({
    "connect_matching_components_diagonally", "copy_across_uniform_dividers",
    "expand_seed_color_3x3", "extend_boundary_anchor_diagonal_ribbon",
    "move_leftmost_component_to_touch_nearest", "move_nonrect_component_to_solid_marker",
    "repeat_anchor_column_suffix", "repeat_triangular_position_cycle",
    "stagger_aligned_component_pairs", "swap_colors_within_each_component",
    "swap_two_colors", "transfer_same_color_frame_glyphs",
})
COLOR_REQUIRED = frozenset({"expand_seed_color_3x3"})
TWO_COLORS_REQUIRED = frozenset({"swap_two_colors"})


def _color(value: object, name: str) -> int | None:
    if value is None:
        return None
    if type(value) is not int or not 0 <= value <= 9:
        raise ValueError(f"{name} must be null or an exact ARC color")
    return value


def encode_program(program: object) -> dict[str, object]:
    if not isinstance(program, SparseEditProgram):
        return encode_v01(program)
    return {
        "fields": {"color": program.color, "color_b": program.color_b, "strategy": program.strategy},
        "type": "SparseEditProgram",
    }


def decode_program(encoding: dict[str, object]) -> object:
    if not isinstance(encoding, dict) or set(encoding) != {"type", "fields"}:
        raise ValueError("invalid program encoding")
    if encoding["type"] != "SparseEditProgram":
        return decode_v01(encoding)
    fields = encoding["fields"]
    if not isinstance(fields, dict) or set(fields) != {"strategy", "color", "color_b"}:
        raise ValueError("invalid sparse-edit fields")
    strategy = fields["strategy"]
    if type(strategy) is not str or strategy not in STRATEGIES:
        raise ValueError("unsupported sparse-edit strategy")
    color, color_b = _color(fields["color"], "color"), _color(fields["color_b"], "color_b")
    if strategy in COLOR_REQUIRED and (color is None or color_b is not None):
        raise ValueError("strategy requires exactly one color")
    if strategy in TWO_COLORS_REQUIRED and (color is None or color_b is None or color == color_b):
        raise ValueError("strategy requires two distinct colors")
    if strategy not in COLOR_REQUIRED | TWO_COLORS_REQUIRED and (color is not None or color_b is not None):
        raise ValueError("parameter-free strategy cannot carry colors")
    return SparseEditProgram(strategy, color, color_b)
