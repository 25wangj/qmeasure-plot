"""Common helpers for sweep plotting modules."""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence

from .core import MetadataError, PlotContext, SweepType, as_plot_context
from .utils import find_matching_key, normalize_param_key


def ensure_context(source, expected: SweepType) -> PlotContext:
    ctx = as_plot_context(source)
    if ctx.metadata.sweep_type is not expected:
        raise MetadataError(
            f"Expected dataset with sweep type {expected.value}, "
            f"received {ctx.metadata.sweep_type.value}"
        )
    return ctx


def resolve_measured_keys(
    ctx: PlotContext,
    measured_params: Iterable[str] | None,
    *,
    drop_time: bool = True,
) -> list[str]:
    data = ctx.parameter_data
    if measured_params is None:
        keys: list[str] = []
        for follow in ctx.metadata.follow_params:
            match = find_matching_key(data, normalize_param_key(follow.qualified_name))
            if match:
                if drop_time and "time" in match.lower():
                    continue
                keys.append(match)
        if not keys:
            for key in data.keys():
                name = str(key)
                if drop_time and "time" in name.lower():
                    continue
                keys.append(name)
        if not keys:
            raise MetadataError("Dataset does not expose any measured parameters")
        return keys

    resolved: list[str] = []
    for name in measured_params:
        match = find_matching_key(data, name)
        if not match:
            raise MetadataError(f"Parameter '{name}' not present in dataset")
        resolved.append(match)
    return resolved


def get_entry(
    data: Mapping[str, Mapping[str, Sequence]],
    key: str,
) -> Mapping[str, Sequence]:
    entry = data.get(key)
    if entry is None:
        actual = find_matching_key(data, key)
        if actual is None:
            raise MetadataError(f"Parameter '{key}' missing from dataset")
        entry = data[actual]
    if not isinstance(entry, Mapping):
        raise MetadataError("Parameter entry must be a mapping")
    return entry


def extract_axis(entry: Mapping[str, Sequence], key: str | None) -> list | None:
    if key is None:
        return None
    axis_key = find_matching_key(entry, key)
    if axis_key is None:
        return None
    return list(entry[axis_key])


def extract_series(entry: Mapping[str, Sequence], key: str) -> list:
    series_key = find_matching_key(entry, key)
    if series_key is None:
        raise MetadataError(f"Series '{key}' missing inside parameter entry")
    return list(entry[series_key])


def pretty_label(key: str) -> str:
    return normalize_param_key(key).replace("_", " ")
