"""The Orange unemployment workflow must load each dataset from the right file.

The node settings are pickled by Orange; a stub unpickler reads them without
importing Orange (which lives in a separate Python 3.12 environment).
"""

import base64
import io
import pickle
import xml.etree.ElementTree as ET
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[1] / "reports/ml/unemployment/vertical/chomage_beyond_numbers.ows"


class _RecentPath:
    def __setstate__(self, state):
        self.__dict__.update(state)


class _Unpickler(pickle.Unpickler):
    def find_class(self, module, name):
        if (module, name) == ("orangewidget.utils.filedialogs", "RecentPath"):
            return _RecentPath
        raise pickle.UnpicklingError(f"unexpected class {module}.{name}")


def _file_widgets() -> dict[str, list]:
    tree = ET.parse(WORKFLOW)
    titles = {node.get("id"): node.get("title") for node in tree.iter("node")
              if node.get("name") == "File"}
    widgets = {}
    for props in tree.iter("properties"):
        if props.get("node_id") in titles:
            assert props.get("format") == "pickle"
            settings = _Unpickler(io.BytesIO(base64.b64decode(props.text))).load()
            widgets[titles[props.get("node_id")]] = settings["recent_paths"]
    return widgets


def test_each_file_widget_points_to_its_own_dataset_by_relative_path():
    widgets = _file_widgets()
    expected = {"Benchmark series (80 quarters)": "benchmark_series.tab",
                "All Gold rows (6,746)": "gold_chomage.csv"}
    assert set(widgets) == set(expected)
    for title, filename in expected.items():
        first = widgets[title][0]
        # Orange resolves prefix="basedir" + relpath against the workflow folder
        # before the absolute path, so the workflow works from any checkout.
        assert first.prefix == "basedir", title
        assert first.relpath == filename, title
        assert Path(first.abspath).name == filename, title


def test_benchmark_branch_reads_the_benchmark_file():
    tree = ET.parse(WORKFLOW)
    ids = {node.get("title"): node.get("id") for node in tree.iter("node")}
    sinks = {link.get("sink_node_id") for link in tree.iter("link")
             if link.get("source_node_id") == ids["Benchmark series (80 quarters)"]}
    assert sinks == {ids["National quarterly observations"], ids["Distribution of value"],
                     ids["Box Plot of value"], ids["Quarterly unemployment rate"]}
