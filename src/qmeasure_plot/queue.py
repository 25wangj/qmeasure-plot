"""Queue visualization helpers."""
from __future__ import annotations

from dataclasses import dataclass
from math import ceil
from pathlib import Path
from typing import Any, Iterable, Mapping

from ._plotly import require_make_subplots
from .auto import auto_plot
from .core import PlotContext, PlotDataset, as_plot_context
from .styles import add_subplot_dividers, apply_figure_size, apply_standard_layout


@dataclass(frozen=True)
class QueueRun:
    """Descriptor for a dataset that is part of a queue sequence."""

    index: int
    label: str
    context: PlotContext
    run_id: int | None = None


def collect_runs(queue_items: Iterable[Any], loader=None) -> list[QueueRun]:
    """Normalize arbitrary queue inputs into :class:`QueueRun` objects."""

    runs: list[QueueRun] = []
    for idx, item in enumerate(queue_items):
        if isinstance(item, QueueRun):
            runs.append(item)
            continue
        ctx, label, run_id = _resolve_item(item, loader, idx)
        runs.append(QueueRun(index=idx, label=label, context=ctx, run_id=run_id))
    if not runs:
        raise ValueError("queue_items is empty; provide at least one dataset")
    return runs


def plot_queue_sequence(
    queue_items: Iterable[Any],
    *,
    columns: int = 2,
    title: str | None = None,
    auto_kwargs: Mapping[str, Any] | None = None,
    size: tuple[int | float, int | float] | list[int | float] | None = None,
    loader=None,
) -> object:
    """Render a grid of auto-plots for each dataset in *queue_items*."""

    runs = collect_runs(queue_items, loader=loader)
    auto_kwargs = dict(auto_kwargs or {})
    cells: list[dict[str, Any]] = []
    for run in runs:
        child_fig = auto_plot(run.context, **auto_kwargs)
        cells.extend(_decompose_child_figure(child_fig, run))

    if not cells:
        raise ValueError("No plots generated for queue sequence")

    columns = max(columns, 1)
    rows = ceil(len(cells) / columns)
    make_subplots = require_make_subplots()
    subplot_titles = [cell["title"] for cell in cells]
    total_cells = rows * columns
    if len(subplot_titles) < total_cells:
        subplot_titles.extend([""] * (total_cells - len(subplot_titles)))
    fig = make_subplots(
        rows=rows,
        cols=columns,
        subplot_titles=subplot_titles,
        horizontal_spacing=0.08,
        vertical_spacing=0.1,
    )

    for idx, cell in enumerate(cells):
        row = idx // columns + 1
        col = idx % columns + 1
        for trace in cell["traces"]:
            fig.add_trace(trace, row=row, col=col)
        fig.update_xaxes(title_text=cell["x_title"], row=row, col=col)
        fig.update_yaxes(title_text=cell["y_title"], row=row, col=col)

    apply_standard_layout(fig, title=title or "Queue sequence")
    add_subplot_dividers(fig, rows, columns)
    apply_figure_size(fig, rows=rows, cols=columns, size=size)
    return fig


def load_queue_manifest(source: str | Path | Mapping[str, Any]) -> list[Mapping[str, Any]]:
    """Load a manifest describing queue datasets.

    The manifest format is flexible: provide either a mapping directly or a JSON
    file path/JSON string containing a top-level ``runs`` or ``queue_runs`` list.
    Each entry should include at least one of ``run_id`` or ``path`` and can
    optionally supply ``label``.
    """

    manifest = _coerce_manifest_dict(source)
    entries = (
        manifest.get("runs")
        or manifest.get("queue_runs")
        or manifest.get("queue")
    )
    if not isinstance(entries, list) or not entries:
        raise ValueError("Manifest must define a non-empty 'runs' list")
    normalized: list[Mapping[str, Any]] = []
    for entry in entries:
        if not isinstance(entry, Mapping):
            raise TypeError("Manifest entries must be mappings")
        normalized.append(entry)
    return normalized


