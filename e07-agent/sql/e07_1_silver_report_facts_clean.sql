-- E7 step 1: a cleaned view over silver_report_facts. Run in the SQL editor on the SQL warehouse.
-- Needs workspace.charity_lens.silver_report_facts and gold_report_chunks (E6). Nothing in E6 is changed.
-- This is the statement Genie Code wrote and we ran in the recording (4 Dec 2026), plus its verification query.

CREATE VIEW workspace.charity_lens.silver_report_facts_clean AS
WITH report_text AS (
  -- One lowercase string per report, built from the report's own page text
  SELECT
    file_name,
    lower(concat_ws(' ', collect_list(chunk_text))) AS report_text
  FROM workspace.charity_lens.gold_report_chunks
  GROUP BY file_name
)
SELECT
  f.file_name,
  f.organisation,
  f.organisation_country,
  f.report_period,
  f.period_start_year,
  f.total_income,
  f.income_page,
  f.total_expenditure,
  f.expenditure_page,
  f.currency,
  filter(
    transform(
      f.programme_countries,
      x -> from_json(x, 'value STRING').value
    ),
    c -> c IS NOT NULL
         AND (
           c = f.organisation_country
           OR t.report_text RLIKE
              CASE lower(c)
                WHEN 'ukraine'      THEN 'ukraine|ukrain'
                WHEN 'poland'       THEN 'poland|polsk|polsce'
                WHEN 'portugal'     THEN 'portugal'
                WHEN 'italy'        THEN 'italy|włoch'
                WHEN 'austria'      THEN 'austria|austri'
                WHEN 'switzerland'  THEN 'switzerland|szwajcar'
                ELSE lower(c)
              END
         )
  ) AS programme_countries_clean
FROM workspace.charity_lens.silver_report_facts AS f
LEFT JOIN report_text AS t
  ON t.file_name = f.file_name;

-- Verification query (run second): the before and after lists, three columns only.
SELECT
  v.organisation,
  f.programme_countries    AS before_cleaning,
  v.programme_countries_clean AS after_cleaning
FROM workspace.charity_lens.silver_report_facts_clean AS v
JOIN workspace.charity_lens.silver_report_facts AS f
  ON f.file_name = v.file_name
ORDER BY v.organisation;
