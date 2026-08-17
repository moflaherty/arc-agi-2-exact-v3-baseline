"""Append-only v0.4 codec for residual render and geometric programs."""

from __future__ import annotations

from arc_skill_engine._internal.candidate_corpus_v03 import decode_program as decode_v03
from arc_skill_engine._internal.candidate_corpus_v03 import encode_program as encode_v03
from arc_skill_engine._internal.candidate_corpus_v03.codec import RENDER_COLOR_ARITY
from arc_skill_engine._internal.geometric_completion_v1 import GeometricCompletionProgram
from arc_skill_engine._internal.topology_render_v1 import RenderProgram

V04_RENDER_COLOR_ARITY = {
    "complete_diagonal_periodic_tiling": 0,
    "complete_latin_rows_and_columns": 0,
    "fill_alternating_lattice": 1,
    "project_nonbackground_to_lower_edge": 0,
}
ALL_RENDER_COLOR_ARITY = RENDER_COLOR_ARITY | V04_RENDER_COLOR_ARITY


def _colors(value: object, strategy: str) -> tuple[int, ...]:
    if type(value) is not list:
        raise ValueError("render colors must be an exact list")
    colors = tuple(value)
    if len(colors) != ALL_RENDER_COLOR_ARITY[strategy]:
        raise ValueError("render color arity mismatch")
    if any(type(color) is not int or not 0 <= color <= 9 for color in colors):
        raise ValueError("render colors must be exact ARC colors")
    if len(set(colors)) != len(colors):
        raise ValueError("render colors must be distinct")
    return colors


def encode_program(program: object) -> dict[str, object]:
    if isinstance(program, GeometricCompletionProgram):
        if program.symmetry != "d4":
            raise ValueError("unsupported geometric-completion symmetry")
        return {"fields": {"symmetry": "d4"}, "type": "GeometricCompletionProgram"}
    if isinstance(program, RenderProgram) and program.strategy in V04_RENDER_COLOR_ARITY:
        colors = _colors(list(program.colors), program.strategy)
        return {
            "fields": {"colors": list(colors), "strategy": program.strategy},
            "type": "RenderProgram",
        }
    return encode_v03(program)


def decode_program(encoding: dict[str, object]) -> object:
    if not isinstance(encoding, dict) or set(encoding) != {"type", "fields"}:
        raise ValueError("invalid program encoding")
    program_type = encoding["type"]
    fields = encoding["fields"]
    if program_type == "GeometricCompletionProgram":
        if not isinstance(fields, dict) or set(fields) != {"symmetry"}:
            raise ValueError("invalid geometric-completion fields")
        if fields["symmetry"] != "d4" or type(fields["symmetry"]) is not str:
            raise ValueError("unsupported geometric-completion symmetry")
        return GeometricCompletionProgram("d4")
    if program_type == "RenderProgram" and isinstance(fields, dict):
        strategy = fields.get("strategy")
        if strategy in V04_RENDER_COLOR_ARITY:
            if set(fields) != {"strategy", "colors"}:
                raise ValueError("invalid render fields")
            if type(strategy) is not str:
                raise ValueError("unsupported render strategy")
            return RenderProgram(strategy, _colors(fields["colors"], strategy))
    return decode_v03(encoding)
