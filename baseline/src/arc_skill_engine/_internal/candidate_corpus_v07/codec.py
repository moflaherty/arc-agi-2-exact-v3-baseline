"""Append-only v0.7 codec for two approved compositional programs."""

from __future__ import annotations

from arc_skill_engine._internal.candidate_corpus_v06 import decode_program as decode_v06
from arc_skill_engine._internal.candidate_corpus_v06 import encode_program as encode_v06
from arc_skill_engine._internal.color_introduction_v1 import MarkerRecolorProgram
from arc_skill_engine._internal.extraction_composition_v1 import ExtractionCompositionProgram

_EXTRACTION = ExtractionCompositionProgram("color_group", "min_frequency", "identity", ())
_MARKER = MarkerRecolorProgram(1, 8, 3, "inside_reference_bbox")


def encode_program(program: object) -> dict[str, object]:
    if program == _EXTRACTION:
        return {
            "fields": {
                "color_map": [],
                "geometry": "identity",
                "selector": "min_frequency",
                "strategy": "color_group",
            },
            "type": "ExtractionCompositionProgram",
        }
    if program == _MARKER:
        return {
            "fields": {
                "output_color": 3,
                "reference_color": 8,
                "selector": "inside_reference_bbox",
                "source_color": 1,
            },
            "type": "MarkerRecolorProgram",
        }
    return encode_v06(program)


def decode_program(encoding: dict[str, object]) -> object:
    if not isinstance(encoding, dict) or set(encoding) != {"type", "fields"}:
        raise ValueError("invalid program encoding")
    if encoding == encode_program(_EXTRACTION):
        return _EXTRACTION
    if encoding == encode_program(_MARKER):
        return _MARKER
    program_type = encoding.get("type")
    if program_type in {"ExtractionCompositionProgram", "MarkerRecolorProgram"}:
        raise ValueError(f"unsupported v0.7 {program_type} encoding")
    return decode_v06(encoding)
