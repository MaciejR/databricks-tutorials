-- E6 step 2: parse the five PDFs into one row per page element.
-- Run in the SQL editor on the SQL warehouse. This is the statement pair Genie Code ran in our recording.
-- Input: the PDFs in /Volumes/workspace/charity_lens/raw/reports/ (see ../ATTRIBUTION.md; download them yourself).

-- Create the bronze table once; re-runs skip files already parsed.
CREATE TABLE IF NOT EXISTS workspace.charity_lens.bronze_report_pages (
  file_name    STRING COMMENT 'Source PDF file name from /Volumes/workspace/charity_lens/raw/reports/',
  page_number  INT    COMMENT '1-based page number the element appears on',
  element_type STRING COMMENT 'Parsed element type (text, table, figure, title, section_header, ...)',
  content      STRING COMMENT 'Extracted element content (HTML for table elements)',
  confidence   DOUBLE COMMENT 'ai_parse_document confidence score, 0 to 1'
);

-- Parse each PDF not already in the table, and insert one row per element.
INSERT INTO workspace.charity_lens.bronze_report_pages
  (file_name, page_number, element_type, content, confidence)
WITH files_to_parse AS (
  SELECT
    _metadata.file_name AS file_name,
    content
  FROM READ_FILES(
    '/Volumes/workspace/charity_lens/raw/reports/',
    format => 'binaryFile'
  )
  -- PDFs only: skips ATTRIBUTION.md and any other non-PDF file.
  WHERE lower(_metadata.file_name) LIKE '%.pdf'
    AND _metadata.file_name NOT IN (
      SELECT file_name FROM workspace.charity_lens.bronze_report_pages
    )
),
parsed_once AS (
  -- Each file is parsed exactly once here; the rest of the query only
  -- flattens the stored VARIANT result, never re-invokes the parser.
  SELECT
    file_name,
    ai_parse_document(
      content,
      MAP(
        'version', '2.0',                -- pin output schema v2.0
        'descriptionElementTypes', ''    -- figure descriptions off (cheaper)
      )
    ) AS parsed
  FROM files_to_parse
),
elements AS (
  SELECT
    file_name,
    element
  FROM parsed_once
  LATERAL VIEW OUTER explode(
    try_cast(parsed:document:elements AS ARRAY<VARIANT>)
  ) e AS element
  -- Keep only documents that parsed fully (no page-level errors).
  WHERE is_variant_null(parsed:error_status)
)
SELECT
  file_name,
  try_cast(element:bbox[0]:page_id AS INT) + 1 AS page_number,  -- page_id is 0-based
  try_cast(element:type AS STRING)                              AS element_type,
  try_cast(element:content AS STRING)                           AS content,
  try_cast(element:confidence AS DOUBLE)                         AS confidence
FROM elements;

-- Check: pages and elements per report (expected 17/81, 22/128, 46/309, 52/345, 12/130; 993 elements in total).
SELECT
  file_name,
  COUNT(DISTINCT page_number) AS pages,
  COUNT(*) AS elements
FROM workspace.charity_lens.bronze_report_pages
GROUP BY file_name
ORDER BY file_name;
