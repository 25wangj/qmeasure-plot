"""Core dataset + metadata primitives for qmeasure_plot."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from enum import Enum
from functools import cached_property
import json
from pathlib import Path
from types import MappingProxyType
from typing import Any, Protocol, runtime_checkable

from .utils import coerce_metadata_dict, find_matching_key, normalize_param_key


class MetadataError(RuntimeError):
    """Raised when MeasureIt metadata is missing or malformed."""


class DatasetLoadError(RuntimeError):
    """Raised when an adapter cannot load the requested dataset."""


class SweepType(str, Enum):
    """Enum describing the supported MeasureIt sweep exporters."""

    SWEEP_0D = "Sweep0D"
    SWEEP_1D = "Sweep1D"
    SWEEP_2D = "Sweep2D"
    SIMUL = "SimulSweep"
    UNKNOWN = "Unknown"

    @classmethod
    def from_measureit_class(cls, class_name: str | None) -> "SweepType":
        if not class_name:
            return cls.UNKNOWN
        for member in cls:
            if member.value == class_name:
                return member
        return cls.UNKNOWN


@dataclass(frozen=True)
class InstrumentRef:
    """Lightweight pointer to an instrument used by a sweep axis."""

    name: str
    module: str
    class_name: str

    def dotted(self) -> str:
        return f"{self.name} ({self.class_name})"


@dataclass(frozen=True)
class AxisInfo:
    """Normalized description of a sweep axis."""

    role: str
    parameter: str
    instrument: InstrumentRef | None
    start: float | None
    stop: float | None
    step: float | None
    key: str | None = None
    raw: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class FollowParamInfo:
    """Metadata describing a followed (read-only) parameter."""

    qualified_name: str
    instrument: InstrumentRef


@dataclass(frozen=True)
class QueueContext:
    """Queue metadata derived from MeasureIt's augmentation."""

    launched_by: str
    extra: Mapping[str, Any] = field(default_factory=dict)

    @property
    def is_queue_run(self) -> bool:
        return self.launched_by.lower() == "sweepqueue"


@dataclass(frozen=True)
class SweepMetadata:
    """Fully-parsed MeasureIt sweep metadata."""

    sweep_type: SweepType
    attributes: Mapping[str, Any]
    axes: tuple[AxisInfo, ...]
    follow_params: tuple[FollowParamInfo, ...]
    raw: Mapping[str, Any]
    queue_context: QueueContext | None = None

    def axis(self, role: str) -> AxisInfo | None:
        """Return the first axis matching *role*."""
        desired = role.lower()
        for axis in self.axes:
            if axis.role.lower() == desired:
                return axis
        return None


@dataclass(frozen=True)
class PlotContext:
    """Bundle of dataset, metadata, and cached parameter data."""

    dataset: PlotDataset

    @property
    def metadata(self) -> SweepMetadata:
        return self.dataset.sweep_metadata

    @cached_property
    def parameter_data(self) -> Mapping[str, Any]:
        return self.dataset.parameter_data


@runtime_checkable
class DatasetProtocol(Protocol):
    """Protocol capturing the subset of QCoDeS datasets we rely on."""

    metadata: Mapping[str, Any]

    def get_parameter_data(self) -> Mapping[str, Any]:
        ...


class PlotDataset:
    """Wrapper that lazily exposes MeasureIt metadata and parameter data."""

    def __init__(self, dataset: DatasetProtocol):
        if not hasattr(dataset, "metadata"):
            raise MetadataError("Dataset object is missing a 'metadata' attribute")
        self._dataset = dataset
        self._measureit_blob = _extract_measureit_blob(dataset)
        self._sweep_metadata = parse_measureit_metadata(self._measureit_blob)

    @property
    def dataset(self) -> DatasetProtocol:
        return self._dataset

    @property
    def measureit_blob(self) -> Mapping[str, Any]:
        return self._measureit_blob

    @property
    def sweep_metadata(self) -> SweepMetadata:
        return self._sweep_metadata

    @cached_property
    def parameter_data(self) -> Mapping[str, Any]:
        getter = getattr(self._dataset, "get_parameter_data", None)
        if getter is None:
            raise MetadataError(
                "Dataset does not implement 'get_parameter_data'; pass a custom loader."
            )
        return getter()

    def to_context(self) -> PlotContext:
        """Return a :class:`PlotContext` for downstream consumers."""

        return PlotContext(dataset=self)

    @classmethod
    def from_run_id(
        cls,
        run_id: int,
        loader: Callable[[int], DatasetProtocol] | None = None,
    ) -> "PlotDataset":
        dataset = _load_dataset_from_run_id(run_id, loader)
        return cls(dataset)

    @classmethod
    def from_path(
        cls,
        path: str | Path,
        loader: Callable[[Path], DatasetProtocol] | None = None,
    ) -> "PlotDataset":
        dataset = _load_dataset_from_path(Path(path), loader)
        return cls(dataset)


