"""Plotting helpers for SimulSweep datasets."""
from __future__ import annotations

from collections.abc import Iterable, Sequence

from plotly import graph_objects as go
from ._shared import (
    ensure_context,
    extract_axis,
    extract_series,
    get_entry,
    pretty_label,
    resolve_measured_keys,
)
from .core import MetadataError, SweepType, axis_dataset_key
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
    top_padding,
    right_padding,
    left_padding,
    DEFAULT_FIG_WIDTH,
    DEFAULT_FIG_HEIGHT,
)

SIMUL_COLORS = [
    "#1f77b4",
    "#ff7f0e",
    "#2ca02c",
    "#d62728",
    "#9467bd",
    "#8c564b",
    "#e377c2",
    "#7f7f7f",
]


def plot_matrix(
    source,
    measured_params: Iterable[str] | None = None,
    *,
    figure=None,
    title: str | None = None,
    show_legends: bool | Sequence[bool] | None = True,
    show_metadata: bool = False,
    size: Sequence[int | float] = (DEFAULT_FIG_WIDTH, DEFAULT_FIG_HEIGHT),
    axis_titles: bool | dict | list | None = True,
    axis_numbers: bool | dict | list | None = True,
    plot_titles: bool | list | None = True,
    start_index: int = 0,
) -> list[object]:
    """Render scatter plots (measured params vs set params)."""

    ctx = ensure_context(source, SweepType.SIMUL)
    axes = list(ctx.metadata.axes)
    if not axes:
        raise MetadataError("SimulSweep metadata does not list any set parameters")

    measured_keys = resolve_measured_keys(ctx, measured_params)

    total_plots = len(measured_keys) * len(axes)
    if figure is not None and total_plots != 1:
        raise ValueError("figure can only be supplied when rendering a single plot")

    axis_count = len(axes)
    figures: list[object] = []
    fig_index = start_index
    for row_idx, meas in enumerate(measured_keys):
        entry = get_entry(ctx.parameter_data, meas)
        y_values = extract_series(entry, meas)
        for col_idx, axis in enumerate(axes):
            fig = figure if len(figures) == 0 and figure is not None else go.Figure()

            defaults = {"x": _axis_label(axis), "y": pretty_label(meas)}
            axes_keys = tuple(defaults.keys())
            axis_title_map = resolve_axis_titles(axis_titles, defaults, index=fig_index)
            axis_numbers_map = resolve_axis_numbers(axis_numbers, axes_keys, index=fig_index)
            default_title = title or f"{pretty_label(meas)} vs {_axis_label(axis)}"
            fig_title, show_plot_title = resolve_plot_title(
                plot_titles, default_title, fig_index
            )
            show_axis_titles = any(axis_title_map.values())
            show_axis_numbers = any(axis_numbers_map.values())
            show_legend = resolve_show_legends(show_legends, index=fig_index)
        
            axis_key = axis_dataset_key(axis)
            if axis_key is None:
                raise MetadataError("Unable to derive dataset key for simul axis")
            x_values = extract_axis(entry, axis_key)
            if x_values is None:
                x_values = _axis_series_from_dataset(ctx, axis_key)
            if x_values is None:
                raise MetadataError(
                    f"Axis '{axis_key}' not stored in dataset for parameter '{meas}'"
                )
            color = SIMUL_COLORS[((row_idx) * axis_count + col_idx) % len(SIMUL_COLORS)]
            trace = go.Scatter(
                x=x_values,
                y=y_values,
                mode="lines+markers",
                name=f"{pretty_label(meas)} vs {_axis_label(axis)}",
                showlegend=show_legend,
                marker={"color": color},
                line={"color": color},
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
                pad_right=right_padding()
            )
            figures.append(fig)
            fig_index += 1

    return figures


def _axis_label(axis) -> str:
    base = axis.parameter or "Setpoint"
    if axis.instrument:
        return f"{axis.instrument.name} {base}"
    return base


def _axis_series_from_dataset(ctx, axis_key: str):
    axis_key = axis_key or ""
    for entry in ctx.parameter_data.values():
        if axis_key in entry:
            return list(entry[axis_key])
    return None
