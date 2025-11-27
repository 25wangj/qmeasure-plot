"""Styling + metadata annotation helpers for Plotly figures."""
from __future__ import annotations

import math
from collections.abc import Mapping
from plotly import graph_objects as go
from .core import PlotContext

DEFAULT_FONT = {
    "family": "Computer Modern",
    "size": 14,
    "color": "#1f2933",
}

DEFAULT_FIG_HEIGHT = 360.0
DEFAULT_FIG_WIDTH = 480.0
_TITLE_TOP_PADDING = 10.0
_LEGEND_COLUMNS = 2
_LEGEND_ROW_HEIGHT = 24.0
_LEGEND_BOTTOM_PADDING = 5.0

BACKGROUND_COLOR = "#ffffff"
GRID_COLOR = "#e5e7eb"
_PLOT_BORDER_COLOR = "#d1d5db"
_TICK_COLOR = "#94a3b8"
TITLE_ANNOTATION_NAME = "__plot_title__"
COLORBAR_LABEL_NAME = "__colorbar_label__"
FIGURE_EXTENT_NAME = "__figure_extent__"


def apply_standard_layout(
    fig,
    *,
    title: str | None = None,
    xaxis_title: str | None = None,
    yaxis_title: str | None = None,
    legend_title: str | None = None,
    show_axis_titles: bool = True,
    show_axis_numbers: bool = True,
    show_plot_title: bool = True,
    xaxis_numbers: bool = True,
    yaxis_numbers: bool = True,
    show_legend: bool = True,
):
    """Apply a consistent layout theme to *fig*."""

    title_text = (title or "") if show_plot_title else ""
    layout = {
        "font": DEFAULT_FONT,
        "paper_bgcolor": BACKGROUND_COLOR,
        "plot_bgcolor": BACKGROUND_COLOR,
        "margin": {"l": 0, "r": 0, "t": 0, "b": 0},
        "title": {
            "text": title_text,
            "font": {"size": 20, "family": DEFAULT_FONT["family"], "color": "rgba(0,0,0,1)"},
            "x": 0.5,
            "xanchor": "center",
            "y": 1.0 - _TITLE_TOP_PADDING / fig.layout.height,
            "yanchor": "top",
        }
    }
    fig.update_layout(**layout, showlegend=show_legend)
    #if title_text:
    #    _apply_title_annotation(fig, title_text)
    #else:
    #    _remove_title_annotation(fig)

    update_x = getattr(fig, "update_xaxes", None)
    if callable(update_x):
        update_x(
            title_text=xaxis_title,
            title_font={"size": 14},
            tickfont={"size": 12},
            automargin=True,
            ticks="outside" if xaxis_numbers else "",
            ticklen=4 if xaxis_numbers else 0,
            tickcolor=_TICK_COLOR,
            showline=True,
            mirror=True,
            linecolor=_PLOT_BORDER_COLOR,
            linewidth=1,
            title_standoff=8,
            showticklabels=xaxis_numbers,
        )
    elif xaxis_title is not None:  # pragma: no cover - compatibility fallback
        fig.update_layout(xaxis_title=xaxis_title)

    update_y = getattr(fig, "update_yaxes", None)
    if callable(update_y):
        update_y(
            title_text=yaxis_title,
            title_font={"size": 14},
            tickfont={"size": 12},
            automargin=True,
            ticks="outside" if yaxis_numbers else "",
            ticklen=4 if yaxis_numbers else 0,
            tickcolor=_TICK_COLOR,
            showline=True,
            mirror=True,
            linecolor=_PLOT_BORDER_COLOR,
            linewidth=1,
            title_standoff=8,
            showticklabels=yaxis_numbers,
        )
    elif yaxis_title is not None:  # pragma: no cover
        fig.update_layout(yaxis_title=yaxis_title)

def apply_figure_size(fig, size):
    fig.update_layout(width=size[0], height=size[1], autosize=False)
    update_legend_layout(fig)

def attach_metadata_annotation(fig, ctx: PlotContext, *, location: str = "top right"):
    """Add a corner annotation summarizing the sweep metadata."""

    text = format_metadata_text(ctx)
    anchor = _annotation_anchor(location)
    annotations = _get_existing_annotations(fig)
    annotations.append(
        {
            "text": text,
            "showarrow": False,
            "x": anchor["x"],
            "y": anchor["y"],
            "xref": "paper",
            "yref": "paper",
            "xanchor": anchor["xanchor"],
            "yanchor": anchor["yanchor"],
            "align": "left",
            "bgcolor": "rgba(255,255,255,0.8)",
            "bordercolor": "#cbd5f5",
            "borderwidth": 1,
            "font": {"size": 12},
        }
    )
    fig.update_layout(annotations=annotations)


