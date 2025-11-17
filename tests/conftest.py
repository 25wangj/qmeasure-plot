import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if SRC.exists():
    sys.path.insert(0, str(SRC))

try:
    import plotly  # noqa: F401
except ImportError:  # pragma: no cover - shim for test environment
    plotly = types.ModuleType("plotly")
    go = types.ModuleType("plotly.graph_objects")

    class Figure:
        def __init__(self, data=None, layout=None):
            self.data = list(data or [])
            self.layout = dict(layout or {})

        def add_trace(self, trace, row=None, col=None):
            item = dict(trace)
            if row is not None or col is not None:
                item.setdefault("subplot", (row, col))
            self.data.append(item)

        def update_layout(self, **kwargs):
            self.layout.update(kwargs)

        def update_xaxes(self, title_text=None, row=None, col=None):
            axes = self.layout.setdefault("xaxes", [])
            axes.append({"title": title_text, "row": row, "col": col})

        def update_yaxes(self, title_text=None, row=None, col=None):
            axes = self.layout.setdefault("yaxes", [])
            axes.append({"title": title_text, "row": row, "col": col})

        def to_plotly_json(self):
            return {"data": self.data, "layout": self.layout}

    def Scatter(**kwargs):
        trace = {"type": "scatter"}
        trace.update(kwargs)
        return trace

    def Heatmap(**kwargs):
        trace = {"type": "heatmap"}
        trace.update(kwargs)
        return trace

    go.Figure = Figure
    go.Scatter = Scatter
    go.Heatmap = Heatmap
    plotly.graph_objects = go

    subplots = types.ModuleType("plotly.subplots")

    def make_subplots(**kwargs):
        fig = Figure()
        fig.layout.setdefault("subplots", kwargs)
        return fig

    subplots.make_subplots = make_subplots

    sys.modules.setdefault("plotly", plotly)
    sys.modules.setdefault("plotly.graph_objects", go)
    sys.modules.setdefault("plotly.subplots", subplots)
