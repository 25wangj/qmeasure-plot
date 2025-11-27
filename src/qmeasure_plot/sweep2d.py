"""Plotting helpers for Sweep2D heatmaps."""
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
    DEFAULT_FONT,
    DEFAULT_FIG_WIDTH,
    DEFAULT_FIG_HEIGHT,
    COLORBAR_LABEL_NAME,
    apply_figure_size,
    apply_standard_layout,
    attach_metadata_annotation,
    set_figure_extent,
    bottom_padding,
    top_padding,
    right_padding,
    left_padding,
)

_COLORBAR_GAP_PX = 0.05 * DEFAULT_FIG_WIDTH
_COLORBAR_LABEL_SHIFT_PX = 0.03 * DEFAULT_FIG_WIDTH


def plot_heatmap(
    source,
    measured_params: Iterable[str] | str | None = None,
    *,
    figure=None,
    title: str | None = None,
    colorscale: str | Sequence = "Viridis",
    show_metadata: bool = False,
    size: Sequence[int | float] = (DEFAULT_FIG_WIDTH, DEFAULT_FIG_HEIGHT),
    axis_titles: bool | dict | list | None = True,
    axis_numbers: bool | dict | list | None = True,
    plot_titles: bool | list | None = True,
    show_legends: bool | Sequence[bool] | None = True,
    start_index: int = 0,
) -> list[object]:
    """Render heatmaps for all followed parameters in a Sweep2D dataset."""

    ctx = ensure_context(source, SweepType.SWEEP_2D)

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

    if figure is not None and len(resolved) != 1:
        raise ValueError("figure can only be supplied when plotting a single parameter")

    figures: list[object] = []
    for idx, key in enumerate(resolved):
        fig = figure if idx == 0 and figure is not None else go.Figure()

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
        xs, ys, grid = _reshape_heatmap(
            signal, inner_pts, outer_pts, inner_axis, outer_axis
        )
        defaults = {
            "x": _axis_label(inner_axis),
            "y": _axis_label(outer_axis),
            "z": pretty_label(key),
        }
        axes = tuple(defaults.keys())
        figure_index = start_index + idx
        axis_title_map = resolve_axis_titles(axis_titles, defaults, index=figure_index)
        axis_numbers_map = resolve_axis_numbers(axis_numbers, axes, index=figure_index)
        z_title = axis_title_map.get("z")
        z_numbers = axis_numbers_map.get("z", True)
        show_legend = resolve_show_legends(show_legends, index=figure_index)
        show_colorbar = bool(z_title) or z_numbers
        colorbar_label = z_title if z_title else None
        colorbar_x = 1.02
        label_offset = 0.0
        width_px = _figure_width(size)
        if show_colorbar and colorbar_label:
            gap = _COLORBAR_GAP_PX / width_px
            colorbar_x = 1.0 + gap
            label_offset = -(_COLORBAR_LABEL_SHIFT_PX / width_px)
        colorbar = {
            "len": 0.85,
            "thickness": 12,
            "outlinewidth": 0,
            "ticklabelposition": "outside right",
            "showticklabels": z_numbers,
            "x": colorbar_x,
            "tickfont": {
                "size": 12,
                "family": DEFAULT_FONT["family"],
                "color": DEFAULT_FONT["color"],
            },
        }
        fig.add_trace(
            go.Heatmap(
                x=xs,
                y=ys,
                z=grid,
                colorscale=colorscale,
                showscale=show_colorbar,
                colorbar=colorbar if show_colorbar else None,
            )
        )
        if show_colorbar and colorbar_label:
            _add_colorbar_label(fig, colorbar, colorbar_label, label_offset)
        default_title = title or f"{pretty_label(key)} heatmap"
        fig_title, show_plot_title = resolve_plot_title(plot_titles, default_title, figure_index)
        show_axis_titles = any(axis_title_map.get(axis) for axis in ("x", "y"))
        show_axis_numbers = any(axis_numbers_map.get(axis, True) for axis in ("x", "y"))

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
        extent_x1 = 1.0
        if show_colorbar:
            extent_x1 = max(extent_x1, colorbar_x)
            if colorbar_label and label_offset:
                label_x = colorbar_x + label_offset
                extent_x1 = max(extent_x1, label_x)
        x_has_title = bool(axis_title_map.get("x"))
        x_has_numbers = axis_numbers_map.get("x", True)
        y_has_title = bool(axis_title_map.get("y"))
        y_has_numbers = axis_numbers_map.get("y", True)
        legend_pad = getattr(fig, "_legend_padding", 0.0)
        top_pad = top_padding(show_plot_title and bool(fig_title)) + legend_pad
        set_figure_extent(
            fig,
            x1=extent_x1,
            pad_bottom=bottom_padding(x_has_title, x_has_numbers),
            pad_left=left_padding(y_has_title, y_has_numbers),
            pad_top=top_pad,
            pad_right=right_padding(z_title, z_numbers),
        )
        figures.append(fig)

    return figures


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


def _axis_series_from_dataset(ctx, axis_key: str | None):
    if not axis_key:
        return None
    for entry in ctx.parameter_data.values():
        if axis_key in entry:
            return list(entry[axis_key])
    return None


def _figure_width(size) -> float:
    try:
        width = float(size[0])
    except (TypeError, ValueError, IndexError):
        return DEFAULT_FIG_WIDTH
    return width if width > 0 else DEFAULT_FIG_WIDTH


def _add_colorbar_label(fig, colorbar: dict, text: str, offset: float):
    annotation = {
        "text": text,
        "textangle": -90,
        "x": colorbar.get("x", 1.02) + offset,
        "y": colorbar.get("y", 0.5),
        "xref": "paper",
        "yref": "paper",
        "showarrow": False,
        "font": {"size": 14, "family": DEFAULT_FONT["family"], "color": DEFAULT_FONT["color"]},
        "name": COLORBAR_LABEL_NAME,
        "xanchor": "left",
        "yanchor": "middle",
    }
    annotations = list(getattr(fig.layout, "annotations", []) or [])
    annotations.append(annotation)
    fig.update_layout(annotations=annotations)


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
