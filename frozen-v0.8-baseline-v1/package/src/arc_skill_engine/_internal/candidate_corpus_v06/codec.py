"""Append-only v0.6 codec for exposed-diagnostic exact programs."""

from __future__ import annotations

from arc_skill_engine._internal.candidate_corpus_v05 import decode_program as decode_v05
from arc_skill_engine._internal.candidate_corpus_v05 import encode_program as encode_v05
from arc_skill_engine._internal.mass_rearrangement_v1 import MassRearrangementProgram
from arc_skill_engine._internal.subgrid_extraction_v1 import ExtractionProgram
from arc_skill_engine._internal.topology_render_v1 import RenderProgram

EXTRACTION_STRATEGIES = frozenset({"component_count_diagonal"})
MASS_STRATEGIES = frozenset(
    {"alternate_two_uniform_rows", "move_center_2x2_to_corners"}
)
RENDER_COLOR_ARITY = {
    "append_or_prepend_horizontal_complement": 2,
    "diagonal_pad_rows": 1,
    "invert_binary_then_tile_2x2": 0,
    "mirror_upper_left_across_cross": 0,
    "recolor_components_with_holes": 2,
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
    if isinstance(program, ExtractionProgram) and program.strategy in EXTRACTION_STRATEGIES:
        strategy = _strategy(program.strategy, EXTRACTION_STRATEGIES, "extraction")
        return {"fields": {"strategy": strategy}, "type": "ExtractionProgram"}
    if isinstance(program, MassRearrangementProgram) and program.strategy in MASS_STRATEGIES:
        strategy = _strategy(program.strategy, MASS_STRATEGIES, "mass-rearrangement")
        return {"fields": {"strategy": strategy}, "type": "MassRearrangementProgram"}
    if isinstance(program, RenderProgram) and program.strategy in RENDER_COLOR_ARITY:
        strategy = _strategy(program.strategy, frozenset(RENDER_COLOR_ARITY), "render")
        colors = _colors(list(program.colors), strategy)
        return {
            "fields": {"colors": list(colors), "strategy": strategy},
            "type": "RenderProgram",
        }
    return encode_v05(program)


def decode_program(encoding: dict[str, object]) -> object:
    if not isinstance(encoding, dict) or set(encoding) != {"type", "fields"}:
        raise ValueError("invalid program encoding")
    program_type, fields = encoding["type"], encoding["fields"]
    if program_type == "ExtractionProgram" and isinstance(fields, dict):
        strategy = fields.get("strategy")
        if strategy in EXTRACTION_STRATEGIES:
            if set(fields) != {"strategy"}:
                raise ValueError("invalid extraction fields")
            return ExtractionProgram(
                _strategy(strategy, EXTRACTION_STRATEGIES, "extraction")
            )
    if program_type == "MassRearrangementProgram" and isinstance(fields, dict):
        strategy = fields.get("strategy")
        if strategy in MASS_STRATEGIES:
            if set(fields) != {"strategy"}:
                raise ValueError("invalid mass-rearrangement fields")
            return MassRearrangementProgram(
                _strategy(strategy, MASS_STRATEGIES, "mass-rearrangement")
            )
    if program_type == "RenderProgram" and isinstance(fields, dict):
        strategy = fields.get("strategy")
        if strategy in RENDER_COLOR_ARITY:
            if set(fields) != {"strategy", "colors"}:
                raise ValueError("invalid render fields")
            typed = _strategy(strategy, frozenset(RENDER_COLOR_ARITY), "render")
            return RenderProgram(typed, _colors(fields["colors"], typed))
    return decode_v05(encoding)
