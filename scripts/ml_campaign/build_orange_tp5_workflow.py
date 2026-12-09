"""Build an Orange low-code workflow over prepared train/validation splits."""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import pandas as pd
from AnyQt.QtWidgets import QApplication
from orangecanvas import config as canvas_config
from orangecanvas.registry import WidgetRegistry, cache
from orangecanvas.scheme import Scheme, SchemeLink, SchemeNode
from orangewidget.utils.filedialogs import RecentPath
from Orange.canvas.config import Config


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SPLITS = ROOT / "work" / "mlops" / "automl-demo" / "inflation-national"
DEFAULT_OUTPUT = ROOT / "work" / "mlops" / "automl-demo" / "orange-tp5" / "inflation-validation.ows"


def build_workflow(split_dir: Path, output: Path) -> Path:
    manifest_path = split_dir / "split_manifest.json"
    train_csv = split_dir / "train.csv"
    validation_csv = split_dir / "validation.csv"
    if not manifest_path.is_file() or not train_csv.is_file() or not validation_csv.is_file():
        raise FileNotFoundError("Prepared split manifest, train.csv and validation.csv are required")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("source_provider") != "data.gov.ma":
        raise ValueError("Only splits derived from data.gov.ma-certified Gold may be used")
    target = manifest["target_column"]
    features = manifest["feature_columns"]
    period = manifest["period_column"]
    output.parent.mkdir(parents=True, exist_ok=True)

    def write_orange_table(source: Path, destination: Path) -> None:
        frame = pd.read_csv(source)
        columns = [period, *features, target]
        if set(frame.columns) != set(columns):
            raise ValueError(f"Unexpected Orange split schema in {source.name}")
        frame = frame[columns]
        with destination.open("w", encoding="utf-8", newline="") as stream:
            stream.write("\t".join(columns) + "\n")
            stream.write("\t".join(["string", *("continuous" for _ in features), "continuous"]) + "\n")
            stream.write("\t".join(["meta", *("" for _ in features), "class"]) + "\n")
            frame.to_csv(stream, sep="\t", index=False, header=False, quoting=1)

    train_path = (output.parent / "train.tab").resolve()
    validation_path = (output.parent / "validation.tab").resolve()
    write_orange_table(train_csv, train_path)
    write_orange_table(validation_csv, validation_path)

    app = QApplication.instance() or QApplication([])
    config = Config()
    canvas_config.set_default(config)
    config.init()
    registry = WidgetRegistry()
    config.widget_discovery(registry, cached_descriptions=cache.registry_cache()).run(
        config.widgets_entry_points()
    )

    def widget(qualified_name: str, title: str, position: tuple[float, float], properties=None):
        node = SchemeNode(registry.widget(qualified_name), title=title, position=position)
        if properties is not None:
            node.properties = properties
        return node

    def file_properties(path: Path) -> dict:
        return {
            "controlAreaVisible": True,
            "recent_paths": [RecentPath(str(path), "", path.name, path.stem)],
            "recent_urls": [], "savedWidgetGeometry": None, "sheet_names": {},
            "source": 0, "url": "", "domain_editor": {}, "variables": [],
            "__version__": 2, "context_settings": [],
        }

    train = widget(
        "Orange.widgets.data.owfile.OWFile", "Gold-derived train split", (100.0, 140.0),
        file_properties(train_path),
    )
    validation = widget(
        "Orange.widgets.data.owfile.OWFile", "Chronological validation split", (100.0, 340.0),
        file_properties(validation_path),
    )
    learner = widget(
        "Orange.widgets.model.owlinearregression.OWLinearRegression",
        "Linear regression candidate", (390.0, 140.0),
    )
    scoring = widget(
        "Orange.widgets.evaluate.owtestandscore.OWTestAndScore",
        "Train → validation (chronological)", (700.0, 250.0),
    )

    scheme = Scheme(title="Beyond Numbers - TP5 Orange chronological validation")
    for node in (train, validation, learner, scoring):
        scheme.add_node(node)

    def connect(source, source_output: str, sink, sink_input: str):
        source_channel = next(channel for channel in source.description.outputs if channel.name == source_output)
        sink_channel = next(channel for channel in sink.description.inputs if channel.name == sink_input)
        scheme.add_link(SchemeLink(source, source_channel, sink, sink_channel))

    connect(train, "Data", scoring, "Data")
    connect(validation, "Data", scoring, "Test Data")
    connect(learner, "Learner", scoring, "Learner")

    with output.open("wb") as stream:
        logger = logging.getLogger("orangecanvas.scheme.readwrite")
        previous_level = logger.level
        try:
            logger.setLevel(logging.CRITICAL)
            scheme.save_to(stream, pickle_fallback=True)
        finally:
            logger.setLevel(previous_level)
    app.quit()
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--splits", type=Path, default=DEFAULT_SPLITS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    print(build_workflow(args.splits, args.output))


if __name__ == "__main__":
    main()
