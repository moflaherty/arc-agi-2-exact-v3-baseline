"""Fixed private compositions approved by Issue #1437 OPTION_1."""

from __future__ import annotations

from arc_skill_engine._internal.development_vocabulary_v1 import (
    Axis,
    DevelopmentIdentityAuthority,
)
from arc_skill_engine._internal.development_vocabulary_v1._construction import (
    derived_grid,
    exact_color_equal,
)
from arc_skill_engine.runtime.context import EpistemicClass, EpistemicContext
from arc_skill_engine.runtime.values import ExactColor, GridValue

from .model import ZeroPolicy


def unary_tally_render(
    measure: int,
    axis: Axis,
    foreground: ExactColor,
    background: ExactColor,
    zero_policy: ZeroPolicy,
    authority: DevelopmentIdentityAuthority,
) -> GridValue:
    """Render an already-derived exact nonnegative measure as a unary bar."""

    if type(measure) is not int or measure < 0:
        raise ValueError("measure must be one exact nonnegative integer")
    if type(axis) is not Axis:
        raise TypeError("axis must be one exact Axis")
    if type(foreground) is not ExactColor or type(background) is not ExactColor:
        raise TypeError("foreground and background must be exact colors")
    if foreground.runtime_revision != background.runtime_revision:
        raise ValueError("tally colors must share one exact runtime revision")
    if exact_color_equal(foreground, background):
        raise ValueError("tally foreground and background colors must be distinct")
    if type(zero_policy) is not ZeroPolicy:
        raise TypeError("zero policy must be one exact ZeroPolicy")
    if measure == 0:
        if zero_policy is ZeroPolicy.REJECT:
            raise ValueError("zero measure rejected by explicit policy")
        cells = ((background,),)
    elif axis is Axis.ROWS:
        cells = (tuple(foreground for _ in range(measure)),)
    else:
        cells = tuple((foreground,) for _ in range(measure))
    return derived_grid(
        cells=cells,
        context=EpistemicContext(EpistemicClass.DERIVED_OBSERVATION),
        dependencies=(),
        runtime_revision=foreground.runtime_revision,
        authority=authority,
        purpose="unary-tally-render",
    )
