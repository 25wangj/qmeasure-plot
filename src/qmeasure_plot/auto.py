"""Automatic plotting dispatcher + dashboard builder."""
from __future__ import annotations

from collections.abc import Sequence
from copy import deepcopy
import math
from typing import Any

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from .core import MetadataError, PlotContext, PlotDataset, SweepType, as_plot_context
from .options import resolve_show_legends
from .simul import plot_matrix
from .sweep0d import plot_time_series
from .sweep1d import plot_traces
from .sweep2d import plot_heatmap
from .styles import (
    DEFAULT_FIG_HEIGHT,
    DEFAULT_FIG_WIDTH,
    FIGURE_EXTENT_NAME,
    TITLE_ANNOTATION_NAME,
    update_legend_layout,
)

_HELPERS = {
    SweepType.SWEEP_0D: plot_time_series,
    SweepType.SWEEP_1D: plot_traces,
    SweepType.SWEEP_2D: plot_heatmap,
    SweepType.SIMUL: plot_matrix,
}
_FIGURE_TITLE_MARGIN = 50.0
_TITLE_TOP_PADDING = 10
_DIVIDER_LINE_STYLE = {
    "color": "rgba(160, 160, 160, 0.5)",
    "width": 2,
    "dash": "dash",
}

def auto_plot(
    *datasets,
    cols: int = 2,
    size: Sequence[int | float] = (DEFAULT_FIG_WIDTH, DEFAULT_FIG_HEIGHT),
    figure_title: str | None = None,
    plot_titles: bool | Sequence | None = True,
    axis_titles: bool | Sequence | None = True,
    axis_numbers: bool | Sequence | None = True,
    show_legends: bool | Sequence[bool] | None = True,
    show_dividers: bool = True,
    **plot_kwargs: Any,
) -> go.Figure:
    """Render one or more datasets using the appropriate sweep helper.

    The resulting plots are arranged inside a single interactive Plotly dashboard.
    Set ``show_dividers=False`` to suppress the dashed separators between subplot cells.
    """

    normalized = _normalize_dataset_inputs(datasets)
    if not normalized:
        raise ValueError("auto_plot requires at least one dataset")
    if cols <= 0:
        raise ValueError("cols must be a positive integer")
    if "figure" in plot_kwargs:
        raise ValueError("auto_plot does not support supplying a custom Plotly figure")
    resolved_size = _normalize_size(size)

    generated: list[go.Figure] = []
    legend_flags: list[bool] = []
    for dataset in normalized:
        ctx = as_plot_context(dataset)
        helper = _HELPERS.get(ctx.metadata.sweep_type)
        if helper is None:
            raise MetadataError(
                f"Unsupported sweep type '{ctx.metadata.sweep_type.value}' in auto_plot"
            )
        helper_kwargs = dict(plot_kwargs)
        helper_kwargs.update(
            {
                "size": resolved_size,
                "plot_titles": plot_titles,
                "axis_titles": axis_titles,
                "axis_numbers": axis_numbers,
                "show_legends": False,
                "start_index": len(generated),
            }
        )
        figures = helper(ctx, **helper_kwargs)
        for fig in figures:
            if not isinstance(fig, go.Figure):
                raise TypeError("plot helpers must return Plotly Figure objects")
        for _ in figures:
            resolved = bool(resolve_show_legends(show_legends, index=len(legend_flags)))
            legend_flags.append(resolved and ctx.metadata.sweep_type.value != SweepType.SWEEP_2D)
        generated.extend(figures)

    grid = _compose_grid(
        generated,
        legend_flags=legend_flags,
        cols=cols,
        cell_size=resolved_size,
        figure_title=figure_title,
        show_dividers=show_dividers,
    )
    return grid


def _normalize_dataset_inputs(
    datasets: Sequence,
) -> list[PlotContext | PlotDataset | Any]:
    if len(datasets) == 1 and _is_sequence_of_inputs(datasets[0]):
        return list(datasets[0])
    return list(datasets)


