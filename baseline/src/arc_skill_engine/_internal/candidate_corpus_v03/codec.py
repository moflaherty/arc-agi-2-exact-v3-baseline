"""Append-only v0.3 codec for existing extraction and render strategies."""

from __future__ import annotations

from arc_skill_engine._internal.candidate_corpus_v02 import decode_program as decode_v02
from arc_skill_engine._internal.candidate_corpus_v02 import encode_program as encode_v02
from arc_skill_engine._internal.subgrid_extraction_v1 import ExtractionProgram
from arc_skill_engine._internal.topology_render_v1 import RenderProgram


EXTRACTION_STRATEGIES = frozenset(
    {
        "duplicate_half_auto",
        "foreground_bbox_quadrant_top_left",
        "foreground_component_min_minority_cells",
        "foreground_component_unique_measure_holes",
        "marker_window_below",
        "panel_max_repeat",
    }
)
RENDER_COLOR_ARITY = {
    "carve_both_diagonals": 0,
    "empty_rows_and_columns": 1,
    "extend_regular_line": 2,
    "hollow_square_to_plus": 2,
    "l_exemplar_recolor_match": 1,
    "lower_half_recolor": 2,
    "periodic_column_recolor": 2,
    "quarter_turn_at_marker": 3,
    "remove_cells_outside_solid_2x2": 0,
    "retain_central_column": 0,
}


def _strategy(value: object, allowed: frozenset[str], family: str) -> str:
    if type(value) is not str or value not in allowed:
        raise ValueError(f"unsupported {family} strategy")
    return value


def _colors(value: object, strategy: str) -> tuple[int, ...]:
    if type(value) is not list:
        raise ValueError("render colors must be an exact list")
    colors = tuple(value)
    if len(colors) != RENDER_COLOR_ARITY[strategy]:
        raise ValueError("render color arity mismatch")
    if any(type(color) is not int or not 0 <= color <= 9 for color in colors):
        raise ValueError("render colors must be exact ARC colors")
    if len(set(colors)) != len(colors):
        raise ValueError("render colors must be distinct")
    return colors


def encode_program(program: object) -> dict[str, object]:
    if isinstance(program, ExtractionProgram):
        strategy = _strategy(program.strategy, EXTRACTION_STRATEGIES, "extraction")
        return {"fields": {"strategy": strategy}, "type": "ExtractionProgram"}
    if isinstance(program, RenderProgram):
        strategy = _strategy(program.strategy, frozenset(RENDER_COLOR_ARITY), "render")
        colors = _colors(list(program.colors), strategy)
        return {
            "fields": {"colors": list(colors), "strategy": strategy},
            "type": "RenderProgram",
        }
    return encode_v02(program)


def decode_program(encoding: dict[str, object]) -> object:
    if not isinstance(encoding, dict) or set(encoding) != {"type", "fields"}:
        raise ValueError("invalid program encoding")
    program_type = encoding["type"]
    if program_type not in ("ExtractionProgram", "RenderProgram"):
        return decode_v02(encoding)
    fields = encoding["fields"]
    if not isinstance(fields, dict):
        raise ValueError("invalid strategy fields")
    if program_type == "ExtractionProgram":
        if set(fields) != {"strategy"}:
            raise ValueError("invalid extraction fields")
        return ExtractionProgram(
            _strategy(fields["strategy"], EXTRACTION_STRATEGIES, "extraction")
        )
    if set(fields) != {"strategy", "colors"}:
        raise ValueError("invalid render fields")
    strategy = _strategy(fields["strategy"], frozenset(RENDER_COLOR_ARITY), "render")
    return RenderProgram(strategy, _colors(fields["colors"], strategy))
