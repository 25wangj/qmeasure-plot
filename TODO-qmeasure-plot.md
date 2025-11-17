# qmeasure-plot Roadmap

## 0. Objectives
- [ ] Ship a standalone `qmeasure-plot` package (separate from `measureit`) that turns `measureit` datasets into publication-quality Plotly figures with minimal boilerplate.
- [ ] Support every sweep style we generate today: `Sweep0D`, `Sweep1D`, `Sweep2D`, `SimulSweep`, and queue-driven runs (sequential sweeps + database hop actions).
- [ ] Replace the ad-hoc `examples/content/data processing.ipynb` workflow by turning its logic into reusable, well-tested modules driven by sweep metadata.
- [ ] Keep the API ergonomic enough for notebooks (`qmeasure_plot.x.y(...)`), but cleanly separated so future CLI/GUI visualizers can reuse the same primitives.

## 1. Current Assets & Gaps
- Notebook demonstrates how to:
  - Load datasets via QCoDeS, inspect `dataset.metadata["measureit"]`, and manually build Matplotlib figures (to be replaced by Plotly-based helpers). 
  - Handle 0D (time series), 1D (single set-parameter), SimulSweep (multiple independent parameters vs time), and 2D (heatmap) plots with one-off scripts.
  - Access metadata helpers (`measureit.visualization.helper.print_metadata`), but there is no higher-level plotting API.
- Metadata is already injected in `RunnerThread` via each sweep’s `export_json` implementation; queue wraps the metadata provider and adds `attributes["launched_by"] = "SweepQueue"`.
- No code currently transforms metadata into plot-ready descriptors, meaning every notebook/result is bespoke.

## 2. Metadata Reference (what we will parse)
- **Common base (`BaseSweep.export_json`)**
  - `class` / `module`
  - `attributes`: `inter_delay`, `save_data`, `plot_data`, `plot_bin`, plus subclass extras.
  - `follow_params`: map `instrument.parameter` → `(instrument_name, instrument_module, instrument_class)`
- **Sweep0D**
  - `set_param`: `None`
  - `attributes.max_time`
- **Sweep1D**
  - `set_param`: instrument metadata + `start`, `stop`, `step`
  - `attributes`: `bidirectional`, `continual`, `x_axis_time`
  - Follow params exclude the driving parameter.
- **Sweep2D**
  - `inner_sweep` + `outer_sweep`: each carries instrument info + `start/stop/step` + `param_key`
  - `attributes.outer_delay`
  - Follow params exclude both sweep axes.
- **SimulSweep**
  - `set_params`: dict keyed by `instrument.parameter`, each with instrument info + `start/stop/step`
  - `attributes`: `bidirectional`, `continual`
  - Follow params exclude all simultaneously driven parameters.
- **Queue metadata augmentation**
  - Additional `attributes["launched_by"] = "SweepQueue"` injected around the inner sweep metadata.
  - Database entries have their own JSON (`DatabaseEntry.export_json`) but no datasets; sweeps produce normal MeasureIt metadata with the added flag.

## 3. Proposed Package Layout (`src/qmeasure_plot`)
```
qmeasure_plot/
  __init__.py          # expose high-level API: load, dispatch, shortcuts
  core.py              # Dataset adapters, metadata parsing, PlotContext dataclass
  utils.py             # shared helpers (unit formatting, axis labeling, color maps)
  sweep0d.py           # time-series plotting primitives
  sweep1d.py           # 1D sweep plotting (single + bidirectional)
  sweep2d.py           # 2D heatmaps / contour helpers
  simul.py             # multi-parameter simultaneous sweeps
  queue.py             # orchestrate sequences, combine multiple runs
  styles.py            # centralize Plotly themes, color scales, hover templates
  exporters.py         # optional saving to PNG/SVG/HTML (future)
```
- Add `qmeasure_plot/__init__.py` re-exporting endpoints so users can call `from qmeasure_plot import sweep, queue` or `qmeasure_plot.auto_plot(dataset)`.
- Maintain a thin compatibility layer (optional) so existing `measureit` workflows can `import qmeasure_plot` without coupling the codebases.

## 4. Core Architecture
1. **Dataset Intake**
   - `PlotDataset` wrapper that accepts a `qcodes.dataset.data_set.DataSet` or run ID and resolves to a dataset with metadata + parameter data (lazy loaded).
   - Provide factory `from_run_id`, `from_path`, or pass dataset directly.
2. **Metadata Parser**
   - Parse `dataset.metadata["measureit"]` (JSON string) into a typed `SweepMetadata` dataclass with fields `sweep_type`, `attributes`, `axes`, `follow_params`, `queue_info`.
   - Validate required keys per sweep type; raise informative error if metadata missing/corrupt.
   - Detect queue origin via `attributes.get("launched_by")` and encapsulate in `QueueContext` with optional queue position info (requires future work to log order).
3. **Data Alignment Utilities**
   - Utilities to extract setpoint arrays, measured signals, and reshape them based on metadata.
   - Handle bidirectional sweeps by splitting dataset into forward/back segments (1D & Simul).
   - 2D helper to reshape flattened arrays into meshgrid based on unique (outer, inner) combos; fallback to `griddata` when irregular.
4. **Plot Builders**
   - [x] For each sweep type deliver both low-level primitives and high-level convenience:
     - [x] `plot_time_series(context, params, *, ax=None, style=...)`
     - [x] `plot_1d_traces(context, measured_params=None, sharex=True, bidirectional_style=...)`
     - [x] `plot_heatmap(context, param, interpolation='auto')`
     - [x] `plot_simul_matrix(context, layout='auto')`
   - [x] Each function should accept an optional `go.Figure` (or create a new one) to integrate into notebooks/Dash layouts and return the figure plus metadata for further customization.
   - [x] Provide `auto_plot(dataset, *, style='default')` that dispatches to the right builder(s) using metadata.