def _is_sequence_of_inputs(candidate: Any) -> bool:
    if isinstance(candidate, (PlotContext, PlotDataset)):
        return False
    if isinstance(candidate, (str, bytes)):
        return False
    return isinstance(candidate, Sequence)


def _normalize_size(value: Sequence[int | float]) -> tuple[float, float]:
    if value is None:
        raise ValueError("size cannot be None")
    if len(value) != 2:
        raise ValueError("size must be a 2-element sequence")
    width, height = value
    if width <= 0 or height <= 0:
        raise ValueError("size dimensions must be positive")
    return float(width), float(height)


def _compose_grid(
    figures: list[go.Figure],
    legend_flags: list[bool],
    *,
    cols: int,
    cell_size: tuple[float, float],
    figure_title: str | None,
    show_dividers: bool,
) -> go.Figure:
    if not figures:
        fig = go.Figure()
        if figure_title:
            fig.update_layout(_overall_title_layout(figure_title))
        return fig

    rows = math.ceil(len(figures) / cols)
    specs = [[{"type": "xy"} for _ in range(cols)] for _ in range(rows)]

    extent_pairs = [_compute_paper_extents(fig) for fig in figures]
    cell_dims = [
        _resolve_cell_dimensions(cell_size, fig, x_extent, y_extent)
        for fig, (x_extent, y_extent) in zip(figures, extent_pairs)
    ]
    cell_width = max(width for width, _ in cell_dims)
    cell_height = max(height for _, height in cell_dims)
    base_width = cell_width * cols
    base_height = cell_height * rows
    grid = make_subplots(
        rows=rows,
        cols=cols,
        specs=specs,
        horizontal_spacing=0,
        vertical_spacing=0,
    )
    base_layout = figures[0].layout
    grid.update_layout(
        width=base_width,
        height=base_height,
        font=base_layout.font or None,
        paper_bgcolor=getattr(base_layout, "paper_bgcolor", None),
        plot_bgcolor=getattr(base_layout, "plot_bgcolor", None),
        margin={"l": 0, "r": 0, "t": 0, "b": 0},
    )

    for idx, child in enumerate(figures):
        row = idx // cols + 1
        col = idx % cols + 1
        subplot_index = idx + 1
        xaxis_name = _axis_name("xaxis", subplot_index)
        yaxis_name = _axis_name("yaxis", subplot_index)
        xaxis_layout = getattr(grid.layout, xaxis_name)
        yaxis_layout = getattr(grid.layout, yaxis_name)
        x_domain = tuple(xaxis_layout.domain)
        y_domain = tuple(yaxis_layout.domain)
        x_extent, y_extent = extent_pairs[idx]
        x_transform, _ = _build_linear_transform(x_extent, x_domain)
        y_transform, y_scale = _build_linear_transform(y_extent, y_domain)
        x_transform_fig, _ = _build_linear_transform((0, 1), x_domain)
        y_transform_fig, _ = _build_linear_transform((0, 1), y_domain)
        has_title_annotation = _has_title_annotation(child.layout.annotations)
        legend_flag = legend_flags[idx] if idx < len(legend_flags) else True
        for trace in child.data:
            trace_copy = deepcopy(trace)
            trace_copy.showlegend = bool(legend_flag)
            _apply_trace_overrides(trace_copy, x_transform, y_transform, y_scale)
            grid.add_trace(trace_copy, row=row, col=col)
        _apply_axis_layout(grid, child.layout, row, col, x_transform, y_transform)
        _transfer_annotations(
            grid,
            child.layout.annotations,
            x_transform,
            y_transform,
            subplot_index,
        )
        _transfer_title(
            grid,
            child.layout.title,
            x_transform_fig,
            y_transform_fig,
        )
        _transfer_shapes(
            grid,
            child.layout.shapes,
            x_transform,
            y_transform,
            subplot_index,
        )

    if show_dividers:
        _add_cell_dividers(grid, rows, cols)

    update_legend_layout(
        grid,
        num_columns=cols,
    )
    _hide_empty_cells(grid, len(figures), rows, cols)
    top_margin = _FIGURE_TITLE_MARGIN if figure_title else 0.0
    top_margin += grid._legend_padding
    margin = {
        "l": 0,
        "r": 0,
        "t": top_margin,
        "b": 0,
    }
    grid.update_layout(height=base_height + top_margin, margin=margin)
    if figure_title:
        grid.update_layout(_overall_title_layout(figure_title))
    return grid


