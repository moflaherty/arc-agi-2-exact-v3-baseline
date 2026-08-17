"""Append-only v0.5 codec for component, rearrangement, and local-rewrite programs."""

from __future__ import annotations

from arc_skill_engine._internal.candidate_corpus_v04 import decode_program as decode_v04
from arc_skill_engine._internal.candidate_corpus_v04 import encode_program as encode_v04
from arc_skill_engine._internal.component_relation_v1 import ComponentRelationProgram
from arc_skill_engine._internal.local_rewrite_v1 import LocalRewriteProgram
from arc_skill_engine._internal.mass_rearrangement_v1 import MassRearrangementProgram

COMPONENT_ACTIONS = frozenset({"delete", "move_own_height_up"})
COMPONENT_FEATURES = {
    "area_rank": frozenset({"only", "min", "middle", "max"}),
    "shape": frozenset({"solid", "non_solid"}),
    "size_class": frozenset({"singleton", "multiple"}),
    "size_rank": frozenset({"only", "min", "middle", "max"}),
    "span": frozenset({"horizontal", "vertical", "square"}),
    "touches_border": frozenset({"true", "false"}),
}
MASS_STRATEGIES = frozenset(
    {"reverse_row_blocks_of_two", "swap_adjacent_row_pairs_around_center"}
)


def _predicates(value: object) -> tuple[tuple[str, str], ...]:
    if type(value) is not list or not value or len(value) > 2:
        raise ValueError("component predicates must be a nonempty list of at most two")
    rows = []
    for row in value:
        if type(row) is not list or len(row) != 2:
            raise ValueError("component predicate must be a two-item list")
        name, expected = row
        if type(name) is not str or name not in COMPONENT_FEATURES:
            raise ValueError("unsupported component feature")
        if type(expected) is not str or expected not in COMPONENT_FEATURES[name]:
            raise ValueError("unsupported component feature value")
        rows.append((name, expected))
    predicates = tuple(rows)
    if predicates != tuple(sorted(predicates)) or len({name for name, _ in predicates}) != len(predicates):
        raise ValueError("component predicates must be sorted and unique")
    return predicates


def encode_program(program: object) -> dict[str, object]:
    if isinstance(program, ComponentRelationProgram):
        if program.action not in COMPONENT_ACTIONS:
            raise ValueError("unsupported component action")
        predicates = _predicates([list(row) for row in program.predicates])
        return {
            "fields": {"action": program.action, "predicates": [list(row) for row in predicates]},
            "type": "ComponentRelationProgram",
        }
    if isinstance(program, MassRearrangementProgram):
        if program.strategy not in MASS_STRATEGIES:
            raise ValueError("unsupported mass-rearrangement strategy")
        return {
            "fields": {"strategy": program.strategy},
            "type": "MassRearrangementProgram",
        }
    if isinstance(program, LocalRewriteProgram):
        if type(program.output_color) is not int or not 0 <= program.output_color <= 9:
            raise ValueError("local-rewrite output must be an exact ARC color")
        return {
            "fields": {"action": "recolor_nonbackground", "output_color": program.output_color},
            "type": "LocalRewriteProgram",
        }
    return encode_v04(program)


def decode_program(encoding: dict[str, object]) -> object:
    if not isinstance(encoding, dict) or set(encoding) != {"type", "fields"}:
        raise ValueError("invalid program encoding")
    program_type, fields = encoding["type"], encoding["fields"]
    if program_type == "ComponentRelationProgram":
        if not isinstance(fields, dict) or set(fields) != {"action", "predicates"}:
            raise ValueError("invalid component-relation fields")
        action = fields["action"]
        if type(action) is not str or action not in COMPONENT_ACTIONS:
            raise ValueError("unsupported component action")
        return ComponentRelationProgram(action, _predicates(fields["predicates"]))
    if program_type == "MassRearrangementProgram":
        if not isinstance(fields, dict) or set(fields) != {"strategy"}:
            raise ValueError("invalid mass-rearrangement fields")
        strategy = fields["strategy"]
        if type(strategy) is not str or strategy not in MASS_STRATEGIES:
            raise ValueError("unsupported mass-rearrangement strategy")
        return MassRearrangementProgram(strategy)
    if program_type == "LocalRewriteProgram":
        if not isinstance(fields, dict) or set(fields) != {"action", "output_color"}:
            raise ValueError("invalid local-rewrite fields")
        if fields["action"] != "recolor_nonbackground" or type(fields["action"]) is not str:
            raise ValueError("unsupported local-rewrite action")
        color = fields["output_color"]
        if type(color) is not int or not 0 <= color <= 9:
            raise ValueError("local-rewrite output must be an exact ARC color")
        return LocalRewriteProgram(color)
    return decode_v04(encoding)
