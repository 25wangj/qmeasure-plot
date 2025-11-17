"""High-level auto-plot dispatcher."""
from __future__ import annotations

from . import simul, sweep0d, sweep1d, sweep2d
from .core import SweepType, as_plot_context


def auto_plot(
    source,
    *,
    size: tuple[int | float, int | float] | list[int | float] | None = None,
    **kwargs,
):
    """Dispatch to the appropriate plotting helper based on sweep metadata."""

    ctx = as_plot_context(source)
    sweep_type = ctx.metadata.sweep_type
    if sweep_type is SweepType.SWEEP_0D:
        return sweep0d.plot_time_series(ctx, size=size, **kwargs)
    if sweep_type is SweepType.SWEEP_1D:
        return sweep1d.plot_traces(ctx, size=size, **kwargs)
    if sweep_type is SweepType.SWEEP_2D:
        return sweep2d.plot_heatmap(ctx, size=size, **kwargs)
    if sweep_type is SweepType.SIMUL:
        return simul.plot_matrix(ctx, size=size, **kwargs)
    raise NotImplementedError(f"auto_plot does not yet support {sweep_type.value}")