def _resolve_cell_dimensions(
    cell_size: tuple[float, float],
    fig: go.Figure,
    extent_x: tuple[float, float],
    extent_y: tuple[float, float],
) -> tuple[float, float]:
    if cell_size:
        width, height = cell_size
    else:
        width = getattr(fig.layout, "width", DEFAULT_FIG_WIDTH)
        height = getattr(fig.layout, "height", DEFAULT_FIG_HEIGHT)
    return float(width), float(height)


def _overall_title_layout(title: str) -> dict[str, Any]:
    return {
        "title": {
            "font": {"size": 30},
            "text": title,
            "x": 0.5,
            "xanchor": "center",
            "y": 1.0,
            "yanchor": "top",
            "pad": {"t":_TITLE_TOP_PADDING}
        }
    }


def _axis_name(prefix: str, index: int) -> str:
    if index == 1:
        return prefix
    return f"{prefix}{index}"


def _apply_axis_layout(
    grid: go.Figure,
    layout: go.Layout,
    row: int,
    col: int,
    x_transform,
    y_transform,
) -> None:
    xaxis = getattr(layout, "xaxis", None)
    if xaxis:
        config = _sanitize_axis_config(xaxis.to_plotly_json())
        config = _apply_domain_transform(config, x_transform, default_domain=(0.0, 1.0))
        grid.update_xaxes(config, row=row, col=col)
    yaxis = getattr(layout, "yaxis", None)
    if yaxis:
        config = _sanitize_axis_config(yaxis.to_plotly_json())
        config = _apply_domain_transform(config, y_transform, default_domain=(0.0, 1.0))
        grid.update_yaxes(config, row=row, col=col)


def _sanitize_axis_config(config: dict[str, Any]) -> dict[str, Any]:
    for key in ("anchor", "overlaying", "matches", "scaleanchor", "scaleratio"):
        config.pop(key, None)
    return config


def _apply_domain_transform(
    config: dict[str, Any],
    transform,
    *,
    default_domain: tuple[float, float] | None = None,
) -> dict[str, Any]:
    domain = config.get("domain")
    if not domain:
        if default_domain is None:
            return config
        domain = default_domain
    config["domain"] = tuple(transform(float(value)) for value in domain)
    return config


def _transfer_annotations(
    grid: go.Figure,
    annotations,
    x_transform,
    y_transform,
    subplot_index: int,
) -> None:
    if not annotations:
        return
    existing = list(getattr(grid.layout, "annotations", []) or [])
    for annotation in annotations:
        ann = _to_plotly_dict(annotation)
        if not ann:
            continue
        _remap_annotation_axes(ann, subplot_index)
        _scale_annotation_position(ann, x_transform, y_transform)
        existing.append(ann)
    grid.update_layout(annotations=existing)


def _apply_trace_overrides(
    trace,
    x_transform,
    y_transform,
    y_scale: float,
) -> None:
    colorbar = getattr(trace, "colorbar", None)
    if not colorbar:
        return
    cb = _to_plotly_dict(colorbar)
    if not cb:
        return
    x_val = cb.get("x", 1.02)
    y_val = cb.get("y", 0.5)
    len_val = cb.get("len")
    if x_val is not None:
        cb["x"] = _safe_transform(x_transform, x_val)
    if y_val is not None:
        cb["y"] = _safe_transform(y_transform, y_val)
    if len_val is not None:
        cb["len"] = max(0.0, min(1.0, abs(float(len_val)) * abs(y_scale)))
    cb.setdefault("lenmode", "fraction")
    trace.update(colorbar=cb)