def format_metadata_text(ctx: PlotContext) -> str:
    """Return HTML text describing the dataset and sweep metadata."""

    sweep = ctx.metadata.sweep_type.value
    run_id = getattr(ctx.dataset, "run_id", None)
    lines = []
    header = sweep
    if run_id is not None:
        header = f"Run {run_id} • {sweep}"
    lines.append(f"<b>{header}</b>")

    attrs = ctx.metadata.attributes
    if attrs:
        delay = attrs.get("inter_delay")
        if delay is not None:
            lines.append(f"Δt: {delay}")
        if attrs.get("bidirectional"):
            lines.append("Bidirectional")
        if attrs.get("continual"):
            lines.append("Continual")
    follow_count = len(ctx.metadata.follow_params)
    lines.append(f"Follow params: {follow_count}")

    return "<br>".join(lines)


def _annotation_anchor(location: str) -> Mapping[str, float | str]:
    mapping = {
        "top left": {"x": 0.01, "y": 0.99, "xanchor": "left", "yanchor": "top"},
        "top right": {"x": 0.99, "y": 0.99, "xanchor": "right", "yanchor": "top"},
        "bottom left": {"x": 0.01, "y": 0.01, "xanchor": "left", "yanchor": "bottom"},
        "bottom right": {
            "x": 0.99,
            "y": 0.01,
            "xanchor": "right",
            "yanchor": "bottom",
        },
    }
    return mapping.get(location.lower(), mapping["top right"])


def _get_existing_annotations(fig) -> list[dict]:
    try:
        current = getattr(fig.layout, "annotations")
    except AttributeError:
        current = None
    if current is None and isinstance(getattr(fig, "layout", None), dict):
        current = fig.layout.get("annotations")
    if current is None:
        return []
    annotations: list[dict] = []
    for entry in current:
        if hasattr(entry, "to_plotly_json"):
            annotations.append(entry.to_plotly_json())
        elif isinstance(entry, dict):
            annotations.append(dict(entry))
    return annotations


def _apply_title_annotation(fig, text: str) -> None:
    annotations = [
        ann
        for ann in _get_existing_annotations(fig)
        if ann.get("name") != TITLE_ANNOTATION_NAME
    ]
    if text:
        annotations.append(
            {
                "text": text,
                "showarrow": False,
                "xref": "paper",
                "yref": "paper",
                "x": 0.5,
                "y": 1.0,
                "xanchor": "center",
                "yanchor": "bottom",
                "yshift": TITLE_GAP_PX,
                "font": {"size": 20, "family": DEFAULT_FONT["family"], "color": DEFAULT_FONT["color"]},
                "name": TITLE_ANNOTATION_NAME,
            }
        )
    fig.update_layout(annotations=annotations)


def _remove_title_annotation(fig) -> None:
    annotations = [
        ann
        for ann in _get_existing_annotations(fig)
        if ann.get("name") != TITLE_ANNOTATION_NAME
    ]
    fig.update_layout(annotations=annotations)


