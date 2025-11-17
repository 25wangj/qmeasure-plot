"""Plotting helpers for Sweep1D datasets."""
from __future__ import annotations

from collections.abc import Iterable, Sequence

from ._plotly import require_graph_objects
from .core import MetadataError, SweepType, axis_dataset_key
from ._shared import (
    ensure_context,
    extract_axis,
    extract_series,
    get_entry,
    pretty_label,
    resolve_measured_keys,
)
from .styles import apply_figure_size, apply_standard_layout, attach_metadata_annotation


def plot_traces(
    source,
    measured_params: Iterable[str] | None = None,
    *,
    figure=None,
    title: str | None = None,
    overlay_bidirectional: bool = True,
    show_metadata: bool = False,
    size: tuple[int | float, int | float] | list[int | float] | None = None,
) -> object:
    """Plot measured parameters versus the 1D sweep axis."""

    ctx = ensure_context(source, SweepType.SWEEP_1D)
    go = require_graph_objects()
    fig = figure or go.Figure()

    axis = ctx.metadata.axis("set")
    if axis is None:
        raise MetadataError("Sweep1D metadata missing set axis information")

    use_time_axis = bool(ctx.metadata.attributes.get("x_axis_time"))
    axis_key = "time" if use_time_axis else axis_dataset_key(axis)
    if axis_key is None:
        raise MetadataError("Unable to derive dataset key for sweep axis")

    xaxis_label = "Time" if use_time_axis else _axis_label(axis)

    resolved = resolve_measured_keys(ctx, measured_params)
    bidirectional = bool(ctx.metadata.attributes.get("bidirectional"))

    for name in resolved:
        entry = get_entry(ctx.parameter_data, name)
        x = extract_axis(entry, axis_key)
        if x is None:
            raise MetadataError(
                f"Axis '{axis_key}' not present in parameter '{name}' data"
            )
        y = extract_series(entry, name)
        segments = (
            _split_bidirectional_segments(x, y)
            if bidirectional and overlay_bidirectional
            else [(x, y)]
        )
        for idx, (seg_x, seg_y) in enumerate(segments):
            seg_name = _format_segment_label(name, idx, len(segments))
            line_style = {"dash": "dot"} if idx == 1 else None
            trace = go.Scatter(
                x=seg_x,
                y=seg_y,
                mode="lines+markers",
                name=seg_name,
                line=line_style,
            )
            fig.add_trace(trace)

    apply_standard_layout(
        fig,
        title=title or _default_title(axis),
        xaxis_title=xaxis_label,
        yaxis_title="Signal",
        legend_title="Traces",
    )
    apply_figure_size(fig, size=size)
    if show_metadata:
        attach_metadata_annotation(fig, ctx)
    return fig
def _split_bidirectional_segments(x: Sequence, y: Sequence) -> list[tuple[list, list]]:
    x_list = list(x)
    y_list = list(y)
    if len(x_list) != len(y_list):
        raise MetadataError("Axis and signal lengths do not match")

    segments: list[tuple[list, list]] = []
    start = 0
    direction = 0  # 1 for increasing, -1 for decreasing

    for idx in range(1, len(x_list)):
        delta = x_list[idx] - x_list[idx - 1]
        new_direction = direction
        if delta > 0:
            new_direction = 1
        elif delta < 0:
            new_direction = -1
        if direction == 0:
            direction = new_direction
            continue
        if new_direction != 0 and new_direction != direction:
            segments.append((x_list[start:idx], y_list[start:idx]))
            start = max(idx - 1, 0)
            direction = new_direction

    segments.append((x_list[start:], y_list[start:]))
    return [seg for seg in segments if seg[0]]


def _format_segment_label(base: str, idx: int, total: int) -> str:
    if total <= 1:
        return pretty_label(base)
    suffix = "forward" if idx == 0 else "reverse"
    return f"{pretty_label(base)} ({suffix})"


def _axis_label(axis) -> str:
    base = axis.parameter or "Setpoint"
    if axis.instrument:
        return f"{axis.instrument.name} {base}"
    return base


def _default_title(axis) -> str:
    label = _axis_label(axis)
    return f"Sweep of {label}"
