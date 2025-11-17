"""Internal helpers for lazy importing Plotly."""
from __future__ import annotations


def require_graph_objects():
    """Return :mod:`plotly.graph_objects`, raising a helpful error if missing."""

    try:
        import plotly.graph_objects as go
    except ImportError as exc:  # pragma: no cover - import guard
        raise RuntimeError(
            "Plotly is not installed. Install qmeasure-plot[plotly] to enable plotting."
        ) from exc
    return go


def require_make_subplots():
    """Return :func:`plotly.subplots.make_subplots` with a clear error if missing."""

    try:
        from plotly.subplots import make_subplots
    except ImportError as exc:  # pragma: no cover - import guard
        raise RuntimeError(
            "Plotly is not installed. Install qmeasure-plot[plotly] to enable plotting."
        ) from exc
    return make_subplots
