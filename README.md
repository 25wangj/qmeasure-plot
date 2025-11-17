# qmeasure-plot

Experimental, standalone plotting helpers for [MeasureIt](https://github.com/wangs/MeasureIt) datasets. The initial focus is on parsing the structured sweep metadata stored on each QCoDeS dataset and exposing a clean, reusable API for notebooks or future dashboards.

## Status

This repository currently contains the package skeleton, metadata parser, lightweight dataset adapters, and Plotly helpers for:
- Time-series (Sweep0D)
- 1D sweeps with bidirectional splitting (Sweep1D)
- 2D heatmaps (Sweep2D)
- Simultaneous sweeps rendered as measured-vs-set matrices (SimulSweep)
- Queue utilities to stitch together multiple runs (subplot dashboards + manifest helpers)
- Optional metadata annotations + shared styling theme for consistent figures

Queue/2D queue views and exporters will land in future milestones (see `TODO-qmeasure-plot.md`).

## Local development

```bash
uv pip sync  # or pip install -e .[test]
pytest
```

## Examples

- `examples/notebooks/qmeasure_plot_data_processing.ipynb` recreates the plots from MeasureIt's `data processing.ipynb`, but uses the reusable `qmeasure_plot` helpers (auto dispatch, heatmaps, queue dashboards).
