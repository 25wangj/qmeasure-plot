"""Plotting helpers for SimulSweep datasets."""
from __future__ import annotations

from collections.abc import Iterable

from ._plotly import require_graph_objects, require_make_subplots
from ._shared import (
    ensure_context,
    extract_axis,
    extract_series,
    get_entry,
    pretty_label,
    resolve_measured_keys,
)
from .core import MetadataError, SweepType, axis_dataset_key
from .styles import (
    add_subplot_dividers,
    apply_figure_size,
    apply_standard_layout,
    attach_metadata_annotation,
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
    show_legend: bool = False,
    show_metadata: bool = False,
    size: tuple[int | float, int | float] | list[int | float] | None = None,
) -> object:
    """Render a grid of scatter plots (measured params vs set params)."""

    ctx = ensure_context(source, SweepType.SIMUL)
    axes = list(ctx.metadata.axes)
    if not axes:
        raise MetadataError("SimulSweep metadata does not list any set parameters")

    measured_keys = resolve_measured_keys(ctx, measured_params)

    rows = len(measured_keys)
    cols = len(axes)

    make_subplots = require_make_subplots()
    fig = figure or make_subplots(
        rows=rows,
        cols=cols,
        shared_xaxes=False,
        shared_yaxes=False,
        subplot_titles=_make_subplot_titles(measured_keys, axes),
    )
    go = require_graph_objects()
    annotations = list(getattr(fig.layout, "annotations", []) or [])
    for row_idx, meas in enumerate(measured_keys, start=1):
        entry = get_entry(ctx.parameter_data, meas)
        y_values = extract_series(entry, meas)
        for col_idx, axis in enumerate(axes, start=1):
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
            color = SIMUL_COLORS[((row_idx - 1) * cols + (col_idx - 1)) % len(SIMUL_COLORS)]
            trace = go.Scatter(
                x=x_values,
                y=y_values,
                mode="lines+markers",
                name=f"{pretty_label(meas)} vs {_axis_label(axis)}",
                showlegend=False,
                marker={"color": color},
                line={"color": color},
            )
            fig.add_trace(trace, row=row_idx, col=col_idx)
            fig.update_xaxes(title_text=_axis_label(axis), row=row_idx, col=col_idx)
            annotations.append(
                _cell_legend_annotation(
                    row_idx, col_idx, rows, cols, meas, axis, color
                )
            )
        fig.update_yaxes(title_text=pretty_label(meas), row=row_idx, col=1)

    apply_standard_layout(fig, title=title or "Simultaneous sweep matrix")
    add_subplot_dividers(fig, rows, cols)
    apply_figure_size(fig, rows=rows, cols=cols, size=size)
    if annotations:
        fig.update_layout(annotations=annotations)
    if show_metadata:
        attach_metadata_annotation(fig, ctx)
    return fig


def _make_subplot_titles(measured_keys: list[str], axes: list) -> list[str]:
    titles: list[str] = []
    for meas in measured_keys:
        for axis in axes:
            titles.append(f"{pretty_label(meas)} vs {_axis_label(axis)}")
    return titles


def _axis_label(axis) -> str:
    base = axis.parameter or "Setpoint"
    if axis.instrument:
        return f"{axis.instrument.name} {base}"
    return base


def _cell_legend_annotation(row, col, rows, cols, meas, axis, color):
    x0 = (col - 1) / cols
    x1 = col / cols
    y0 = 1 - row / rows
    y1 = 1 - (row - 1) / rows
    width = (x1 - x0) * 0.92
    height = (y1 - y0) * 0.08
    text = (
        f"<span style='display:inline-flex;align-items:center;'>"
        f"<span style='display:inline-block;width:8px;height:8px;"
        f"background:{color};border-radius:2px;margin-right:4px;'></span>"
        f"{pretty_label(meas)}</span><br>"
        f"<span style='display:inline-flex;align-items:center;'>"
        f"<span style='display:inline-block;width:20px;height:2px;"
        f"background:{color};margin-right:4px;'></span>"
        f"{_axis_label(axis)}</span>"
    )
    return {
        "text": text,
        "showarrow": False,
        "xref": "paper",
        "yref": "paper",
        "x": x0 + width / 2 + (x1 - x0) * 0.04,
        "y": y1 - height / 2 - (y1 - y0) * 0.02,
        "xanchor": "center",
        "yanchor": "middle",
        "font": {"size": 10, "color": "#111827"},
        "align": "left",
        "bgcolor": "rgba(255,255,255,0.9)",
        "bordercolor": "#d1d5db",
        "borderwidth": 1,
    }


def _axis_series_from_dataset(ctx, axis_key: str):
    axis_key = axis_key or ""
    for entry in ctx.parameter_data.values():
        if axis_key in entry:
            return list(entry[axis_key])
    return None
