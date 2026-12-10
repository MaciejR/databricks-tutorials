CREATE TABLE IF NOT EXISTS workspace.charity_lens.agent_health (
  trace_id STRING COMMENT 'Trace id in the Episode 9 trace tables',
  trace_time TIMESTAMP COMMENT 'When the question was asked (UTC)',
  citations INT COMMENT 'Number of [file, p. N] citations in the answer',
  cited_pages_exist STRING COMMENT 'yes / no / no citation: every cited page is a real page of that report',
  cites_or_abstains STRING COMMENT 'yes / no: the answer cites a page, names the register, or says Not in the reports.',
  checked_at TIMESTAMP COMMENT 'When the check ran')
COMMENT 'Episode 9: a standing check. Two code scorers over every agent trace, one row per trace. Verdicts only, no answer text.';

MERGE INTO workspace.charity_lens.agent_health AS h
USING (
  WITH pages AS (
    SELECT * FROM VALUES
      ('wmau_annual_report_2019-20.pdf', 17), ('wmca_annual_report_2025.pdf', 22),
      ('wmf_annual_report_2024-25.pdf', 46), ('wmpl_raport_zarzadu_2025.pdf', 52),
      ('wmuk_annual_review_2015-16.pdf', 12) AS p(file_name, last_page)
  ),
  roots AS (
    SELECT trace_id, time AS trace_time,
           variant_get(attributes, '$["mlflow.spanOutputs"]', 'string') AS answer
    FROM workspace.charity_lens.agent_otel_spans
    WHERE name = 'charity_lens_question' AND status.code = 'STATUS_CODE_OK'
      AND time > current_timestamp() - INTERVAL 24 HOURS
  ),
  cites AS (
    SELECT r.trace_id, c.cite,
           regexp_extract(c.cite, '\\[([^,\\]]+\\.pdf),', 1) AS file_name,
           CAST(regexp_extract(c.cite, 'p\\.\\s*(\\d+)', 1) AS INT) AS page
    FROM roots r
    LATERAL VIEW OUTER explode(regexp_extract_all(r.answer, '\\[[A-Za-z0-9_.\\-]+\\.pdf,\\s*p\\.\\s*\\d+\\]', 0)) c AS cite
  ),
  per_trace AS (
    SELECT c.trace_id,
           count(c.cite) AS citations,
           count_if(c.cite IS NOT NULL AND (p.last_page IS NULL OR c.page NOT BETWEEN 1 AND p.last_page)) AS bad
    FROM cites c LEFT JOIN pages p ON p.file_name = c.file_name
    GROUP BY c.trace_id
  )
  SELECT r.trace_id, r.trace_time, t.citations,
         CASE WHEN t.citations = 0 THEN 'no citation' WHEN t.bad = 0 THEN 'yes' ELSE 'no' END AS cited_pages_exist,
         CASE WHEN t.citations > 0 OR r.answer LIKE '%Not in the reports.%' OR r.answer RLIKE '(?i)\\bregister\\b'
              THEN 'yes' ELSE 'no' END AS cites_or_abstains,
         current_timestamp() AS checked_at
  FROM roots r JOIN per_trace t USING (trace_id)
) AS s
ON h.trace_id = s.trace_id
WHEN MATCHED THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *;

SELECT date_format(trace_time, 'HH:mm') AS asked_utc, citations, cited_pages_exist, cites_or_abstains
FROM workspace.charity_lens.agent_health ORDER BY trace_time