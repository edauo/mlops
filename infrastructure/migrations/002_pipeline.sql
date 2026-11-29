CREATE TABLE pipeline_run (
    id uuid PRIMARY KEY,
    source_resource_id uuid NOT NULL REFERENCES source_resource(id),
    dataset_version_id bigint REFERENCES dataset_version(id),
    started_at timestamptz NOT NULL,
    ended_at timestamptz NOT NULL CHECK (ended_at >= started_at),
    status text NOT NULL CHECK (status IN ('PASS', 'WARNING', 'FAIL')),
    files_processed integer NOT NULL CHECK (files_processed >= 0),
    rows_extracted integer NOT NULL CHECK (rows_extracted >= 0),
    rows_validated integer NOT NULL CHECK (rows_validated BETWEEN 0 AND rows_extracted),
    rows_rejected integer NOT NULL CHECK (rows_rejected BETWEEN 0 AND rows_extracted),
    rows_loaded integer NOT NULL CHECK (rows_loaded BETWEEN 0 AND rows_validated),
    error_code text,
    CHECK ((status = 'FAIL') = (error_code IS NOT NULL))
);

CREATE TABLE data_quality_result (
    run_id uuid NOT NULL REFERENCES pipeline_run(id),
    rule text NOT NULL,
    status text NOT NULL CHECK (status IN ('PASS', 'WARNING', 'FAIL')),
    detail text NOT NULL,
    PRIMARY KEY (run_id, rule)
);

CREATE INDEX pipeline_run_source_started_idx ON pipeline_run (source_resource_id, started_at DESC);

CREATE VIEW fact_economic_indicator AS
SELECT o.id, o.dataset_version_id, o.indicator_code, i.label AS indicator_label,
       o.period_id, p.grain, p.starts_on, o.region_code, r.label AS region_label,
       o.sector_code, se.label AS sector_label, o.status, o.value, i.unit,
       o.source_locator, s.id AS source_resource_id, s.catalog_url, s.resource_url,
       s.producer, s.license, v.sha256, v.transform_version, quality.status AS quality_status
FROM observation o
JOIN observation_period p ON p.id = o.period_id
JOIN indicator i ON i.code = o.indicator_code
JOIN dataset_version v ON v.id = o.dataset_version_id
JOIN source_resource s ON s.id = v.source_resource_id
LEFT JOIN region r ON r.code = o.region_code
LEFT JOIN sector se ON se.code = o.sector_code
JOIN LATERAL (
    SELECT pr.status FROM pipeline_run pr
    WHERE pr.dataset_version_id = v.id AND pr.status IN ('PASS', 'WARNING')
    ORDER BY pr.ended_at DESC, pr.id DESC LIMIT 1
) quality ON true;

CREATE INDEX pipeline_run_version_ended_idx ON pipeline_run (dataset_version_id, ended_at DESC);
