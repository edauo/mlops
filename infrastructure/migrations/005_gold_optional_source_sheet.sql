-- A data.gov.ma resource can be a CSV or another non-workbook format without a sheet.
-- Preserve that absence as SQL NULL instead of fabricating a sheet label.
ALTER TABLE gold.dim_source
    ALTER COLUMN sheet_name DROP NOT NULL;
