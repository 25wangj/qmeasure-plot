from __future__ import annotations

import json

import pytest

from qmeasure_plot import auto_plot, queue as queue_mod
from qmeasure_plot.sweep0d import plot_time_series
from qmeasure_plot.sweep1d import plot_traces
from qmeasure_plot.sweep2d import plot_heatmap
from qmeasure_plot.simul import plot_matrix


class DummyDataset:
    def __init__(self, metadata, parameter_data):
        self.metadata = metadata
        self._parameter_data = parameter_data

    def get_parameter_data(self):
        return self._parameter_data


@pytest.fixture
def sweep0d_dataset():
    meta = {
        "class": "Sweep0D",
        "module": "measureit.sweep.sweep0d",
        "attributes": {
            "inter_delay": 0.1,
            "save_data": True,
            "plot_data": True,
            "plot_bin": 1,
            "max_time": 1.0,
        },
        "set_param": None,
        "follow_params": {
            "drive.signal": ["drive", "mock.module", "Drive"],
            "sensor.signal": ["sensor", "mock.module", "Sensor"],
        },
    }
    parameter_data = {
        "drive_signal": {"time": [0, 1, 2], "drive_signal": [0.1, 0.2, 0.3]},
        "sensor_signal": {"time": [0, 1, 2], "sensor_signal": [1.0, 1.1, 1.2]},
    }
    return DummyDataset({"measureit": json.dumps(meta)}, parameter_data)


@pytest.fixture
def sweep1d_dataset():
    meta = {
        "class": "Sweep1D",
        "module": "measureit.sweep.sweep1d",
        "attributes": {
            "inter_delay": 0.1,
            "save_data": True,
            "plot_data": True,
            "plot_bin": 1,
            "bidirectional": True,
            "continual": False,
            "x_axis_time": 0,
        },
        "set_param": {
            "param": "x",
            "instr_module": "mock.module",
            "instr_class": "Drive",
            "instr_name": "drive",
            "start": 0.0,
            "stop": 2.0,
            "step": 1.0,
        },
        "follow_params": {
            "drive.signal": ["drive", "mock.module", "Drive"],
        },
    }
    axis_key = "drive_x"
    parameter_data = {
        "drive_signal": {
            axis_key: [0.0, 1.0, 2.0, 1.0, 0.0],
            "drive_signal": [0.0, 0.5, 1.0, 0.5, 0.0],
        }
    }
    return DummyDataset({"measureit": json.dumps(meta)}, parameter_data)


@pytest.fixture
def sweep2d_dataset():
    meta = {
        "class": "Sweep2D",
        "module": "measureit.sweep.sweep2d",
        "attributes": {
            "inter_delay": 0.1,
            "save_data": True,
            "plot_data": True,
            "plot_bin": 1,
            "outer_delay": 0.5,
        },
        "inner_sweep": {
            "param": "inner",
            "param_key": "inner.param",
            "instr_module": "mock.module",
            "instr_class": "Inner",
            "instr_name": "inner",
            "start": 0.0,
            "stop": 2.0,
            "step": 1.0,
        },
        "outer_sweep": {
            "param": "outer",
            "param_key": "outer.param",
            "instr_module": "mock.module",
            "instr_class": "Outer",
            "instr_name": "outer",
            "start": -1.0,
            "stop": 0.0,
            "step": 1.0,
        },
        "follow_params": {
            "detector.signal": ["detector", "mock.module", "Detector"],
            "analyzer.signal": ["analyzer", "mock.module", "Analyzer"],
        },
    }
    inner_vals = [0.0, 1.0, 0.0]
    outer_vals = [-1.0, -1.0, 0.0]
    parameter_data = {
        "inner_axis": {"inner_param": inner_vals},
        "outer_axis": {"outer_param": outer_vals},
        "detector_signal": {
            "detector_signal": [1, 2, 3],
        },
        "analyzer_signal": {
            "analyzer_signal": [0.5, 0.25, 0.75],
        },
    }
    return DummyDataset({"measureit": json.dumps(meta)}, parameter_data)


