GRANT SELECT ON ALL TABLES IN SCHEMA public TO mei_reader;

GRANT SELECT, INSERT, UPDATE, REFERENCES
ON region, sector, observation_period, indicator, source_resource,
   dataset_version, observation, pipeline_run, data_quality_result
TO mei_writer;

GRANT SELECT ON fact_economic_indicator TO mei_reader, mei_writer;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO mei_writer;
