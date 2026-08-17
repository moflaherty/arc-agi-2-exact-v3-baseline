"""Fail-closed construction helpers for private development vocabulary."""

from __future__ import annotations

from arc_skill_engine.runtime.context import EpistemicContext, derive_output_context
from arc_skill_engine.runtime.geometry import CoordinateFrame, Extent
from arc_skill_engine.runtime.references import ExactSubjectReference, GovernedReference
from arc_skill_engine.runtime.values import ExactColor, GridValue, MaskValue

from .model import DevelopmentIdentityAuthority


def fresh(authority: DevelopmentIdentityAuthority, purpose: str) -> ExactSubjectReference:
    reference = authority.allocate_subject(purpose=purpose)
    if type(reference) is not ExactSubjectReference:
        raise TypeError("development identity authority returned a malformed subject")
    return reference


def mask_from_cells(
    source: GridValue,
    cells: tuple[tuple[bool, ...], ...],
    authority: DevelopmentIdentityAuthority,
    purpose: str,
) -> MaskValue:
    return MaskValue(
        fresh(authority, f"{purpose}:mask"),
        source.extent,
        source.frame,
        source.context,
        cells,
        fresh(authority, f"{purpose}:derivation"),
        fresh(authority, f"{purpose}:provenance"),
        source.dependencies,
        source.runtime_revision,
    )


def derived_grid(
    *,
    cells: tuple[tuple[ExactColor, ...], ...],
    context: EpistemicContext,
    dependencies: tuple[GovernedReference, ...],
    runtime_revision: str,
    authority: DevelopmentIdentityAuthority,
    purpose: str,
) -> GridValue:
    extent = Extent(len(cells), len(cells[0]))
    frame = CoordinateFrame(fresh(authority, f"{purpose}:frame"), extent)
    return GridValue(
        fresh(authority, f"{purpose}:grid"),
        extent,
        frame,
        derive_output_context(context),
        cells,
        fresh(authority, f"{purpose}:derivation"),
        fresh(authority, f"{purpose}:provenance"),
        dependencies,
        runtime_revision,
    )


def require_grid(value: object, name: str = "grid") -> GridValue:
    if type(value) is not GridValue:
        raise TypeError(f"{name} must be one exact GridValue")
    return value


def require_mask(value: object, name: str = "mask") -> MaskValue:
    if type(value) is not MaskValue:
        raise TypeError(f"{name} must be one exact MaskValue")
    return value


def exact_color_equal(left: ExactColor, right: ExactColor) -> bool:
    if type(left) is not ExactColor or type(right) is not ExactColor:
        return False
    if left.runtime_revision != right.runtime_revision:
        return False
    try:
        return (
            left.token == right.token
            and left.subject == right.subject
            and left.binding_record == right.binding_record
        )
    except Exception as exc:
        raise ValueError("exact color comparison failed closed") from exc


def same_frame_basis(left: CoordinateFrame, right: CoordinateFrame) -> bool:
    return (
        left.origin_row == right.origin_row
        and left.origin_col == right.origin_col
        and left.row_axis is right.row_axis
        and left.column_axis is right.column_axis
    )


def ordered_dependencies(grids: tuple[GridValue, ...]) -> tuple[GovernedReference, ...]:
    result: list[GovernedReference] = []
    for grid in grids:
        for dependency in grid.dependencies:
            if dependency not in result:
                result.append(dependency)
    return tuple(result)