@pytest.fixture
def simul_dataset():
    meta = {
        "class": "SimulSweep",
        "module": "measureit.sweep.simul_sweep",
        "attributes": {
            "inter_delay": 0.1,
            "save_data": True,
            "plot_data": True,
            "plot_bin": 1,
            "bidirectional": False,
            "continual": False,
        },
        "set_params": {
            "drive.bias": {
                "start": 0.0,
                "stop": 0.4,
                "step": 0.2,
                "instr_module": "mock.module",
                "instr_class": "Drive",
                "instr_name": "drive",
            },
            "gate.bias": {
                "start": -0.2,
                "stop": 0.2,
                "step": 0.2,
                "instr_module": "mock.module",
                "instr_class": "Gate",
                "instr_name": "gate",
            },
        },
        "follow_params": {
            "readout.signal": ["readout", "mock.module", "Readout"],
            "sensor.signal": ["sensor", "mock.module", "Sensor"],
        },
    }
    axis_drive = [0.0, 0.2, 0.4]
    axis_gate = [-0.2, 0.0, 0.2]
    parameter_data = {
        "drive_axis": {"drive_bias": axis_drive},
        "gate_axis": {"gate_bias": axis_gate},
        "readout_signal": {
            "readout_signal": [10, 11, 12],
        },
        "sensor_signal": {
            "sensor_signal": [5, 6, 7],
        },
    }
    return DummyDataset({"measureit": json.dumps(meta)}, parameter_data)


def test_plot_time_series_defaults(sweep0d_dataset):
    fig = plot_time_series(sweep0d_dataset)
    payload = fig.to_plotly_json()
    assert len(payload["data"]) == 2
    xs = payload["data"][0]["x"]
    assert xs == [0, 1, 2]
    assert _get_xaxis_title(payload) == "Time"


def test_plot_traces_splits_bidirectional(sweep1d_dataset):
    fig = plot_traces(sweep1d_dataset)
    payload = fig.to_plotly_json()
    assert len(payload["data"]) == 2
    names = {trace["name"] for trace in payload["data"]}
    assert any("forward" in name for name in names)
    assert any("reverse" in name for name in names)
    assert _get_xaxis_title(payload).lower().startswith("drive")


def test_auto_plot_dispatches_to_correct_helper(sweep0d_dataset):
    fig = auto_plot(sweep0d_dataset)
    payload = fig.to_plotly_json()
    assert len(payload["data"]) == 2
    assert _get_legend_title(payload) == "Parameters"


def test_plot_heatmap_from_metadata(sweep2d_dataset):
    fig = plot_heatmap(sweep2d_dataset)
    payload = fig.to_plotly_json()
    assert len(payload["data"]) == 2
    heatmap = payload["data"][0]
    assert heatmap["type"] == "heatmap"
    assert all(len(row) == len(heatmap["z"][0]) for row in heatmap["z"])


def test_plot_matrix_builds_subplot_grid(simul_dataset):
    fig = plot_matrix(simul_dataset)
    payload = fig.to_plotly_json()
    assert len(payload["data"]) == 4  # two follow params x two axes


def test_metadata_annotation_toggle(sweep0d_dataset):
    fig = plot_time_series(sweep0d_dataset, show_metadata=True)
    payload = fig.to_plotly_json()
    annotations = payload["layout"].get("annotations")
    assert annotations and len(annotations) == 1
    assert "Run" in annotations[0]["text"] or "Sweep" in annotations[0]["text"]


def test_collect_runs_accepts_mixed_inputs(sweep0d_dataset, sweep1d_dataset):
    runs = queue_mod.collect_runs(
        [
            {"label": "First", "dataset": sweep0d_dataset},
            sweep1d_dataset,
        ]
    )
    assert len(runs) == 2
    assert runs[0].label == "First"
    assert runs[1].label.startswith("Dataset")


def test_plot_queue_sequence_builds_composite_figure(
    sweep0d_dataset, sweep1d_dataset
):
    fig = queue_mod.plot_queue_sequence(
        [sweep0d_dataset, {"dataset": sweep1d_dataset}], columns=1
    )
    payload = fig.to_plotly_json()
    # Expect traces from both child plots
    assert len(payload["data"]) >= 3


def test_load_queue_manifest_returns_entries():
    entries = queue_mod.load_queue_manifest(
        {"runs": [{"run_id": 5, "label": "Example"}]}
    )
    assert entries[0]["label"] == "Example"


def _get_xaxis_title(payload):
    layout = payload["layout"]
    if "xaxis" in layout:
        title = layout["xaxis"].get("title")
        if isinstance(title, dict):
            return title.get("text")
        return title
    xaxes = layout.get("xaxes")
    if xaxes:
        last = xaxes[-1]
        title = last.get("title")
        if isinstance(title, dict):
            return title.get("text")
        return title
    return layout.get("xaxis_title")


def _get_legend_title(payload):
    layout = payload["layout"]
    legend = layout.get("legend")
    if isinstance(legend, dict):
        title = legend.get("title")
        if isinstance(title, dict):
            return title.get("text")
        return title
    return layout.get("legend_title") or layout.get("legend_title_text")
