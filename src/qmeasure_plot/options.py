"""Helpers for interpreting plotting configuration options."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

_MISSING = object()


def resolve_plot_title(config, default: str, index: int = 0) -> tuple[str, bool]:
    entry = _select_entry(config, index)
    if entry is False or entry is None:
        return "", False
    if entry is True or entry is _MISSING:
        value = default or ""
        return value, bool(value)
    if isinstance(entry, str):
        return entry, bool(entry.strip())
    if isinstance(entry, Mapping):
        value = entry.get("title")
        if value is None or value is False:
            return "", False
        if value is True:
            return default, bool(default)
        return str(value), bool(str(value).strip())
    return str(entry), bool(str(entry).strip())


def resolve_axis_titles(
    config: Any,
    defaults: Mapping[str, str],
    *,
    index: int = 0,
) -> dict[str, str | None]:
    entry = _select_entry(config, index)
    if entry is False or entry is None:
        return {axis: None for axis in defaults}
    if entry is True or entry is _MISSING:
        return dict(defaults)
    if isinstance(entry, Mapping):
        resolved: dict[str, str | None] = {}
        for axis, default in defaults.items():
            value = _lookup_axis_value(entry, axis)
            if value is _MISSING or value is True:
                resolved[axis] = default
            elif value is None or value is False:
                resolved[axis] = None
            else:
                resolved[axis] = str(value)
        return resolved
    return dict(defaults)


def resolve_axis_numbers(
    config: Any,
    axes: Sequence[str],
    *,
    index: int = 0,
) -> dict[str, bool]:
    entry = _select_entry(config, index)
    if entry is False or entry is None:
        return {axis: False for axis in axes}
    if entry is True or entry is _MISSING:
        return {axis: True for axis in axes}
    if isinstance(entry, Mapping):
        resolved: dict[str, bool] = {}
        for axis in axes:
            value = _lookup_axis_value(entry, axis)
            if value is _MISSING:
                resolved[axis] = True
            elif value is None or value is False:
                resolved[axis] = False
            else:
                resolved[axis] = bool(value)
        return resolved
    if isinstance(entry, bool):
        return {axis: entry for axis in axes}
    return {axis: bool(entry) for axis in axes}


def resolve_show_legends(config: Any, *, index: int = 0) -> bool:
    entry = _select_entry(config, index)
    if entry is _MISSING or entry is None:
        return True
    if isinstance(entry, bool):
        return entry
    return bool(entry)


def _lookup_axis_value(mapping: Mapping[str, Any], axis: str):
    target = _normalize_axis_key(axis)
    for key, value in mapping.items():
        if _normalize_axis_key(key) == target:
            return value
    return _MISSING


def _normalize_axis_key(value: str) -> str:
    value = value.lower().replace("-", "_")
    if value.startswith("x"):
        return "x"
    if value.startswith("y"):
        return "y"
    if value.startswith("z"):
        return "z"
    return value


def _select_entry(config: Any, index: int) -> Any:
    if _is_sequence(config):
        if index < len(config):
            return config[index]
        return True
    return config


def _is_sequence(value: Any) -> bool:
    return isinstance(value, Sequence) and not isinstance(value, (str, bytes, Mapping))