def _transfer_title(
    grid: go.Figure,
    title,
    x_transform,
    y_transform,
) -> None:
    if not title:
        return
    payload = _to_plotly_dict(title)
    text = (payload.get("text") or "").strip()
    if not text:
        return
    x_loc = float(payload.get("x", 0.5))
    y_loc = float(payload.get("y", 1))
    x_pos = _safe_transform(x_transform, x_loc)
    y_pos = _safe_transform(y_transform, y_loc)
    annotation = {
        "text": text,
        "showarrow": False,
        "xref": "paper",
        "yref": "paper",
        "x": x_pos,
        "y": y_pos,
        "xanchor": payload.get("xanchor", "center"),
        "yanchor": payload.get("yanchor", "top"),
        "font": payload.get("font"),
    }
    existing = list(getattr(grid.layout, "annotations", []) or [])
    existing.append(annotation)
    grid.update_layout(annotations=existing)


def _transfer_shapes(
    grid: go.Figure,
    shapes,
    x_transform,
    y_transform,
    subplot_index: int,
) -> None:
    if not shapes:
        return
    existing = list(getattr(grid.layout, "shapes", []) or [])
    for shape in shapes:
        shp = _to_plotly_dict(shape)
        if not shp:
            continue
        _remap_shape_axes(shp, subplot_index)
        _scale_shape_position(shp, x_transform, y_transform)
        existing.append(shp)
    grid.update_layout(shapes=existing)


def _remap_annotation_axes(annotation: dict[str, Any], subplot_index: int) -> None:
    if annotation.get("xref", "paper").startswith("x"):
        annotation["xref"] = _axis_ref("x", subplot_index)
    if annotation.get("yref", "paper").startswith("y"):
        annotation["yref"] = _axis_ref("y", subplot_index)
    if annotation.get("axref", "paper").startswith("x"):
        annotation["axref"] = _axis_ref("x", subplot_index)
    if annotation.get("ayref", "paper").startswith("y"):
        annotation["ayref"] = _axis_ref("y", subplot_index)


def _scale_annotation_position(
    annotation: dict[str, Any],
    x_transform,
    y_transform,
) -> None:
    if annotation.get("xref", "paper") == "paper" and annotation.get("x") is not None:
        annotation["x"] = _safe_transform(x_transform, annotation["x"])
    if annotation.get("yref", "paper") == "paper" and annotation.get("y") is not None:
        annotation["y"] = _safe_transform(y_transform, annotation["y"])
    if annotation.get("axref", "paper") == "paper" and annotation.get("ax") is not None:
        annotation["ax"] = _safe_transform(x_transform, annotation["ax"])
    if annotation.get("ayref", "paper") == "paper" and annotation.get("ay") is not None:
        annotation["ay"] = _safe_transform(y_transform, annotation["ay"])


def _remap_shape_axes(shape: dict[str, Any], subplot_index: int) -> None:
    for key in ("xref", "axref"):
        if shape.get(key, "paper").startswith("x"):
            shape[key] = _axis_ref("x", subplot_index)
    for key in ("yref", "ayref"):
        if shape.get(key, "paper").startswith("y"):
            shape[key] = _axis_ref("y", subplot_index)


def _scale_shape_position(
    shape: dict[str, Any],
    x_transform,
    y_transform,
) -> None:
    xref = shape.get("xref", "paper")
    axref = shape.get("axref", xref)
    if xref == "paper":
        for key in ("x0", "x1"):
            if key in shape:
                shape[key] = _safe_transform(x_transform, shape[key])
    if axref == "paper":
        for key in ("ax", "ax0", "ax1"):
            if key in shape:
                shape[key] = _safe_transform(x_transform, shape[key])
    yref = shape.get("yref", "paper")
    ayref = shape.get("ayref", yref)
    if yref == "paper":
        for key in ("y0", "y1"):
            if key in shape:
                shape[key] = _safe_transform(y_transform, shape[key])
    if ayref == "paper":
        for key in ("ay", "ay0", "ay1"):
            if key in shape:
                shape[key] = _safe_transform(y_transform, shape[key])


