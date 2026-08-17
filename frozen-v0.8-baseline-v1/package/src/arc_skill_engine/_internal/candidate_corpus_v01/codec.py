"""Typed program encoding without task-specific dispatch."""

from __future__ import annotations

from dataclasses import asdict

from arc_skill_engine._internal.broad_search_v1.search import (
    BroadProgram,
    CanvasProgram,
    ComponentProgram,
    PanelProgram,
    RuleProgram,
    Source,
)
from arc_skill_engine._internal.strategy_search_v1 import Strategy, StrategyProgram


def _jsonify(value: object) -> object:
    if isinstance(value, tuple):
        return [_jsonify(item) for item in value]
    if isinstance(value, dict):
        return {key: _jsonify(item) for key, item in value.items()}
    return value


def encode_program(program: object) -> dict[str, object]:
    if isinstance(program, StrategyProgram):
        return {"type": "StrategyProgram", "fields": _jsonify(asdict(program))}
    for program_type in (BroadProgram, RuleProgram, PanelProgram, ComponentProgram, CanvasProgram):
        if isinstance(program, program_type):
            return {"type": program_type.__name__, "fields": _jsonify(asdict(program))}
    raise TypeError("unsupported candidate-corpus program")


def _pairs(value: object) -> tuple:
    if not isinstance(value, list):
        raise TypeError("tuple field must decode from a list")
    return tuple(tuple(_pairs(item) if isinstance(item, list) else item for item in pair) if isinstance(pair, list) else pair for pair in value)


def decode_program(encoding: dict[str, object]) -> object:
    if set(encoding) != {"type", "fields"} or not isinstance(encoding["fields"], dict):
        raise ValueError("invalid program encoding")
    kind = encoding["type"]
    fields = dict(encoding["fields"])
    if kind == "BroadProgram":
        source = fields["source"]
        if not isinstance(source, dict):
            raise TypeError("broad source must be an object")
        fields["source"] = Source(**source)
        fields["color_map"] = _pairs(fields["color_map"])
        return BroadProgram(**fields)
    if kind == "RuleProgram":
        fields["mapping"] = _pairs(fields["mapping"])
        return RuleProgram(**fields)
    if kind == "PanelProgram":
        fields["color_map"] = _pairs(fields["color_map"])
        return PanelProgram(**fields)
    if kind == "ComponentProgram":
        return ComponentProgram(**fields)
    if kind == "CanvasProgram":
        return CanvasProgram(**fields)
    if kind == "StrategyProgram":
        fields["strategy"] = Strategy(fields["strategy"])
        for name in ("codebook", "parameters"):
            if fields[name] is not None:
                fields[name] = tuple(fields[name])
        return StrategyProgram(**fields)
    raise ValueError("unsupported encoded program type")
