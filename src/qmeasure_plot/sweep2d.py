"""Plotting helpers for Sweep2D heatmaps."""
from __future__ import annotations

from collections.abc import Iterable, Sequence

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
from .styles import add_subplot_dividers, apply_figure_size, apply_standard_layout, attach_metadata_annotation


def plot_heatmap(
    source,
    measured_params: Iterable[str] | str | None = None,
    *,
    figure=None,
    title: str | None = None,
    colorscale: str | Sequence = "Viridis",
    show_metadata: bool = False,
    columns: int | None = None,
    size: tuple[int | float, int | float] | list[int | float] | None = None,
) -> object:
    """Render heatmaps for all followed parameters in a Sweep2D dataset."""

    ctx = ensure_context(source, SweepType.SWEEP_2D)
    go = require_graph_objects()

    inner_axis = ctx.metadata.axis("inner")
    outer_axis = ctx.metadata.axis("outer")
    if inner_axis is None or outer_axis is None:
        raise MetadataError("Sweep2D metadata missing inner/outer axis definitions")

    inner_key = axis_dataset_key(inner_axis)
    outer_key = axis_dataset_key(outer_axis)
    if inner_key is None or outer_key is None:
        raise MetadataError("Unable to derive dataset keys for Sweep2D axes")

    resolved = _resolve_measured_keys(ctx, measured_params)
    if not resolved:
        raise MetadataError("Sweep2D dataset does not expose measured parameters")

    cols = columns or len(resolved)
    rows = (len(resolved) + cols - 1) // cols
    make_subplots = require_make_subplots()
    fig = figure or make_subplots(
        rows=rows,
        cols=cols,
        shared_xaxes=False,
        shared_yaxes=False,
        subplot_titles=[pretty_label(key) for key in resolved],
    )

    existing_annotations = list(getattr(fig.layout, "annotations", []) or [])

    layout_json = fig.to_plotly_json().get("layout", {})

    for idx, key in enumerate(resolved):
        entry = get_entry(ctx.parameter_data, key)
        inner_pts = extract_axis(entry, inner_key) or _axis_series_from_dataset(
            ctx, inner_key
        )
        outer_pts = extract_axis(entry, outer_key) or _axis_series_from_dataset(
            ctx, outer_key
        )
        signal = extract_series(entry, key)
        if inner_pts is None or outer_pts is None:
            raise MetadataError(
                f"Sweep2D dataset missing axis arrays in parameter data for {key}"
            )
        xs, ys, grid = _reshape_heatmap(signal, inner_pts, outer_pts, inner_axis, outer_axis)
        row = idx // cols + 1
        col = idx % cols + 1
        xaxis_name = f"xaxis{idx+1}"
        yaxis_name = f"yaxis{idx+1}"
        if hasattr(fig, "get_subplot"):
            try:
                raw_x, raw_y = fig.get_subplot(row, col)
                xaxis_name = _coerce_axis_name(raw_x, xaxis_name)
                yaxis_name = _coerce_axis_name(raw_y, yaxis_name)
            except Exception:
                pass
        x_layout = layout_json.get(xaxis_name, {})
        y_layout = layout_json.get(yaxis_name, {})
        x_domain = tuple(x_layout.get("domain", ((col - 1) / cols, col / cols)))
        y_domain = tuple(y_layout.get("domain", (1 - row / rows, 1 - (row - 1) / rows)))

        row_height = y_domain[1] - y_domain[0]
        col_width = x_domain[1] - x_domain[0]
        title_font_size = min(12, row_height * 200)
        pad = max(col_width * 0.02, 0.01)
        colorbar_x = max(
            x_domain[0] + pad, x_domain[1] - pad
        )
        orientation = "right"
        colorbar_x = min(x_domain[1] + pad, 0.98)
        tick_position = "outside right"
        colorbar = {
            "x": colorbar_x,
            "xanchor": orientation,
            "len": row_height * 0.85,
            "y": y_domain[0] + row_height / 2,
            "yanchor": "middle",
            "thickness": 12,
            "outlinewidth": 0,
            "ticklabelposition": tick_position,
        }
        fig.add_trace(
            go.Heatmap(
                x=xs,
                y=ys,
                z=grid,
                colorscale=colorscale,
                colorbar=colorbar,
                showscale=True,
            ),
            row=row,
            col=col,
        )
        fig.update_xaxes(title_text=_axis_label(inner_axis), row=row, col=col)
        fig.update_yaxes(title_text=_axis_label(outer_axis), row=row, col=col)
        label_x = (
            colorbar_x + pad if orientation == "left" else colorbar_x - pad
        )
        existing_annotations.append(
            {
                "text": pretty_label(key),
                "textangle": -90,
                "showarrow": False,
                "x": label_x,
                "xref": "paper",
                "y": colorbar["y"],
                "yref": "paper",
                "font": {"size": title_font_size},
                "align": "center",
            }
        )

    apply_standard_layout(
        fig,
        title=title or _default_title(inner_axis, outer_axis),
        xaxis_title=_axis_label(inner_axis),
        yaxis_title=_axis_label(outer_axis),
    )
    margin = {}
    if fig.layout.margin:
        margin = fig.layout.margin.to_plotly_json()
    margin["r"] = max(margin.get("r", 30), 120)
    fig.update_layout(margin=margin)
    fig.update_layout(annotations=existing_annotations)
    add_subplot_dividers(fig, rows, cols)
    apply_figure_size(fig, rows=rows, cols=cols, size=size)
    if show_metadata:
        attach_metadata_annotation(fig, ctx)
    return fig


def _reshape_heatmap(
    signal: Sequence,
    inner_pts,
    outer_pts,
    inner_axis,
    outer_axis,
) -> tuple[list, list, list[list]]:
    x_axis_pts, x_inds = _to_axis_inds(inner_pts, inner_axis)
    y_axis_pts, y_inds = _to_axis_inds(outer_pts, outer_axis)

    rows: list[list] = [[None] * len(x_axis_pts) for i in range(len(y_axis_pts))]
    for i in range(len(signal)):
        if rows[y_inds[i]][x_inds[i]] is None:
            rows[y_inds[i]][x_inds[i]] = signal[i]

    return x_axis_pts, y_axis_pts, rows


def _axis_label(axis) -> str:
    base = axis.parameter or "Setpoint"
    if axis.instrument:
        return f"{axis.instrument.name} {base}"
    return base


def _default_title(inner_axis, outer_axis) -> str:
    return f"Heatmap: {_axis_label(inner_axis)} vs {_axis_label(outer_axis)}"

def _axis_series_from_dataset(ctx, axis_key: str | None):
    if not axis_key:
        return None
    for entry in ctx.parameter_data.values():
        if axis_key in entry:
            return list(entry[axis_key])
    return None


def _coerce_axis_name(value, fallback: str) -> str:
    if isinstance(value, str):
        return value
    name = getattr(value, "name", None)
    if isinstance(name, str):
        return name
    return fallback


def _resolve_measured_keys(ctx, measured_params):
    if isinstance(measured_params, str):
        measured_params = [measured_params]
    return resolve_measured_keys(ctx, measured_params)


def _to_axis_inds(pts, axis):
    start = float(axis.raw.get("start"))
    stop = float(axis.raw.get("stop"))
    step = float(axis.raw.get("step"))
    
    count = round((stop - start) / step) + 1
    axis_pts = [start + i * step for i in range(count)]
    inds = []
    for pt in pts:
        ind = round((pt - start) / step)
        inds.append(max(min(ind, count - 1), 0))

    return axis_pts, inds