def _axis_ref(prefix: str, index: int) -> str:
    if index == 1:
        return prefix
    return f"{prefix}{index}"


def _hide_empty_cells(fig: go.Figure, total: int, rows: int, cols: int) -> None:
    filled = total
    total_cells = rows * cols
    if filled == total_cells:
        return
    for idx in range(filled + 1, total_cells + 1):
        xaxis_name = _axis_name("xaxis", idx)
        yaxis_name = _axis_name("yaxis", idx)
        fig.update_layout(
            **{
                xaxis_name: {"visible": False, "showticklabels": False, "matches": None},
                yaxis_name: {"visible": False, "showticklabels": False},
            }
        )


def _add_cell_dividers(fig: go.Figure, rows: int, cols: int) -> None:
    if rows <= 1 and cols <= 1:
        return
    shapes = list(getattr(fig.layout, "shapes", []) or [])
    if cols > 1:
        for idx in range(1, cols):
            pos = idx / cols
            shapes.append(
                {
                    "type": "line",
                    "xref": "paper",
                    "yref": "paper",
                    "x0": pos,
                    "x1": pos,
                    "y0": 0.0,
                    "y1": 1.0,
                    "line": dict(_DIVIDER_LINE_STYLE),
                    "layer": "below",
                }
            )
    if rows > 1:
        for idx in range(1, rows):
            pos = idx / rows
            shapes.append(
                {
                    "type": "line",
                    "xref": "paper",
                    "yref": "paper",
                    "x0": 0.0,
                    "x1": 1.0,
                    "y0": pos,
                    "y1": pos,
                    "line": dict(_DIVIDER_LINE_STYLE),
                    "layer": "below",
                }
            )
    fig.update_layout(shapes=shapes)

def _to_plotly_dict(obj: Any) -> dict[str, Any]:
    if obj is None:
        return {}
    converter = getattr(obj, "to_plotly_json", None)
    if callable(converter):
        return converter()
    if isinstance(obj, dict):
        return dict(obj)
    return {}


def _has_title_annotation(annotations) -> bool:
    if not annotations:
        return False
    for annotation in annotations:
        payload = _to_plotly_dict(annotation)
        if payload.get("name") == TITLE_ANNOTATION_NAME:
            return True
    return False


def _compute_paper_extents(fig: go.Figure) -> tuple[tuple[float, float], tuple[float, float]]:
    for shape in _get_layout_sequence(fig.layout, "shapes"):
        payload = _to_plotly_dict(shape)
        if payload.get("name") != FIGURE_EXTENT_NAME:
            continue
        if not (payload.get("xref", "paper") or "paper").startswith("paper"):
            continue
        if not (payload.get("yref", "paper") or "paper").startswith("paper"):
            continue
        try:
            x0 = float(payload.get("x0", 0.0))
            x1 = float(payload.get("x1", 1.0))
            y0 = float(payload.get("y0", 0.0))
            y1 = float(payload.get("y1", 1.0))
        except (TypeError, ValueError):
            continue
        if x0 > x1:
            x0, x1 = x1, x0
        if y0 > y1:
            y0, y1 = y1, y0
        return (x0, x1), (y0, y1)
    return (0.0, 1.0), (0.0, 1.0)


def _get_layout_sequence(layout, attr: str):
    value = getattr(layout, attr, None)
    if value is None:
        return []
    return list(value)


def _build_linear_transform(
    source: tuple[float, float],
    target: tuple[float, float],
) -> tuple[callable, float]:
    src_start, src_end = source
    tgt_start, tgt_end = target
    if math.isclose(src_start, src_end):
        midpoint = (tgt_start + tgt_end) / 2.0

        def _constant_transform(_value):
            return midpoint

        return _constant_transform, 0.0

    scale = (tgt_end - tgt_start) / (src_end - src_start)

    def _transform(value):
        return tgt_start + (float(value) - src_start) * scale

    return _transform, scale


def _safe_transform(transform, value) -> float:
    try:
        return float(transform(float(value)))
    except Exception:
        return float(transform(0.0))
