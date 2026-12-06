import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook, load_workbook

from app.data_pipeline.parsers.construction import reconcile_candidates
from app.data_pipeline.parsers.construction_common import normalize_region, number
from app.data_pipeline.parsers.construction_materials import parse_material_sheet, sheet_geography


class ConstructionParserTests(unittest.TestCase):
    def test_numeric_markers_remain_missing(self):
        self.assertIsNone(number("Non disponible"))
        self.assertIsNone(number("—"))
        self.assertEqual(number("12,5"), 12.5)

    def test_region_and_sheet_geography_are_normalized(self):
        self.assertEqual(normalize_region("Béni Mellal-Khénifra"), "Béni Mellal-Khénifra")
        self.assertEqual(sheet_geography("T1 BKH PNM", "", ""),
                         ("region", "Béni Mellal-Khénifra", ""))
        self.assertEqual(sheet_geography("T1 CASABLANCA", "Casablanca-Settat", ""),
                         ("province_or_prefecture", "Casablanca-Settat", "Casablanca"))

    def test_material_parser_carries_merged_dimensions_and_cell_lineage(self):
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "T1 CASABLANCA"
        sheet.append(["Prix moyens des matériaux de construction - région Casablanca-Settat"])
        sheet.append(["Corps", "Activité", "Produit", "Variété", "Prix moyens TTC (DH)"])
        sheet.append([None, None, None, None, 2005, 2006, 2007, 2008, 2009])
        sheet.append(["Gros œuvre", "Ciment", "Ciment", "CPJ 35 (tonne)", 10, 11, 12, 13, 14])
        sheet.append([None, None, None, "CPJ 45 (tonne)", 15, 16, 17, 18, 19])
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "construction.xlsx"
            workbook.save(path)
            loaded = load_workbook(path, read_only=True, data_only=True)
            source = {"resource_id": "resource", "dataset_id": "dataset", "source_url": "https://data.gov.ma/x",
                      "source_file": "data/raw/Construction/example.xlsx", "sha256": "a" * 64,
                      "source_title": "Prix région Casablanca-Settat"}
            records, summary = parse_material_sheet(path, loaded.active, source)
            loaded.close()
        self.assertEqual(len(records), 10)
        self.assertEqual(records[0]["source_cell"], "E4")
        self.assertEqual(records[-1]["source_cell"], "I5")
        self.assertEqual(records[-1]["trade"], "Gros œuvre")
        self.assertEqual(records[-1]["product"], "Ciment")
        self.assertEqual(records[-1]["unit"], "DH/tonne")
        self.assertEqual(summary["region"], "Casablanca-Settat")

    def test_gold_reconciliation_separates_indicator_identity_and_quarantines_conflicts(self):
        common = {"indicator_code": "sector", "period": "2010", "unit": "count",
                  "region": "National", "locality": "", "agglomeration": "", "building_type": "",
                  "standing": "", "trade": "", "activity": "", "product": "", "variety": "",
                  "weighting_scheme": "", "status": "CANDIDATE", "source_status": "CANDIDATE",
                  "value": 1, "resource_id": "r1", "source_title": "source", "source_cell": "B3"}
        rows = [dict(common, indicator="Imports", value=1), dict(common, indicator="Sales", value=2)]
        candidates, anomalies = reconcile_candidates(rows)
        self.assertEqual(len(candidates), 2)
        self.assertEqual(anomalies, [])
        rows = [dict(common, indicator="Same", value=1), dict(common, indicator="Same", value=2)]
        candidates, anomalies = reconcile_candidates(rows)
        self.assertEqual(candidates, [])
        self.assertEqual(anomalies[0]["type"], "CONFLICTING_GRAIN_VALUES")
        self.assertTrue(all(row["status"] == "REVIEW" for row in rows))


if __name__ == "__main__":
    unittest.main()
