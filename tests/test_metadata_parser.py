from __future__ import annotations

import json
from pathlib import Path

import pytest

from qmeasure_plot.core import (
    MetadataError,
    PlotDataset,
    SweepType,
    parse_measureit_metadata,
)


SWEEP0D_META = {
    "class": "Sweep0D",
    "module": "measureit.sweep.sweep0d",
    "attributes": {
        "inter_delay": 0.1,
        "save_data": True,
        "plot_data": True,
        "plot_bin": 1,
        "max_time": 2.5,
    },
    "set_param": None,
    "follow_params": {},
}

SWEEP1D_META = {
    "class": "Sweep1D",
    "module": "measureit.sweep.sweep1d",
    "attributes": {
        "inter_delay": 0.1,
        "save_data": True,
        "plot_data": True,
        "plot_bin": 4,
        "bidirectional": False,
        "continual": False,
        "x_axis_time": 0,
        "launched_by": "SweepQueue",
    },
    "set_param": {
        "param": "x",
        "instr_module": "qcodes.instrument_drivers.mock_instruments",
        "instr_class": "MockParabola",
        "instr_name": "drive",
        "start": 0.0,
        "stop": 2.0,
        "step": 0.5,
    },
    "follow_params": {
        "drive.signal": [
            "drive",
            "qcodes.instrument_drivers.mock_instruments",
            "MockParabola",
        ],
        "sensor.signal": [
            "sensor",
            "qcodes.instrument_drivers.mock_instruments",
            "MockParabola",
        ],
    },
}

SWEEP2D_META = {
    "class": "Sweep2D",
    "module": "measureit.sweep.sweep2d",
    "attributes": {
        "inter_delay": 0.1,
        "save_data": True,
        "plot_data": True,
        "plot_bin": 4,
        "outer_delay": 0.5,
    },
    "inner_sweep": {
        "param": "y",
        "param_key": "inner.y",
        "instr_module": "mock.module",
        "instr_class": "InnerDriver",
        "instr_name": "inner",
        "start": -1.0,
        "stop": 1.0,
        "step": 0.2,
    },
    "outer_sweep": {
        "param": "x",
        "param_key": "outer.x",
        "instr_module": "mock.module",
        "instr_class": "OuterDriver",
        "instr_name": "outer",
        "start": 0.0,
        "stop": 3.0,
        "step": 1.0,
    },
    "follow_params": {},
}

SIMUL_META = {
    "class": "SimulSweep",
    "module": "measureit.sweep.simul_sweep",
    "attributes": {
        "inter_delay": 0.1,
        "save_data": True,
        "plot_data": True,
        "plot_bin": 4,
        "bidirectional": True,
        "continual": False,
    },
    "set_params": {
        "drive.bias": {
            "start": 0.0,
            "stop": 1.0,
            "step": 0.25,
            "instr_module": "mock.module",
            "instr_class": "Drive",
            "instr_name": "drive",
        },
        "gate.bias": {
            "start": -1.0,
            "stop": 0.0,
            "step": 0.5,
            "instr_module": "mock.module",
            "instr_class": "Gate",
            "instr_name": "gate",
        },
    },
    "follow_params": {
        "readout.signal": ["readout", "mock.module", "Readout"],
    },
}


class DummyDataset:
    def __init__(self, metadata: dict[str, object], parameter_data: dict[str, object] | None = None):
        self.metadata = metadata
        self._parameter_data = parameter_data or {}
        self.calls = 0

    def get_parameter_data(self):
        self.calls += 1
        return self._parameter_data


def test_parse_metadata_detects_queue_flag():
    metadata = parse_measureit_metadata(SWEEP1D_META)
    assert metadata.sweep_type is SweepType.SWEEP_1D
    assert metadata.queue_context is not None
    assert metadata.queue_context.is_queue_run is True
    axis = metadata.axis("set")
    assert axis is not None
    assert axis.parameter == "x"
    assert axis.instrument is not None
    assert axis.instrument.name == "drive"
    assert len(metadata.follow_params) == 2


def test_parse_metadata_for_sweep2d_orders_axes_by_role():
    metadata = parse_measureit_metadata(SWEEP2D_META)
    assert metadata.sweep_type is SweepType.SWEEP_2D
    outer = metadata.axis("outer")
    inner = metadata.axis("inner")
    assert outer is not None and inner is not None
    assert outer.parameter == "x"
    assert inner.parameter == "y"


def test_parse_metadata_for_simulsweep_preserves_each_axis():
    metadata = parse_measureit_metadata(SIMUL_META)
    assert metadata.sweep_type is SweepType.SIMUL
    params = {axis.key for axis in metadata.axes}
    assert params == {"drive.bias", "gate.bias"}
    assert metadata.follow_params[0].qualified_name == "readout.signal"


def test_plot_dataset_handles_json_metadata_blob():
    ds = DummyDataset({"measureit": json.dumps(SWEEP1D_META)}, {"signal": [1, 2, 3]})
    plot_ds = PlotDataset(ds)
    assert plot_ds.sweep_metadata.sweep_type is SweepType.SWEEP_1D
    data = plot_ds.parameter_data
    assert data == {"signal": [1, 2, 3]}
    _ = plot_ds.parameter_data
    assert ds.calls == 1  # cached_property caches result


def test_plot_dataset_from_path_roundtrip(tmp_path: Path):
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text(
        json.dumps(
            {
                "metadata": {"measureit": SWEEP0D_META},
                "parameter_data": {"time": [0, 1]},
            }
        )
    )
    plot_ds = PlotDataset.from_path(snapshot)
    assert plot_ds.sweep_metadata.sweep_type is SweepType.SWEEP_0D
    assert plot_ds.parameter_data == {"time": [0, 1]}


def test_parse_metadata_requires_measureit_key():
    with pytest.raises(MetadataError):
        parse_measureit_metadata({})
