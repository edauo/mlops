# Construction integration

## Scope and execution

This isolated pipeline reads only `data/raw/Construction/` and the official-resource rows in `data/raw/download_manifest.csv`. It checks each raw SHA-256 against the manifest and rejects source URLs outside `https://data.gov.ma/`. It writes only under `data/processed/construction_integration/`.

```powershell
python -m app.data_pipeline.parsers.construction --build
```

The parser does not call the shared Gold build, database, API, DVC, or containers. It does not edit Raw. The source Gold contract in `app/data_pipeline/gold.py` was inspected and left unchanged.

## Specialized families

| Family | Grain and normalization | Gold decision |
| --- | --- | --- |
| Agglomeration/regional construction costs | Annual; region, locality, building type, standing, trade; source unit DH | Candidate where numeric and nonnegative |
| Construction cost indices | Annual; same native dimensions; index points, source base year 2017 | Candidate where numeric and positive |
| Material prices | Annual; region/locality, trade, activity, product, variety; DH per stated variety unit where present | Candidate; `T1` prices are distinct from index tables |
| Material price indices | Annual; separate `T2` variety and `T3` product grains; index points, base year 2005 | Candidate; overlapping T3 activity/trade rollups are excluded |
| BTP sector indicators | Source-defined label and native measure/unit | Legacy 2005–2010 rows can be candidates; 2010–15 average and 2015/16–2019/20 fiscal spans remain REVIEW |

Source values such as “Non disponible” and zero-valued construction indices are recorded as anomalies and omitted from Gold candidates. Exact duplicate source files are not re-published; semantically exact duplicate observations are collapsed to one candidate with all copies retained in Silver and listed in the anomaly report. Conflicting values at the same semantic grain are quarantined.

## Gold handoff

`construction_gold_candidates.csv.gz` carries the existing model's domain, source key, indicator key, annual period bounds, unit, native dimensions, measure/aggregation type, source row/cell and source locator. A Gold adapter should:

1. Load only rows with `status=CANDIDATE` and verify `source_key` against the manifest.
2. Create `dim_source` from `resource_id`, `dataset_id`, `source_url`, `source_file`, `sha256`, and `source_sheet`.
3. Map `indicator_key`, `indicator_label`, `unit`, `measure_type`, `aggregation`, `frequency`, and `base_year` to `dim_indicator`.
4. Map `period`, `period_start`, and `period_end` to the annual row of `dim_period`.
5. Preserve region/locality/building type/standing/trade/activity/product/variety/weighting scheme as native geography or category dimensions. Do not aggregate the different material baskets or add localities to regional totals.
6. Set each fact's `source_locator` to the exact sheet and cell already supplied; publish only after uniqueness and foreign-key checks pass.

This task deliberately does not edit `gold.py` or perform a database load.

## Feature engineering candidates

- Annual price and index percentage change and multi-year CAGR, within the same indicator, locality, product/variety and basket.
- Regional or locality price spreads where unit and grain match exactly.
- Compare construction cost and cost-index changes at a shared native grain; never compare their absolute levels.
- Use item price movements as inputs to a future project budget model only after supplying quantities, basket weights and comparable physical units. The source data alone does not establish cost per square metre or project-specific material consumption.
- Keep the older/current weighting schemes and index base years separate. Do not interpolate absent fiscal years into calendar years.

## Local reports

Generated coverage, cell-level provenance, and anomaly reports are saved beside the two compressed data products in `data/processed/construction_integration/`. They are intentionally excluded from the commit; refer to `coverage.json`, `sheet_coverage.csv`, `provenance_manifest.jsonl`, and `anomalies.json` at that local path.
