CREATE TABLE workspace.charity_lens.silver_report_citations
COMMENT 'Episode 6: ai_extract with enableCitations on one report (Wikimedia Foundation), next to the [Page N] approach. Stores page numbers and character offsets only, no report text.'
AS
WITH doc AS (
  SELECT file_name,
         concat_ws('\n', collect_list(concat('[Page ', page_number, '] ', content))) AS content
  FROM (SELECT * FROM workspace.charity_lens.bronze_report_pages
        WHERE file_name = 'wmf_annual_report_2024-25.pdf'
        ORDER BY page_number)
  GROUP BY file_name
),
x AS (
  SELECT file_name, content,
         ai_extract(content,
           '{"total_income": {"type": "number", "description": "Organisation-level total operating support and revenue, as stated"},
             "total_expenditure": {"type": "number", "description": "Organisation-level total operating expenses, as stated"}}',
           options => map('version', '2.1', 'mode', 'precision', 'enableCitations', 'true')) AS r
  FROM doc
)
SELECT file_name,
       r:response.total_income.value::double AS total_income,
       r:response.total_expenditure.value::double AS total_expenditure,
       r:response.total_income.citation_ids::array<int> AS income_citation_ids,
       r:response.total_expenditure.citation_ids::array<int> AS expenditure_citation_ids,
       r:metadata.chunk_type::string AS chunk_type,
       from_json(r:metadata.citations::string, 'array<struct<id:int,start:int,stop:int>>') AS citations,
       length(content) AS content_chars,
       transform(from_json(r:metadata.citations::string, 'array<struct<id:int,start:int,stop:int>>'),
         c -> named_struct('id', c.id,
               'page', cast(element_at(regexp_extract_all(substring(content, 1, c.start + 1), '\\[Page (\\d+)\\]', 1), -1) AS int),
               'chars', c.stop - c.start)) AS citation_pages
FROM x