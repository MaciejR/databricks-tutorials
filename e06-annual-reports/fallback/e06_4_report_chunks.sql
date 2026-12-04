-- E6 step 5a: one chunk per report page, change data feed on (the index syncs from it).
-- Run in the SQL editor on the SQL warehouse.

CREATE OR REPLACE TABLE workspace.charity_lens.gold_report_chunks
  TBLPROPERTIES (delta.enableChangeDataFeed = true)
AS
WITH pages AS (
  SELECT
    file_name,
    page_number,
    concat_ws('\n', collect_list(content)) AS chunk_text
  FROM workspace.charity_lens.bronze_report_pages
  GROUP BY file_name, page_number
)
SELECT
  concat(file_name, '#p', lpad(cast(page_number AS STRING), 3, '0')) AS chunk_id,
  file_name,
  page_number,
  chunk_text
FROM pages
WHERE length(chunk_text) >= 20;

-- Check (expected: 147 rows, 5 files, shortest 21, longest 4142 characters).
SELECT
  count(*)                  AS row_count,
  count(DISTINCT file_name) AS distinct_files,
  min(length(chunk_text))   AS shortest_chunk,
  max(length(chunk_text))   AS longest_chunk
FROM workspace.charity_lens.gold_report_chunks;

SHOW TBLPROPERTIES workspace.charity_lens.gold_report_chunks;  -- delta.enableChangeDataFeed = true