def _resolve_item(item: Any, loader, idx: int) -> tuple[PlotContext, str, int | None]:
    label = None
    run_id_override: int | None = None

    if isinstance(item, Mapping):
        label = item.get("label")
        if "context" in item:
            ctx = as_plot_context(item["context"])
        elif "dataset" in item:
            ctx = as_plot_context(item["dataset"])
        elif "run_id" in item:
            run_id_override = int(item["run_id"])
            ctx = PlotDataset.from_run_id(run_id_override, loader=loader).to_context()
        elif "path" in item or "dataset_path" in item:
            path = item.get("path") or item.get("dataset_path")
            ctx = PlotDataset.from_path(path).to_context()
        else:
            raise TypeError("Mapping queue item must include dataset/context reference")
    elif isinstance(item, (str, Path)):
        ctx = PlotDataset.from_path(item).to_context()
    elif isinstance(item, int):
        run_id_override = item
        ctx = PlotDataset.from_run_id(item, loader=loader).to_context()
    else:
        ctx = as_plot_context(item)

    label = label or _default_label(ctx, idx)
    run_id = run_id_override or getattr(ctx.dataset, "run_id", None)
    return ctx, label, run_id


def _default_label(ctx: PlotContext, idx: int) -> str:
    sweep = ctx.metadata.sweep_type.value
    run_id = getattr(ctx.dataset, "run_id", None)
    if run_id is not None:
        return f"Run {run_id} ({sweep})"
    return f"Dataset {idx + 1} ({sweep})"


def _extract_axis_title(layout: Mapping[str, Any], axis: str) -> str | None:
    key = f"{axis}axis"
    axis_payload = layout.get(key)
    if isinstance(axis_payload, Mapping):
        title = axis_payload.get("title")
        if isinstance(title, Mapping):
            return title.get("text")
        if isinstance(title, str):
            return title
    fallback = layout.get(f"{key}_title") or layout.get(f"{key}_title_text")
    return fallback


def _decompose_child_figure(fig, run: QueueRun) -> list[dict[str, Any]]:
    payload = fig.to_plotly_json()
    layout = payload.get("layout", {})
    traces = payload.get("data", [])
    x_domains = _collect_axis_domains(layout, "xaxis")
    y_domains = _collect_axis_domains(layout, "yaxis")
    x_order = _ordered_domains(list(x_domains.values()))
    y_order = _ordered_domains(list(y_domains.values()), reverse=True)
    x_titles = _axis_titles(layout, "xaxis")
    y_titles = _axis_titles(layout, "yaxis")
    x_layouts = _axis_layouts(layout, "xaxis")
    y_layouts = _axis_layouts(layout, "yaxis")

    cells: dict[tuple[int, int], dict[str, Any]] = {}

    for trace in traces:
        canon_x = _canonical_axis_name(trace.get("xaxis", "x"))
        canon_y = _canonical_axis_name(trace.get("yaxis", "y"))
        domain_x = x_domains.get(canon_x, (0.0, 1.0))
        domain_y = y_domains.get(canon_y, (0.0, 1.0))
        col = _domain_index(domain_x, x_order)
        row = _domain_index(domain_y, y_order)
        key = (row, col)
        if key not in cells:
            suffix = "" if not cells else f" ({len(cells) + 1})"
            cells[key] = {
                "traces": [],
                "x_title": x_titles.get(canon_x),
                "y_title": y_titles.get(canon_y),
                "title": f"{run.label}{suffix}",
                "orig_x_domain": domain_x,
                "orig_y_domain": domain_y,
                "x_layout": x_layouts.get(canon_x, {}),
                "y_layout": y_layouts.get(canon_y, {}),
            }
        cell = cells[key]
        trace_copy = dict(trace, showlegend=False)
        trace_copy.pop("xaxis", None)
        trace_copy.pop("yaxis", None)
        cell["traces"].append(trace_copy)

    if not cells:
        return [
            {
                "traces": [],
                "x_title": None,
                "y_title": None,
                "title": run.label,
            }
        ]

    ordered_cells: list[dict[str, Any]] = []
    for row in sorted({rc[0] for rc in cells.keys()}):
        for col in sorted({rc[1] for rc in cells.keys() if rc[0] == row}):
            ordered_cells.append(cells[(row, col)])
    return ordered_cells


def _collect_axis_domains(layout: Mapping[str, Any], prefix: str) -> dict[str, tuple]:
    domains = {}
    for key, value in layout.items():
        if key.startswith(prefix):
            domain = value.get("domain")
            if isinstance(domain, (list, tuple)):
                domains[key] = tuple(domain)
    if not domains:
        domains[f"{prefix}"] = (0.0, 1.0)
    return domains


