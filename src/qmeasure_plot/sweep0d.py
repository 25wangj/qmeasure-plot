"""Plotting helpers for time-series (0D) sweeps."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Iterable

from ._plotly import require_graph_objects
from .core import MetadataError, SweepType
from ._shared import (
    ensure_context,
    extract_axis,
    extract_series,
    get_entry,
    pretty_label,
    resolve_measured_keys,
)
from .styles import apply_figure_size, apply_standard_layout, attach_metadata_annotation


def plot_time_series(
    source,
    measured_params: Iterable[str] | None = None,
    *,
    figure=None,
    title: str | None = None,
    show_metadata: bool = False,
    size: tuple[int | float, int | float] | list[int | float] | None = None,
) -> object:
    """Plot one or more follow parameters versus time for a Sweep0D dataset."""

    ctx = ensure_context(source, SweepType.SWEEP_0D)
    go = require_graph_objects()
    fig = figure or go.Figure()
    resolved = resolve_measured_keys(ctx, measured_params)

    for idx, key in enumerate(resolved):
        entry = get_entry(ctx.parameter_data, key)
        x = extract_axis(entry, "time")
        if x is None:
            raise MetadataError("Unable to locate time axis in parameter data")
        y = extract_series(entry, key)
        trace = go.Scatter(
            x=x,
            y=y,
            mode="lines+markers",
            name=pretty_label(key),
        )
        fig.add_trace(trace)

    apply_standard_layout(
        fig,
        title=title or "Time series",
        xaxis_title="Time",
        yaxis_title="Signal",
        legend_title="Parameters",
    )
    apply_figure_size(fig, size=size)
    if show_metadata:
        attach_metadata_annotation(fig, ctx)
    return fig