5. **Queue Visualization**
   - [x] Introduce collector that, given a list of run IDs (possibly from queue export JSON), builds composite dashboards (e.g., timeline of sweeps, compare results).
   - [x] For initial scope: provide `plot_queue_runs(run_ids, layout='tabbed')` generating Plotly subplot grids or returning contexts for user iteration.
   - [ ] Later phase: integrate with interactive viewer (Dash or Panel) once core figures ship.
6. **Styling & Metadata Display**
   - [x] Centralize default styles (line colors, marker shapes for forward/back sweeps, color maps for 2D) in `styles.py`.
   - [x] Add helper to annotate plots with sweep metadata: axis labels from param names/units, titles with run IDs and attributes, text boxes summarizing follow params.
   - [x] Provide optional metadata annotations in plots (e.g., annotations/table traces).

## 5. Implementation Milestones
- [x] **Foundations**
   - Create package skeleton (`plot/__init__.py`, `core.py`, `utils.py`).
   - Implement `SweepMetadata` + parser functions with unit tests covering all sweep types using fixture JSON from existing export code.
   - Build `PlotDataset` wrapper fetching parameter data lazily (reuse QCoDeS `.get_parameter_data()`).
- [x] **0D Support**
   - Implement `sweep0d.plot_time_series` with metadata-driven axis labeling (time on x, follow params on y).
   - Unit tests: synthetic dataset objects verifying splitting & labeling.
- [x] **1D Support**
   - Implement forward/back trace splitting + optional overlay/dual-subplot outputs.
   - Provide `auto_plot` dispatch for 0D + 1D; update tests.
- [x] **SimulSweep Support**
   - Build matrix plotting (rows = follow params, cols = driving params) with metadata-provided step info.
   - Handle bidirectional fallback similar to 1D (per column).
- [x] **2D Support**
   - Implement heatmap/contour plot builder; choose heuristics for interpolation (use `griddata` only if SciPy present, fallback to reshaping data directly for `go.Heatmap`).
   - Support selecting specific follow param and customizing Plotly colorscales.
- [x] **Queue Integrations (Phase 1)**
   - Expose helper that takes queue JSON export or list of run IDs and returns list of `PlotDataset` instances with metadata including `launched_by` flag.
   - Provide convenience `plot_queue_sequence(queue_export)` generating subplot grid for each dataset in order.
- [ ] **API Surface Stabilization**
   - Add top-level exports: `qmeasure_plot.load`, `qmeasure_plot.auto_plot`, `qmeasure_plot.sweep0d`, etc.
   - Provide a thin adapter package or helper inside `measureit` that re-exports `qmeasure_plot` to avoid breaking existing notebooks (document as optional step).
   - Write usage documentation referencing new API, refactor notebook to call new functions (converted to `.py` example or simplified notebook).
- [ ] **Testing & CI**
   - Build fixtures using tiny mock datasets (leveraging qcodes `LoopDataSet` or stand-in objects) to avoid heavy DB dependencies.
   - Snapshot-test Plotly figures by comparing serialized JSON (or use Plotly Kaleido image generation) to ensure layout consistency; at minimum ensure data arrays returned correctly.
   - Add metadata parser regression tests to guard against future export changes.
- [ ] **Documentation**
   - Create Sphinx/Markdown guides under `docs/plotting/` with sections per sweep type.
   - Provide quick-start snippet showing `auto_plot(load_by_id(5))` usage.
   - Update README highlights (new “Data Visualization” bullet).
   - Add `qmeasure_plot.db.overview()` (or similar) that visualizes database contents: summaries of experiments, dataset metadata heatmaps, run timelines. Initially build Plotly figures showing counts per experiment and run metadata; later integrate into Dash dashboard.

## 6. Dependencies & Compatibility Considerations
- Plotly (≥5.x) becomes the primary plotting dependency; document optional SciPy dependency for smooth 2D interpolation; degrade gracefully otherwise.
- Ensure no hard dependency on GUI event loops; figures should render in headless notebook/export contexts (Kaleido for static export).
- Keep QCoDeS imports lazy inside functions to avoid heavy import cost for users doing offline analysis without hardware drivers.
- Offer dataset-like protocol so advanced users can supply custom data structures if metadata structure matches (e.g., saved JSON + CSV).
- Treat Dash/Plotly as an **optional** extra (`pip install qmeasure-plot[plotly]`). Guard imports so the core package remains lightweight and doesn’t conflict with PyQtGraph/QCoDeS environments. Provide clear error messages or fallbacks when the optional deps are missing.

## 7. Decisions & Follow-Ups
- **Plotting backend**: standardize on Plotly figure objects (`plotly.graph_objects` / `plotly.express`) for all renderers; ensure helpers can return either ready-to-show figures or JSON payloads for Dash/Notebook integration.
- **Queue visualizations**: include aggregated metadata such as database transitions; design the queue dashboard to highlight each sweep segment plus the DB context.
- **Caching**: no extra metadata caching required—parsing on demand is acceptable.
- **Naming**: ship as standalone `qmeasure_plot`; document any compatibility shims separately instead of baking them into the package.

## 8. Deliverables Timeline (draft)
- [x] Week 1: Foundations + metadata parser + 0D/1D support.
- [x] Week 2: Simul + 2D, integrate auto dispatch, initial docs.
- [ ] Week 3: Queue helpers, finalize API, convert notebook example, expand tests.
- [ ] Week 4: Polish (styling, metadata annotations, docs review), prep minor release (e.g., `0.x.y`).

Progress should be tracked by converting this TODO into GitHub issues / milestones once vetted.
