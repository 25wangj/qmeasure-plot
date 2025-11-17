"""Utility helpers shared across qmeasure_plot modules."""
from __future__ import annotations

from collections.abc import Mapping
import json
from typing import Any


def coerce_metadata_dict(payload: Any) -> dict[str, Any]:
    """Return a JSON-compatible dict from strings or mapping inputs."""
    if payload is None:
        raise ValueError("Missing MeasureIt metadata payload")
    if isinstance(payload, Mapping):
        return dict(payload)
    if isinstance(payload, (bytes, bytearray)):
        payload = payload.decode()
    if isinstance(payload, str):
        try:
            return json.loads(payload)
        except json.JSONDecodeError as exc:
            raise ValueError("MeasureIt metadata is not valid JSON") from exc
    raise TypeError(
        "Unsupported MeasureIt metadata payload. Expected mapping or JSON string."
    )


def normalize_param_key(value: str | None) -> str:
    """Return a stable dataset key for metadata-qualified parameter names."""

    if not value:
        return ""
    normalized = str(value).replace(".", "_").replace(" ", "_")
    return normalized


def find_matching_key(container: Mapping[str, Any], desired: str) -> str | None:
    """Return the actual key from *container* matching *desired* after normalization."""

    target = normalize_param_key(desired).lower()
    for key in container.keys():
        candidate = normalize_param_key(str(key)).lower()
        if candidate == target:
            return key
    return None