def parse_measureit_metadata(source: Any) -> SweepMetadata:
    """Parse the MeasureIt metadata embedded in *source*."""

    blob = _extract_measureit_blob(source)
    sweep_type = SweepType.from_measureit_class(blob.get("class"))
    if sweep_type is SweepType.UNKNOWN:
        raise MetadataError(
            "Unsupported or missing sweep class in MeasureIt metadata"
        )

    attributes = MappingProxyType(dict(blob.get("attributes", {})))
    queue_context = _build_queue_context(attributes)
    axes = _build_axes(sweep_type, blob)
    follow_params = _parse_follow_params(blob)

    return SweepMetadata(
        sweep_type=sweep_type,
        attributes=attributes,
        axes=axes,
        follow_params=follow_params,
        raw=MappingProxyType(dict(blob)),
        queue_context=queue_context,
    )


def _build_queue_context(attributes: Mapping[str, Any]) -> QueueContext | None:
    launched_by = attributes.get("launched_by")
    if isinstance(launched_by, str):
        return QueueContext(
            launched_by=launched_by,
            extra=MappingProxyType({"launched_by": launched_by}),
        )
    return None


def _parse_follow_params(blob: Mapping[str, Any]) -> tuple[FollowParamInfo, ...]:
    follow_entries = blob.get("follow_params", {}) or {}
    if not isinstance(follow_entries, Mapping):
        raise MetadataError("follow_params must be a mapping")
    parsed: list[FollowParamInfo] = []
    for name, instr_data in follow_entries.items():
        if not isinstance(instr_data, (list, tuple)) or len(instr_data) < 3:
            raise MetadataError(
                "follow_params entries must contain instrument name, module, class"
            )
        instrument = InstrumentRef(
            name=instr_data[0],
            module=instr_data[1],
            class_name=instr_data[2],
        )
        parsed.append(FollowParamInfo(qualified_name=str(name), instrument=instrument))
    return tuple(parsed)


def _build_axes(sweep_type: SweepType, blob: Mapping[str, Any]) -> tuple[AxisInfo, ...]:
    builder = {
        SweepType.SWEEP_0D: _build_axes_0d,
        SweepType.SWEEP_1D: _build_axes_1d,
        SweepType.SWEEP_2D: _build_axes_2d,
        SweepType.SIMUL: _build_axes_simul,
    }.get(sweep_type)
    if builder is None:
        return tuple()
    axes = builder(blob)
    return tuple(axes)


def _build_axes_0d(_: Mapping[str, Any]) -> tuple[AxisInfo, ...]:
    return tuple()


def _build_axes_1d(blob: Mapping[str, Any]) -> tuple[AxisInfo, ...]:
    set_param = blob.get("set_param")
    if not isinstance(set_param, Mapping):
        raise MetadataError("Sweep1D metadata missing 'set_param'")
    axis = _axis_from_entry("set", set_param, fallback_param_key=_qualified_key(set_param))
    return (axis,)


def _build_axes_2d(blob: Mapping[str, Any]) -> tuple[AxisInfo, ...]:
    inner = blob.get("inner_sweep")
    outer = blob.get("outer_sweep")
    if not isinstance(inner, Mapping) or not isinstance(outer, Mapping):
        raise MetadataError("Sweep2D metadata missing inner/outer sweep definitions")
    inner_axis = _axis_from_entry("inner", inner, fallback_param_key=inner.get("param_key"))
    outer_axis = _axis_from_entry("outer", outer, fallback_param_key=outer.get("param_key"))
    return (outer_axis, inner_axis)


def _build_axes_simul(blob: Mapping[str, Any]) -> tuple[AxisInfo, ...]:
    set_params = blob.get("set_params")
    if not isinstance(set_params, Mapping):
        raise MetadataError("SimulSweep metadata missing set_params mapping")
    axes: list[AxisInfo] = []
    for qualified_name, entry in set_params.items():
        if not isinstance(entry, Mapping):
            raise MetadataError("SimulSweep set_params entries must be mappings")
        axis = _axis_from_entry(
            role="simul",
            entry=entry,
            fallback_param_key=str(qualified_name),
            parameter_override=_param_from_qualified_name(str(qualified_name)),
        )
        axes.append(axis)
    return tuple(axes)


def _axis_from_entry(
    role: str,
    entry: Mapping[str, Any],
    *,
    fallback_param_key: str | None,
    parameter_override: str | None = None,
) -> AxisInfo:
    param = parameter_override or str(entry.get("param") or _param_from_qualified_name(fallback_param_key))
    instrument = _instrument_from_entry(entry)
    start = entry.get("start")
    stop = entry.get("stop")
    step = entry.get("step")
    axis_key = entry.get("param_key") or fallback_param_key
    raw = {k: v for k, v in entry.items() if not k.startswith("instr_")}
    return AxisInfo(
        role=role,
        parameter=param,
        instrument=instrument,
        start=start if isinstance(start, (int, float)) else None,
        stop=stop if isinstance(stop, (int, float)) else None,
        step=step if isinstance(step, (int, float)) else None,
        key=axis_key,
        raw=MappingProxyType(dict(raw)),
    )


