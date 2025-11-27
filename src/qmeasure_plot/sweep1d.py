"""Plotting helpers for Sweep1D datasets."""
from __future__ import annotations

from collections.abc import Iterable, Sequence

from plotly import graph_objects as go
from .core import MetadataError, SweepType, axis_dataset_key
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


def plot_traces(
    source,
    measured_params: Iterable[str] | None = None,
    *,
    figure=None,
    title: str | None = None,
    overlay_bidirectional: bool = True,
    show_metadata: bool = False,
    size: Sequence[int | float] = (DEFAULT_FIG_WIDTH, DEFAULT_FIG_HEIGHT),
    axis_titles: bool | dict | list | None = True,
    axis_numbers: bool | dict | list | None = True,
    plot_titles: bool | list | None = True,
    show_legends: bool | Sequence[bool] | None = True,
    start_index: int = 0,
) -> list[object]:
    """Plot measured parameters versus the 1D sweep axis."""

    ctx = ensure_context(source, SweepType.SWEEP_1D)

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
    if figure is not None and len(resolved) != 1:
        raise ValueError("figure can only be supplied when plotting a single parameter")
    figures: list[object] = []
    for fig_idx, name in enumerate(resolved):
        fig = figure if figures == [] and figure is not None else go.Figure()

        defaults = {"x": xaxis_label, "y": "Signal"}
        axes = tuple(defaults.keys())
        figure_index = start_index + fig_idx
        axis_title_map = resolve_axis_titles(axis_titles, defaults, index=figure_index)
        axis_numbers_map = resolve_axis_numbers(axis_numbers, axes, index=figure_index)
        show_legend = resolve_show_legends(show_legends, index=figure_index)
        default_title = title or f"{pretty_label(name)} vs {xaxis_label}"
        fig_title, show_plot_title = resolve_plot_title(plot_titles, default_title, figure_index)
        show_axis_titles = any(axis_title_map.values())
        show_axis_numbers = any(axis_numbers_map.values())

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
        for seg_idx, (seg_x, seg_y) in enumerate(segments):
            seg_name = _format_segment_label(name, seg_idx, len(segments))
            line_style = {"dash": "dot"} if seg_idx == 1 else None
            trace = go.Scatter(
                x=seg_x,
                y=seg_y,
                mode="lines+markers",
                name=seg_name,
                showlegend = show_legend,
                line=line_style,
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
            pad_right = right_padding()
        )
        figures.append(fig)
    return figures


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
