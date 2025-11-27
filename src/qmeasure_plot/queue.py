"""Queue dataset helpers (collection + manifest utilities)."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping

from .core import PlotContext, PlotDataset, as_plot_context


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