def _ordered_domains(domains: list[tuple], reverse: bool = False) -> list[tuple]:
    ordered: list[tuple] = []
    for domain in sorted(domains, key=lambda d: d[0], reverse=reverse):
        if not any(_domains_close(domain, existing) for existing in ordered):
            ordered.append(domain)
    if not ordered:
        ordered = [(0.0, 1.0)]
    return ordered


def _domains_close(a: tuple, b: tuple, tol: float = 1e-6) -> bool:
    return abs(a[0] - b[0]) < tol and abs(a[1] - b[1]) < tol


def _domain_index(domain: tuple, ordered: list[tuple]) -> int:
    for idx, existing in enumerate(ordered, start=1):
        if _domains_close(domain, existing):
            return idx
    return 1


def _axis_titles(layout: Mapping[str, Any], prefix: str) -> dict[str, str | None]:
    titles = {}
    for key, value in layout.items():
        if key.startswith(prefix):
            raw_title = value.get("title")
            if isinstance(raw_title, Mapping):
                titles[key] = raw_title.get("text")
            elif isinstance(raw_title, str):
                titles[key] = raw_title
            else:
                titles[key] = None
    return titles


def _axis_layouts(layout: Mapping[str, Any], prefix: str) -> dict[str, dict]:
    layouts = {}
    allowed = {
        "type",
        "autorange",
        "range",
        "tickmode",
        "tickvals",
        "ticktext",
        "tickfont",
        "tickangle",
        "tickformat",
        "showgrid",
        "gridcolor",
        "gridwidth",
        "zeroline",
        "zerolinecolor",
        "zerolinewidth",
        "showline",
        "linecolor",
        "linewidth",
        "mirror",
        "constrain",
        "constraintoward",
        "scaleanchor",
        "scaleratio",
        "tickprefix",
        "ticksuffix",
        "matches",
    }
    for key, value in layout.items():
        if key.startswith(prefix):
            filtered = {
                k: v for k, v in value.items() if k in allowed
            }
            layouts[key] = filtered
    return layouts


def _canonical_axis_name(axis_ref: str) -> str:
    if not axis_ref or axis_ref == "x":
        return "xaxis"
    if axis_ref == "y":
        return "yaxis"
    if axis_ref.startswith("x"):
        return f"xaxis{axis_ref[1:]}"
    if axis_ref.startswith("y"):
        return f"yaxis{axis_ref[1:]}"
    return axis_ref


def _subplot_titles(layout: Mapping[str, Any]) -> dict[tuple[int, int], str]:
    return {}


def _remap_colorbar(cb, old_x, old_y, new_x, new_y):
    cb = dict(cb)
    if cb.get("x") is not None and old_x:
        offset = cb["x"] - old_x[1]
        cb["x"] = new_x[1] + offset
    else:
        cb["x"] = new_x[1] + 0.02
    if cb.get("y") is not None and old_y:
        offset_y = cb["y"] - (old_y[0] + (old_y[1] - old_y[0]) / 2)
        cb["y"] = new_y[0] + (new_y[1] - new_y[0]) / 2 + offset_y
    else:
        cb["y"] = new_y[0] + (new_y[1] - new_y[0]) / 2
    if cb.get("len") is not None and old_y:
        scale = (new_y[1] - new_y[0]) / (old_y[1] - old_y[0] or 1)
        cb["len"] = cb["len"] * scale
    cb.setdefault("thickness", 12)
    cb.setdefault("outlinewidth", 0)
    return cb


def _coerce_manifest_dict(source: str | Path | Mapping[str, Any]) -> Mapping[str, Any]:
    if isinstance(source, Mapping):
        return source
    if isinstance(source, Path):
        return _read_manifest_path(source)
    try:
        path = Path(source)
        if path.exists():
            return _read_manifest_path(path)
    except OSError:
        pass
    import json

    try:
        return json.loads(str(source))
    except json.JSONDecodeError as exc:
        raise ValueError("Manifest source must be a path, mapping, or JSON string") from exc


def _read_manifest_path(path: Path) -> Mapping[str, Any]:
    import json

    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError as exc:
        raise ValueError(f"Failed to parse manifest at {path}") from exc
