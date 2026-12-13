"""Build the Orange unemployment exploration workflow from the benchmark series."""

from __future__ import annotations

import argparse
import csv
import logging
import os
from pathlib import Path

from AnyQt.QtWidgets import QApplication
from orangecanvas import config as canvas_config
from orangecanvas.registry import WidgetRegistry, cache
from orangecanvas.scheme import Scheme, SchemeLink, SchemeNode
from orangewidget.utils.filedialogs import RecentPath
from Orange.canvas.config import Config
from Orange.data import Table
from Orange.widgets.visualize.owboxplot import OWBoxPlot
from Orange.widgets.visualize.owdistributions import OWDistributions


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "ml" / "unemployment" / "vertical"
GOLD = OUT / "gold_chomage.csv"
SERIES = OUT / "benchmark_series.csv"
WORKFLOW = OUT / "chomage_beyond_numbers.ows"


def extract_series(source: Path = GOLD, destination: Path = SERIES) -> Path:
    with source.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    chosen = [
        row for row in rows
        if row["category"] == "Ensemble | National"
        and row["frequency"] == "quarterly"
        and "tranches" in row["indicator_key"]
    ]
    chosen.sort(key=lambda row: row["starts_on"])
    periods = [row["starts_on"] for row in chosen]
    expected = [f"{year}-{month:02d}-01" for year in range(2006, 2026) for month in (1, 4, 7, 10)]
    if len(chosen) != 80 or periods != expected:
        raise ValueError(f"Expected benchmark's 80 quarterly observations; got {len(chosen)}")
    if len({row["indicator_key"] for row in chosen}) != 1 or len({row["unit"] for row in chosen}) != 1:
        raise ValueError("Benchmark series is not homogeneous")
    destination.parent.mkdir(parents=True, exist_ok=True)
    fields = ["period", "value", "indicator", "category", "frequency", "unit"]
    with destination.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in chosen:
            writer.writerow({
                "period": row["starts_on"], "value": row["value"],
                "indicator": row["indicator_key"], "category": row["category"],
                "frequency": row["frequency"], "unit": row["unit"],
            })
    return destination


def build_workflow(output: Path = WORKFLOW) -> Path:
    extract_series()
    # Orange .tab schema makes the date readable and the benchmark value continuous.
    tab = SERIES.with_suffix(".tab")
    with SERIES.open(encoding="utf-8", newline="") as src, tab.open("w", encoding="utf-8", newline="") as dst:
        rows = list(csv.DictReader(src))
        dst.write("period\tvalue\tindicator\tcategory\tfrequency\tunit\n")
        dst.write("time\tcontinuous\tstring\tstring\tstring\tstring\n")
        dst.write("\t\tmeta\tmeta\tmeta\tmeta\n")
        writer = csv.writer(dst, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
        for row in rows:
            writer.writerow([row[k] for k in ["period", "value", "indicator", "category", "frequency", "unit"]])

    data = Table.from_file(str(tab))
    if len(data) != 80 or [var.name for var in data.domain.attributes] != ["period", "value"]:
        raise ValueError(f"Orange parsed unexpected benchmark schema: {data.domain}")
    if len(Table.from_file(str(GOLD))) != 6746 or not data.domain["period"].is_time:
        raise ValueError("Unexpected Gold row count or quarterly date type")
    value_var = data.domain["value"]
    if not value_var.is_continuous:
        raise ValueError("Orange did not parse value as continuous")

    app = QApplication.instance() or QApplication([])
    config = Config()
    canvas_config.set_default(config)
    config.init()
    registry = WidgetRegistry()
    config.widget_discovery(registry, cached_descriptions=cache.registry_cache()).run(config.widgets_entry_points())

    def widget(name: str, title: str, pos: tuple[float, float], props: dict | None = None) -> SchemeNode:
        node = SchemeNode(registry.widget(name), title=title, position=pos)
        if props is not None:
            node.properties = props
        return node

    def file_props(path: Path) -> dict:
        return {
            "controlAreaVisible": True,
            "recent_paths": [RecentPath(str(path.resolve()), "basedir", os.path.relpath(path, output.parent), path.stem)],
            "recent_urls": [], "sheet_names": {}, "source": 0, "url": "",
            "domain_editor": {}, "variables": [], "__version__": 2, "context_settings": [],
        }

    box_widget = OWBoxPlot()
    box_widget.set_data(data)
    box_widget.attribute = value_var
    distributions_widget = OWDistributions()
    distributions_widget.set_data(data)
    distributions_widget.var = value_var

    raw_file = widget("Orange.widgets.data.owfile.OWFile", "All Gold rows (6,746)", (80, 120), file_props(GOLD))
    raw_table = widget("Orange.widgets.data.owtable.OWTable", "Complete unemployment Gold", (680, 120))
    columns = widget("Orange.widgets.data.owselectcolumns.OWSelectAttributes", "Select Gold columns", (280, 120))
    rows = widget("Orange.widgets.data.owselectrows.OWSelectRows", "Filter Gold rows", (480, 120))
    series_file = widget("Orange.widgets.data.owfile.OWFile", "Benchmark series (80 quarters)", (80, 340), file_props(tab))
    series_table = widget("Orange.widgets.data.owtable.OWTable", "National quarterly observations", (300, 340))
    distributions = widget("Orange.widgets.visualize.owdistributions.OWDistributions", "Distribution of value", (520, 340), distributions_widget.settingsHandler.pack_data(distributions_widget))
    box = widget("Orange.widgets.visualize.owboxplot.OWBoxPlot", "Box Plot of value", (720, 340), box_widget.settingsHandler.pack_data(box_widget))
    scatter = widget("Orange.widgets.visualize.owscatterplot.OWScatterPlot", "Quarterly unemployment rate", (930, 340))
    scheme = Scheme(title="Beyond Numbers — chômage national trimestriel", description="Deux branches séparées : Gold complet et série benchmark nationale trimestrielle 2006–2025.")
    nodes = [raw_file, columns, rows, raw_table, series_file, series_table, distributions, box, scatter]
    for node in nodes:
        scheme.add_node(node)

    def connect(source: SchemeNode, out_name: str, sink: SchemeNode, in_name: str) -> None:
        out_channel = next(c for c in source.description.outputs if c.name == out_name)
        in_channel = next(c for c in sink.description.inputs if c.name == in_name)
        scheme.add_link(SchemeLink(source, out_channel, sink, in_channel))

    connect(raw_file, "Data", columns, "Data")
    connect(columns, "Data", rows, "Data")
    connect(rows, "Matching Data", raw_table, "Data")
    connect(series_file, "Data", series_table, "Data")
    connect(series_file, "Data", distributions, "Data")
    connect(series_file, "Data", box, "Data")
    connect(series_file, "Data", scatter, "Data")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("wb") as stream:
        logger = logging.getLogger("orangecanvas.scheme.readwrite")
        old = logger.level
        try:
            logger.setLevel(logging.CRITICAL)
            scheme.save_to(stream, pickle_fallback=True)
        finally:
            logger.setLevel(old)
    app.quit()
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=WORKFLOW)
    print(build_workflow(parser.parse_args().output))
