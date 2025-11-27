"""Plotting helpers for time-series (0D) sweeps."""
from __future__ import annotations

from collections.abc import Iterable, Sequence

from plotly import graph_objects as go
from .core import MetadataError, SweepType
from ._shared import (
    ensure_context,
    extract_axis,
    extract_series,
    get_entry,
    pretty_label,
    resolve_measured_keys,
)
from .options import (
    resolve_axis_numbers,
    resolve_axis_titles,
    resolve_plot_title,
    resolve_show_legends,
)
from .styles import (
    apply_figure_size,
    apply_standard_layout,
    attach_metadata_annotation,
    set_figure_extent,
    bottom_padding,
    left_padding,
    top_padding,
    right_padding,
    DEFAULT_FIG_WIDTH,
    DEFAULT_FIG_HEIGHT,
)


def plot_time_series(
    source,
    measured_params: Iterable[str] | None = None,
    *,
    figure=None,
    title: str | None = None,
    show_metadata: bool = False,
    size: Sequence[int | float] = (DEFAULT_FIG_WIDTH, DEFAULT_FIG_HEIGHT),
    axis_titles: bool | dict | list | None = True,
    axis_numbers: bool | dict | list | None = True,
    plot_titles: bool | list | None = True,
    show_legends: bool | Sequence[bool] | None = True,
    start_index: int = 0,
) -> list[object]:
    """Plot individual follow parameters versus time for a Sweep0D dataset."""

    if size is None:
        raise ValueError("size cannot be None")
    ctx = ensure_context(source, SweepType.SWEEP_0D)
    resolved = resolve_measured_keys(ctx, measured_params)
    if figure is not None and len(resolved) != 1:
        raise ValueError("figure can only be supplied when plotting a single parameter")

    figures: list[object] = []
    defaults = {"x": "Time", "y": "Signal"}
    axes = tuple(defaults.keys())

    for idx, key in enumerate(resolved):
        entry = get_entry(ctx.parameter_data, key)
        x = extract_axis(entry, "time")
        if x is None:
            raise MetadataError("Unable to locate time axis in parameter data")
        y = extract_series(entry, key)
        fig = figure if idx == 0 and figure is not None else go.Figure()

        figure_index = start_index + idx
        axis_title_map = resolve_axis_titles(axis_titles, defaults, index=figure_index)
        axis_numbers_map = resolve_axis_numbers(axis_numbers, axes, index=figure_index)
        show_legend = resolve_show_legends(show_legends, index=figure_index)
        default_title = title or f"Time series: {pretty_label(key)}"
        fig_title, show_plot_title = resolve_plot_title(plot_titles, default_title, figure_index)
        show_axis_titles = any(axis_title_map.values())
        show_axis_numbers = any(axis_numbers_map.values())

        trace = go.Scatter(
            x=x,
            y=y,
            mode="lines+markers",
            name=pretty_label(key),
            showlegend=show_legend,
        )
        fig.add_trace(trace)

        apply_figure_size(fig, size=size)
        apply_standard_layout(
            fig,
            title=fig_title,
            xaxis_title=axis_title_map.get("x"),
            yaxis_title=axis_title_map.get("y"),
            legend_title=None,
            show_axis_titles=show_axis_titles,
            show_axis_numbers=show_axis_numbers,
            show_plot_title=show_plot_title,
            xaxis_numbers=axis_numbers_map.get("x", True),
            yaxis_numbers=axis_numbers_map.get("y", True),
            show_legend=show_legend,
        )
        if show_metadata:
            attach_metadata_annotation(fig, ctx)
        x_has_title = bool(axis_title_map.get("x"))
        x_has_numbers = axis_numbers_map.get("x", True)
        y_has_title = bool(axis_title_map.get("y"))
        y_has_numbers = axis_numbers_map.get("y", True)
        legend_pad = getattr(fig, "_legend_padding", 0.0)
        top_pad = top_padding(show_plot_title and bool(fig_title)) + legend_pad
        set_figure_extent(
            fig,
            pad_bottom=bottom_padding(x_has_title, x_has_numbers),
            pad_left=left_padding(y_has_title, y_has_numbers),
            pad_top=top_pad,
            pad_right=right_padding(),
        )
        figures.append(fig)
    return figures
