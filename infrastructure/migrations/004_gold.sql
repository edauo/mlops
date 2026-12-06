CREATE SCHEMA IF NOT EXISTS gold;

CREATE TABLE gold.dim_period (
    period_key text PRIMARY KEY,
    frequency text NOT NULL,
    starts_on date NOT NULL,
    ends_on date NOT NULL,
    CHECK (ends_on >= starts_on),
    UNIQUE (frequency, starts_on, ends_on)
);

CREATE TABLE gold.dim_source (
    source_key text PRIMARY KEY,
    dataset_id uuid NOT NULL,
    resource_id uuid NOT NULL,
    source_url text NOT NULL CHECK (source_url ~ '^https://(www\.)?data\.gov\.ma/'),
    file_path text NOT NULL,
    sha256 text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    sheet_name text NOT NULL,
    retrieved_at timestamptz NOT NULL DEFAULT '2026-12-04 00:00:00+00'
);

CREATE TABLE gold.dim_indicator (
    indicator_key text PRIMARY KEY,
    label text NOT NULL,
    domain text NOT NULL,
    unit text,
    definition text,
    measure_type text NOT NULL,
    aggregation text NOT NULL,
    review_status text NOT NULL CHECK (review_status IN ('CANDIDATE', 'REVIEW')),
    periodicity text,
    base_year integer,
    geography_scope text,
    population_scope text
);

CREATE TABLE gold.dim_geography (
    geography_key text PRIMARY KEY,
    label text NOT NULL,
    level text NOT NULL,
    scheme text NOT NULL,
    parent_key text
);

CREATE TABLE gold.dim_sector (
    sector_key text PRIMARY KEY,
    label text NOT NULL,
    scheme text NOT NULL
);

CREATE TABLE gold.dim_category (
    category_key text PRIMARY KEY,
    label text NOT NULL,
    dimension_name text NOT NULL,
    scheme text NOT NULL
);

CREATE TABLE gold.fact_observation (
    fact_key text PRIMARY KEY,
    domain text NOT NULL,
    grain_key text NOT NULL,
    period_key text NOT NULL REFERENCES gold.dim_period,
    indicator_key text NOT NULL REFERENCES gold.dim_indicator,
    source_key text NOT NULL REFERENCES gold.dim_source,
    geography_key text REFERENCES gold.dim_geography,
    sector_key text REFERENCES gold.dim_sector,
    category_key text REFERENCES gold.dim_category,
    value numeric NOT NULL,
    value_raw text NOT NULL,
    unit text,
    source_row integer,
    source_locator text NOT NULL,
    UNIQUE (source_key, grain_key)
);

CREATE TABLE gold.stg_silver_inventory (
    table_id text PRIMARY KEY,
    domain text NOT NULL,
    source_file text NOT NULL,
    sheet_name text NOT NULL,
    source_sha256 text NOT NULL,
    resource_id uuid,
    dataset_id uuid,
    source_url text,
    silver_path text,
    row_count bigint NOT NULL,
    parse_status text NOT NULL,
    publication_status text NOT NULL,
    exclusion_reason text
);

CREATE TABLE gold.exclusion (
    exclusion_key text PRIMARY KEY,
    artifact text NOT NULL,
    source_resource_id text,
    reason text NOT NULL,
    disposition text NOT NULL
);

CREATE INDEX fact_observation_period_indicator_idx ON gold.fact_observation(period_key, indicator_key);
CREATE INDEX fact_observation_domain_idx ON gold.fact_observation(domain, period_key);

CREATE VIEW gold.v_observation AS
SELECT f.fact_key, f.domain, f.grain_key, p.frequency, p.starts_on, p.ends_on,
       i.indicator_key, i.label AS indicator, i.measure_type, i.aggregation,
       f.value, f.value_raw, COALESCE(f.unit, i.unit) AS unit,
       g.label AS geography, g.level AS geography_level, g.scheme AS geography_scheme,
       s.label AS sector, s.scheme AS sector_scheme,
       c.label AS category, c.dimension_name AS category_dimension, src.resource_id,
       src.dataset_id, src.source_url, src.file_path, src.sha256, src.sheet_name,
       f.source_row, f.source_locator, i.review_status
FROM gold.fact_observation f
JOIN gold.dim_period p USING (period_key)
JOIN gold.dim_indicator i USING (indicator_key)
JOIN gold.dim_source src USING (source_key)
LEFT JOIN gold.dim_geography g USING (geography_key)
LEFT JOIN gold.dim_sector s USING (sector_key)
LEFT JOIN gold.dim_category c USING (category_key)
WHERE i.review_status = 'CANDIDATE';

CREATE VIEW gold.v_series_time AS SELECT * FROM gold.v_observation;
CREATE VIEW gold.v_compare_region_sector AS SELECT * FROM gold.v_observation
WHERE geography IS NOT NULL OR sector IS NOT NULL;

GRANT USAGE ON SCHEMA gold TO mei_reader, mei_writer;
GRANT SELECT ON ALL TABLES IN SCHEMA gold TO mei_reader, mei_writer;
GRANT INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA gold TO mei_writer;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA gold TO mei_writer;
