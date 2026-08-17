"""Private fixed-composition macros for Development Vocabulary Wave 1."""

from __future__ import annotations

from arc_skill_engine.runtime.values import GridValue

from ._construction import derived_grid, require_grid
from .model import Axis, DevelopmentIdentityAuthority
from .operations import concatenate_grids


def reflect_grid(
    grid: GridValue,
    axis: Axis,
    authority: DevelopmentIdentityAuthority,
) -> GridValue:
    """Exact whole-grid reflection macro over a fixed total bijection."""

    grid = require_grid(grid)
    if type(axis) is not Axis:
        raise TypeError("axis must be one exact Axis")
    if axis is Axis.COLUMNS:
        cells = tuple(tuple(reversed(row)) for row in grid.cells)
    else:
        cells = tuple(reversed(grid.cells))
    return derived_grid(
        cells=cells,
        context=grid.context,
        dependencies=grid.dependencies,
        runtime_revision=grid.runtime_revision,
        authority=authority,
        purpose="exact-grid-reflection",
    )


def periodic_extension_to_extent(
    grid: GridValue,
    *,
    axis: Axis,
    period: int,
    target_length: int,
    authority: DevelopmentIdentityAuthority,
) -> GridValue:
    """Extend one externally evidenced exact axis period to a declared length."""

    grid = require_grid(grid)
    if type(axis) is not Axis:
        raise TypeError("axis must be one exact Axis")
    if type(period) is not int or type(target_length) is not int:
        raise TypeError("period and target length must be exact integers")
    source_length = grid.extent.height if axis is Axis.ROWS else grid.extent.width
    if period <= 0 or period > source_length:
        raise ValueError("period must be positive and no larger than the source axis")
    if target_length < source_length:
        raise ValueError("periodic extension cannot shrink its source axis")
    if axis is Axis.ROWS:
        if any(grid.cells[index] != grid.cells[index % period] for index in range(source_length)):
            raise ValueError("supplied row period is not exact over the complete input")
        cells = tuple(grid.cells[index % period] for index in range(target_length))
    else:
        for row in grid.cells:
            if any(row[index] != row[index % period] for index in range(source_length)):
                raise ValueError("supplied column period is not exact over the complete input")
        cells = tuple(
            tuple(row[index % period] for index in range(target_length))
            for row in grid.cells
        )
    return derived_grid(
        cells=cells,
        context=grid.context,
        dependencies=grid.dependencies,
        runtime_revision=grid.runtime_revision,
        authority=authority,
        purpose="periodic-extension",
    )


def reflect_and_concatenate(
    grid: GridValue,
    *,
    reflection_axis: Axis,
    concatenation_axis: Axis,
    reflected_first: bool,
    authority: DevelopmentIdentityAuthority,
) -> GridValue:
    """Fixed reflection/concatenation convenience macro with explicit order."""

    reflected = reflect_grid(grid, reflection_axis, authority)
    original = derived_grid(
        cells=grid.cells,
        context=grid.context,
        dependencies=grid.dependencies,
        runtime_revision=grid.runtime_revision,
        authority=authority,
        purpose="reflection-concatenation-original",
    )
    operands = (reflected, original) if reflected_first else (original, reflected)
    output, _ = concatenate_grids(operands, concatenation_axis, authority)
    return output
