CREATE TABLE region (
    code text PRIMARY KEY,
    label text NOT NULL CHECK (length(trim(label)) > 0)
);

CREATE TABLE sector (
    code text PRIMARY KEY,
    label text NOT NULL CHECK (length(trim(label)) > 0)
);

CREATE TABLE observation_period (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    grain text NOT NULL CHECK (grain IN ('year', 'month', 'quarter')),
    starts_on date NOT NULL,
    UNIQUE (grain, starts_on),
    CHECK (extract(day FROM starts_on) = 1),
    CHECK (grain <> 'year' OR extract(month FROM starts_on) = 1),
    CHECK (grain <> 'quarter' OR extract(month FROM starts_on) IN (1, 4, 7, 10))
);

CREATE TABLE indicator (
    code text PRIMARY KEY,
    label text NOT NULL,
    unit text NOT NULL,
    definition text NOT NULL
);

CREATE TABLE source_resource (
    id uuid PRIMARY KEY,
    dataset_id uuid NOT NULL,
    catalog_url text NOT NULL CHECK (catalog_url ~ '^https://(www\.)?data\.gov\.ma/'),
    resource_url text NOT NULL CHECK (resource_url ~ '^https://(www\.)?data\.gov\.ma/'),
    producer text NOT NULL,
    license text NOT NULL
);

CREATE TABLE dataset_version (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_resource_id uuid NOT NULL REFERENCES source_resource(id),
    sha256 text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    size_bytes bigint NOT NULL CHECK (size_bytes > 0),
    retrieved_at timestamptz NOT NULL,
    transform_version text NOT NULL CHECK (length(trim(transform_version)) > 0),
    UNIQUE (source_resource_id, sha256, transform_version)
);

CREATE TABLE observation (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    dataset_version_id bigint NOT NULL REFERENCES dataset_version(id),
    indicator_code text NOT NULL REFERENCES indicator(code),
    period_id bigint NOT NULL REFERENCES observation_period(id),
    region_code text REFERENCES region(code),
    sector_code text REFERENCES sector(code),
    status text NOT NULL CHECK (status IN ('observed', 'missing', 'suppressed')),
    value numeric,
    source_locator text NOT NULL CHECK (length(trim(source_locator)) > 0),
    CHECK ((status = 'observed') = (value IS NOT NULL)),
    CONSTRAINT observation_grain_key UNIQUE NULLS NOT DISTINCT
        (dataset_version_id, indicator_code, period_id, region_code, sector_code)
);

CREATE INDEX observation_indicator_period_idx ON observation (indicator_code, period_id);
