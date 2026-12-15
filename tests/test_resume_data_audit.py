import pytest

from scripts.resume_data_audit import RAW, header_candidate, normalized_cell, raw_files


def test_explicit_missing_and_numeric_cells_keep_distinct_states():
    assert normalized_cell("") == ("", "MISSING_BLANK")
    assert normalized_cell("N/D") == ("N/D", "TEXT")
    assert normalized_cell("1 234,50") == ("1234.5", "NUMERIC")
    assert normalized_cell(0) == ("0", "NUMERIC")


def test_year_matrix_with_title_is_detected_without_editing_headers():
    rows = [
        ["Titre de série", None, None],
        ["Région", 2020.0, 2021.0],
        ["Nord", 1.2, 1.4],
    ]
    assert header_candidate(rows) == (1, "year_matrix")


@pytest.mark.requires_local_data("data/raw/download_manifest.csv")
def test_manifest_is_not_counted_as_a_business_file():
    paths = raw_files()
    assert paths
    assert all(p.name != "download_manifest.csv" for p in paths)
    assert all(p.parent != RAW for p in paths)
