import os
from pathlib import Path

from scripts.run_h2o_inflation_automl import h2o_ice_path


def test_h2o_ice_path_is_absolute_and_exists(tmp_path):
    ice_root = tmp_path / "runtime cache with spaces"
    ice_root.mkdir()

    result = h2o_ice_path(ice_root)

    assert Path(result).is_absolute()
    assert Path(result).exists()
    if os.name == "nt":
        assert " " not in result
