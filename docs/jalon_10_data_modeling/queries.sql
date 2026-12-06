-- Par région, entreprises déclarantes CNSS 2022 (effectif, entreprises).
SELECT geography, value, unit, resource_id, source_row
FROM gold.v_compare_region_sector
WHERE indicator LIKE 'Entreprises déclarantes affiliées à la CNSS%'
  AND starts_on = DATE '2022-01-01' AND geography IS NOT NULL
ORDER BY value DESC;

-- Séries HCP chômage : choisir un indicateur, une fréquence et un axe précis.
SELECT indicator, starts_on, category, value, unit, resource_id, source_locator
FROM gold.v_series_time
WHERE domain = 'HCP_Chomage' AND indicator = $1
ORDER BY starts_on, category;

-- Masse salariale et salariés CNSS restent par ressource et en MAD/personnes.
SELECT indicator, starts_on, value, unit, resource_id, source_locator
FROM gold.v_observation
WHERE domain = 'CNSS' AND indicator ILIKE '%salariale%'
ORDER BY starts_on, resource_id;