def update_legend_layout(
    fig,
    *,
    num_columns: int = 1,
) -> None:
    layout = getattr(fig, "layout", None)
    if layout is None:
        fig._legend_padding = 0.0
        return
    showlegend_value = getattr(layout, "showlegend", None)
    if showlegend_value is False:
        fig._legend_padding = 0.0
        return
    legend = getattr(layout, "legend", None)
    traces = [
        trace
        for trace in getattr(fig, "data", []) or []
        if getattr(trace, "showlegend", True)
    ]
    if not traces or legend is None:
        fig._legend_padding = 0.0
        return
    figure_width = float(getattr(layout, "width", None) or DEFAULT_FIG_WIDTH)
    figure_height = float(getattr(layout, "height", None) or DEFAULT_FIG_HEIGHT)
    max_columns = math.floor(_LEGEND_COLUMNS * num_columns)
    rows = math.ceil(len(traces) / max_columns)
    base_config = (
        legend.to_plotly_json() if hasattr(legend, "to_plotly_json") else dict(legend)
    )
    legend_configs: dict[str, dict] = {}
    legend_names: list[str] = []
    for i in range(len(traces)):
        row = i // max_columns
        col = i - row * max_columns
        name = f"legend{i+1}"
        legend_names.append(name)
        traces[i].legend = name
        legend_configs[name] = {
            "orientation": "h",
            "xanchor": "left",
            "x": 0.5 * (1 - min(max_columns, len(traces)) / max_columns) + col / max_columns,
            "yanchor": "bottom",
            "y": 1.0 + (rows - row - 1) * (_LEGEND_ROW_HEIGHT / figure_height) + _LEGEND_BOTTOM_PADDING / figure_height,
            "entrywidth": 1 / max_columns,
            "entrywidthmode": "fraction",
            "bgcolor": base_config.get("bgcolor", "rgba(0,0,0,0)"),
            "font": base_config.get("font") or {"size": 12},
        }
    fig.update_layout(**legend_configs)
    _clear_unused_legends(fig, keep=len(legend_names))
    fig._legend_padding = _LEGEND_BOTTOM_PADDING + rows * _LEGEND_ROW_HEIGHT


def _clear_unused_legends(fig, *, keep: int) -> None:
    removal: dict[str, None] = {}
    idx = keep + 1
    while True:
        name = "legend" if idx == 1 else f"legend{idx}"
        if not hasattr(fig.layout, name):
            break
        removal[name] = None
        idx += 1
    if removal:
        fig.update_layout(**removal)

def set_figure_extent(
    fig,
    *,
    x0: float = 0.0,
    x1: float = 1.0,
    y0: float = 0.0,
    y1: float = 1.0,
    pad_left: float = 0.0,
    pad_right: float = 0.0,
    pad_bottom: float = 0.0,
    pad_top: float = 0.0,
) -> None:
    """Record an approximate paper-space bounding box for *fig*."""

    shapes = []
    current = getattr(fig.layout, "shapes", None)
    if current:
        for entry in current:
            payload = entry.to_plotly_json() if hasattr(entry, "to_plotly_json") else dict(entry)
            if payload.get("name") == FIGURE_EXTENT_NAME:
                continue
            shapes.append(payload)
    width = getattr(fig.layout, "width", DEFAULT_FIG_WIDTH)
    height = getattr(fig.layout, "height", DEFAULT_FIG_HEIGHT)

    xdenom = width - pad_left - pad_right
    ydenom = height - pad_bottom - pad_top
    adjusted_x0 = (x0 - pad_left/xdenom) if xdenom > 0 else x0
    adjusted_x1 = (x1 + pad_right/xdenom) if xdenom > 0 else x1
    adjusted_y0 = (y0 - pad_bottom/ydenom) if ydenom > 0 else y0
    adjusted_y1 = (y1 + pad_top/ydenom) if ydenom > 0 else y1

    extent = {
        "type": "rect",
        "xref": "paper",
        "yref": "paper",
        "x0": adjusted_x0,
        "x1": adjusted_x1,
        "y0": adjusted_y0,
        "y1": adjusted_y1,
        "line": {"width": 1, "color": "rgba(0,0,0,0)"},
        "fillcolor": "rgba(0,0,0,0)",
        "name": FIGURE_EXTENT_NAME,
    }
    shapes.append(extent)
    fig.update_layout(
        shapes=shapes,
        margin={"l":pad_left, "r":pad_right, "b":pad_bottom, "t":pad_top},
    )
    usable = max(float(width) - pad_left - pad_right, 1.0)
    update_legend_layout(fig)
    
def bottom_padding(x_title: bool, x_numbers: bool) -> float:
    if x_numbers and x_title:
        return 60.0
    if x_numbers or x_title:
        return 30.0
    return 15.0

def left_padding(y_title: bool, y_numbers: bool) -> float:
    if y_numbers and y_title:
        return 60.0
    if y_numbers or y_title:
        return 30.0
    return 15.0

def top_padding(show_title: bool) -> float:
    return 45.0 if show_title else 15.0


def right_padding(colorbar_title: bool = False, colorbar_numbers: bool = False) -> float:
    if colorbar_title and colorbar_numbers:
        return 50.0
    if colorbar_title or colorbar_numbers:
        return 45.0
    return 15.0
