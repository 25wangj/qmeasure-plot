"""Styling + metadata annotation helpers for Plotly figures."""
from __future__ import annotations

from collections.abc import Mapping

from .core import PlotContext

DEFAULT_FONT = {
    "family": "Inter, 'Open Sans', sans-serif",
    "size": 14,
    "color": "#1f2933",
}

BACKGROUND_COLOR = "#ffffff"
GRID_COLOR = "#e5e7eb"


def apply_standard_layout(
    fig,
    *,
    title: str | None = None,
    xaxis_title: str | None = None,
    yaxis_title: str | None = None,
    legend_title: str | None = None,
):
    """Apply a consistent layout theme to *fig*."""

    layout = {
        "font": DEFAULT_FONT,
        "paper_bgcolor": BACKGROUND_COLOR,
        "plot_bgcolor": BACKGROUND_COLOR,
        "margin": {"l": 80, "r": 30, "t": 100, "b": 70},
        "title": {
            "text": title or "",
            "font": {"size": 20, "family": DEFAULT_FONT["family"]},
            "x": 0.02,
            "xanchor": "left",
            "y": 0.97,
            "yanchor": "top",
        },
        "legend": {
            "title": {"text": legend_title or ""},
            "orientation": "h",
            "x": 0.5,
            "xanchor": "center",
            "y": 1.08,
            "yanchor": "bottom",
            "font": {"size": 12},
        },
    }
    if legend_title is None:
        layout["legend"]["title"]["text"] = ""
    fig.update_layout(**layout)

    update_x = getattr(fig, "update_xaxes", None)
    if callable(update_x):
        update_x(
            title_text=xaxis_title,
            title_font={"size": 14},
            tickfont={"size": 12},
            automargin=True,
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
        )
    elif yaxis_title is not None:  # pragma: no cover
        fig.update_layout(yaxis_title=yaxis_title)


def add_subplot_dividers(fig, rows: int, cols: int, *, color: str = "#d1d5db"):
    """Add subtle paper-aligned dividers between subplot cells."""

    shapes = list(getattr(fig.layout, "shapes", []) or [])
    for c in range(1, cols):
        x = c / cols
        shapes.append(
            {
                "type": "line",
                "xref": "paper",
                "yref": "paper",
                "x0": x,
                "x1": x,
                "y0": 0,
                "y1": 1,
                "line": {"color": color, "width": 1, "dash": "dot"},
                "layer": "below",
            }
        )
    for r in range(1, rows):
        y = 1 - r / rows
        shapes.append(
            {
                "type": "line",
                "xref": "paper",
                "yref": "paper",
                "x0": 0,
                "x1": 1,
                "y0": y,
                "y1": y,
                "line": {"color": color, "width": 1, "dash": "dot"},
                "layer": "below",
            }
        )
    fig.update_layout(shapes=shapes)


def apply_figure_size(
    fig,
    *,
    rows: int = 1,
    cols: int = 1,
    size: tuple[int | float, int | float] | list[int | float] | None = None,
):
    """Apply explicit width/height sizing; size applies per subplot cell."""

    if size is None:
        fig.update_layout(autosize=True)
        return

    if len(size) != 2:
        raise ValueError("size must be a (width, height) pair")

    cell_width, cell_height = size
    cols = max(cols, 1)
    rows = max(rows, 1)

    margin = fig.layout.margin or {}
    left = getattr(margin, "l", 80)
    right = getattr(margin, "r", 30)
    top = getattr(margin, "t", 100)
    bottom = getattr(margin, "b", 70)

    total_width = cell_width * cols + left + right
    total_height = cell_height * rows + top + bottom

    fig.update_layout(width=int(total_width), height=int(total_height), autosize=False)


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


def _get_existing_annotations(fig) -> list:
    try:
        current = getattr(fig.layout, "annotations")
    except AttributeError:
        current = None
    if current is None and isinstance(getattr(fig, "layout", None), dict):
        current = fig.layout.get("annotations")
    if current is None:
        return []
    return list(current)
