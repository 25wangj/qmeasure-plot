from __future__ import annotations

import json

import pytest

from qmeasure_plot import queue as queue_mod
from qmeasure_plot.auto import auto_plot
from qmeasure_plot.sweep0d import plot_time_series
from qmeasure_plot.sweep1d import plot_traces
from qmeasure_plot.sweep2d import plot_heatmap
from qmeasure_plot.simul import plot_matrix
from qmeasure_plot.styles import COLORBAR_LABEL_NAME, TITLE_ANNOTATION_NAME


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
    figures = plot_time_series(sweep0d_dataset)
    assert len(figures) == 2
    payload = figures[0].to_plotly_json()
    assert len(payload["data"]) == 1
    xs = payload["data"][0]["x"]
    assert xs == [0, 1, 2]
    assert _get_xaxis_title(payload) == "Time"

def test_plot_time_series_disable_elements(sweep0d_dataset):
    figures = plot_time_series(
        sweep0d_dataset,
        axis_titles=False,
        axis_numbers=False,
        plot_titles=False,
    )
    payload = figures[0].to_plotly_json()
    assert payload["layout"]["title"]["text"] == ""
    assert _find_annotation(payload, TITLE_ANNOTATION_NAME) is None
    assert payload["layout"]["xaxis"]["showticklabels"] is False
    x_title = payload["layout"]["xaxis"].get("title")
    if isinstance(x_title, dict):
        assert x_title.get("text", "") == ""
    else:
        assert not x_title
    assert payload["layout"]["margin"]["b"] < 70


def test_plot_time_series_custom_titles_and_numbers(sweep0d_dataset):
    figures = plot_time_series(
        sweep0d_dataset,
        plot_titles=["Drive Plot", None],
        axis_numbers=[{"x_axis": False, "y_axis": True}, {"x_axis": True, "y_axis": False}],
    )
    first = figures[0].to_plotly_json()
    second = figures[1].to_plotly_json()
    assert first["layout"]["title"]["text"] == "Drive Plot"
    assert first["layout"]["xaxis"]["showticklabels"] is False
    assert second["layout"]["title"]["text"] == ""
    assert second["layout"]["yaxis"]["showticklabels"] is False
    assert _find_annotation(first, TITLE_ANNOTATION_NAME)["text"] == "Drive Plot"
    assert _find_annotation(second, TITLE_ANNOTATION_NAME) is None


def test_plot_traces_splits_bidirectional(sweep1d_dataset):
    figures = plot_traces(sweep1d_dataset)
    assert len(figures) == 1
    payload = figures[0].to_plotly_json()
    assert len(payload["data"]) == 2
    names = {trace["name"] for trace in payload["data"]}
    assert any("forward" in name for name in names)
    assert any("reverse" in name for name in names)
    assert _get_xaxis_title(payload).lower().startswith("drive")


def test_plot_traces_custom_axis_config(sweep1d_dataset):
    figures = plot_traces(
        sweep1d_dataset,
        axis_titles={"x_axis": "Custom X", "y_axis": None},
        axis_numbers={"y_axis": False},
    )
    payload = figures[0].to_plotly_json()
    assert payload["layout"]["xaxis"]["title"]["text"] == "Custom X"
    y_title = payload["layout"]["yaxis"].get("title")
    if isinstance(y_title, dict):
        assert y_title.get("text", "") == ""
    assert payload["layout"]["yaxis"]["showticklabels"] is False

def test_plot_heatmap_from_metadata(sweep2d_dataset):
    figures = plot_heatmap(sweep2d_dataset)
    assert len(figures) == 2
    payload = figures[0].to_plotly_json()
    assert len(payload["data"]) == 1
    heatmap = payload["data"][0]
    assert heatmap["type"] == "heatmap"
    assert all(len(row) == len(heatmap["z"][0]) for row in heatmap["z"])


def test_plot_heatmap_colorbar_disabled(sweep2d_dataset):
    figures = plot_heatmap(
        sweep2d_dataset,
        axis_titles={"z_axis": None},
        axis_numbers={"z_axis": False},
    )
    payload = figures[0].to_plotly_json()
    heatmap = payload["data"][0]
    assert heatmap.get("showscale") is False


def test_plot_time_series_show_legends_sequence(sweep0d_dataset):
    figures = plot_time_series(sweep0d_dataset, show_legends=[True, False])
    assert len(figures) >= 2
    first = figures[0].to_plotly_json()
    second = figures[1].to_plotly_json()
    assert first["layout"].get("showlegend") is True
    assert second["layout"].get("showlegend") is False
    assert all(trace.get("showlegend", True) for trace in first["data"])
    assert all(trace.get("showlegend", True) is False for trace in second["data"])


def test_auto_plot_colorbar_labels_align_with_colorbars(sweep2d_dataset):
    fig = auto_plot(sweep2d_dataset, cols=1)
    payload = fig.to_plotly_json()
    annotations = payload["layout"].get("annotations", [])
    labels = [ann for ann in annotations if ann.get("name") == COLORBAR_LABEL_NAME]
    colorbar_centers = [
        trace["colorbar"]["y"]
        for trace in payload["data"]
        if trace.get("colorbar")
    ]
    assert len(labels) == len(colorbar_centers)
    for ann, cb_y in zip(labels, colorbar_centers):
        assert ann["y"] == pytest.approx(cb_y)


def test_auto_plot_respects_show_legends(sweep1d_dataset):
    fig = auto_plot(sweep1d_dataset, show_legends=False)
    payload = fig.to_plotly_json()
    assert payload["layout"].get("showlegend") in (None, False)
    assert all(trace.get("showlegend", True) is False for trace in payload["data"])


def test_plot_matrix_builds_subplot_grid(simul_dataset):
    figures = plot_matrix(simul_dataset)
    assert len(figures) == 4  # two follow params x two axes
    payload = figures[0].to_plotly_json()
    assert len(payload["data"]) == 1


def test_metadata_annotation_toggle(sweep0d_dataset):
    figures = plot_time_series(sweep0d_dataset, show_metadata=True)
    payload = figures[0].to_plotly_json()
    annotations = payload["layout"].get("annotations") or []
    title_ann = _find_annotation(payload, TITLE_ANNOTATION_NAME)
    assert title_ann is not None
    metadata_anns = [ann for ann in annotations if ann.get("name") != TITLE_ANNOTATION_NAME]
    assert metadata_anns
    assert any("Run" in ann["text"] or "Sweep" in ann["text"] for ann in metadata_anns)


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


def _content_dimensions(payload):
    layout = payload["layout"]
    width = layout.get("width")
    height = layout.get("height")
    if width is None or height is None:
        return None, None
    margin = layout.get("margin", {})
    left = margin.get("l", 0)
    right = margin.get("r", 0)
    top = margin.get("t", 0)
    bottom = margin.get("b", 0)
    return width - left - right, height - top - bottom


def _find_annotation(payload, name: str):
    annotations = payload["layout"].get("annotations") or []
    for ann in annotations:
        if ann.get("name") == name:
            return ann
    return None
