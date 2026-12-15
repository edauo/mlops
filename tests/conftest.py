"""Shared pytest configuration.

Tests marked ``requires_local_data(*paths)`` read DVC-tracked or gitignored data
(``data/raw``, ``data/processed``) that only exists on a workstation where the
pipeline has run. They are skipped, with the missing path as reason, when that
data is absent (for example on a CI runner). Set ``MEI_REQUIRE_LOCAL_DATA=1`` to
turn the skip into a failure, so a workstation run cannot silently skip them.
"""

import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "requires_local_data(*paths): needs DVC/gitignored data at these repo-relative paths",
    )


def pytest_collection_modifyitems(config, items):
    strict = os.environ.get("MEI_REQUIRE_LOCAL_DATA") == "1"
    for item in items:
        for marker in item.iter_markers("requires_local_data"):
            missing = [path for path in marker.args if not (ROOT / path).exists()]
            if not missing:
                continue
            reason = "local data absent: " + ", ".join(missing)
            if strict:
                raise pytest.UsageError(f"{item.nodeid}: {reason} (MEI_REQUIRE_LOCAL_DATA=1)")
            item.add_marker(pytest.mark.skip(reason=reason))