def _instrument_from_entry(entry: Mapping[str, Any]) -> InstrumentRef | None:
    name = entry.get("instr_name")
    module = entry.get("instr_module")
    cls_name = entry.get("instr_class")
    if not (name and module and cls_name):
        return None
    return InstrumentRef(name=name, module=module, class_name=cls_name)


def _param_from_qualified_name(qualified: str | None) -> str:
    if not qualified:
        return ""
    if "." in qualified:
        return qualified.split(".", 1)[1]
    return qualified


def _qualified_key(entry: Mapping[str, Any]) -> str | None:
    instr = entry.get("instr_name")
    param = entry.get("param")
    if instr and param:
        return f"{instr}.{param}"
    return None


def _extract_measureit_blob(source: Any) -> dict[str, Any]:
    if isinstance(source, Mapping) and "class" in source and "module" in source:
        return dict(source)

    metadata_container: Mapping[str, Any]
    if isinstance(source, Mapping):
        metadata_container = source
    elif hasattr(source, "metadata"):
        metadata_container = getattr(source, "metadata")
    else:
        raise MetadataError("Object does not provide MeasureIt metadata")

    if not isinstance(metadata_container, Mapping):
        raise MetadataError("Dataset metadata must be a mapping")

    if "measureit" not in metadata_container:
        raise MetadataError("Dataset metadata does not contain 'measureit' key")

    blob = metadata_container["measureit"]
    return coerce_metadata_dict(blob)


def _load_dataset_from_run_id(
    run_id: int,
    loader: Callable[[int], DatasetProtocol] | None,
) -> DatasetProtocol:
    if loader is not None:
        return loader(run_id)
    try:
        from qcodes.dataset import load_by_id  # type: ignore
    except ImportError as exc:  # pragma: no cover - requires QCoDeS runtime
        raise DatasetLoadError(
            "qcodes is not installed; provide a custom loader callable"
        ) from exc
    try:
        return load_by_id(run_id)
    except Exception as exc:  # pragma: no cover - requires live DB
        raise DatasetLoadError(f"Unable to load run_id {run_id}: {exc}") from exc


def _load_dataset_from_path(
    path: Path,
    loader: Callable[[Path], DatasetProtocol] | None,
) -> DatasetProtocol:
    if loader is not None:
        return loader(path)
    if not path.exists():
        raise DatasetLoadError(f"Dataset snapshot not found at {path}")
    try:
        payload = json.loads(path.read_text())
    except json.JSONDecodeError as exc:
        raise DatasetLoadError(f"Failed to parse dataset snapshot at {path}") from exc

    metadata_section = payload.get("metadata")
    if metadata_section is None:
        metadata_section = payload

    parameter_data = payload.get("parameter_data", {})
    if "measureit" in metadata_section:
        metadata_container = metadata_section
    else:
        metadata_container = {"measureit": metadata_section}

    return _StaticDataset(metadata=metadata_container, parameter_data=parameter_data)


class _StaticDataset:
    """Simple dataset-like object for JSON snapshots loaded from disk."""

    def __init__(
        self,
        *,
        metadata: Mapping[str, Any],
        parameter_data: Mapping[str, Any] | None = None,
    ):
        if "measureit" not in metadata:
            raise MetadataError("Snapshot metadata must include 'measureit' key")
        self.metadata = metadata
        self._parameter_data = parameter_data or {}

    def get_parameter_data(self) -> Mapping[str, Any]:  # pragma: no cover - trivial
        return self._parameter_data


def as_plot_dataset(source: PlotContext | PlotDataset | DatasetProtocol) -> PlotDataset:
    """Coerce arbitrary dataset-like inputs into :class:`PlotDataset`."""

    if isinstance(source, PlotDataset):
        return source
    if isinstance(source, PlotContext):
        return source.dataset
    if hasattr(source, "metadata"):
        return PlotDataset(source)  # type: ignore[arg-type]
    raise TypeError("Object cannot be converted into PlotDataset")


def as_plot_context(source: PlotContext | PlotDataset | DatasetProtocol) -> PlotContext:
    """Return a :class:`PlotContext` for *source*."""

    if isinstance(source, PlotContext):
        return source
    return as_plot_dataset(source).to_context()


def follow_param_dataset_key(follow: FollowParamInfo) -> str:
    """Return a normalized dataset key for a follow parameter."""

    return normalize_param_key(follow.qualified_name)


def axis_dataset_key(axis: AxisInfo) -> str | None:
    """Return the dataset key used for the provided axis."""

    if axis.key:
        return normalize_param_key(axis.key)
    if axis.instrument:
        return normalize_param_key(f"{axis.instrument.name}.{axis.parameter}")
    if axis.parameter:
        return normalize_param_key(axis.parameter)
    return None
