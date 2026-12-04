-- E6 step 4: report against register. Run in the SQL editor on the SQL warehouse.
-- Needs workspace.charity_lens.silver_report_facts (e06_2) and gold_charities from E4.
-- Years and currencies are kept as each side states them; missing figures stay NULL, never zero.

CREATE OR REPLACE TABLE workspace.charity_lens.gold_report_vs_register (
  file_name       STRING COMMENT 'Report PDF file name; primary key of this table',
  organisation    STRING COMMENT 'Organisation as named in the report',
  report_period   STRING COMMENT 'Report period as written in the report; never aligned or adjusted',
  register_fy_end DATE    COMMENT 'Register fiscal_year_end as recorded; never aligned or adjusted',
  report_income   BIGINT  COMMENT 'Report total_income as stated; NULL when the report states no figure',
  register_income BIGINT  COMMENT 'Register income; NULL when the register has no figure',
  currency        STRING  COMMENT 'Report currency when the report states one, otherwise register currency',
  comparison      STRING  COMMENT 'report only | register only | no figure | currency differs | agree | differs by X%'
)
COMMENT 'Charity Lens: report vs register income comparison, one row per report (key: file_name). '
       'Years and currencies are kept as each side states them - never aligned, adjusted or converted. '
       'Missing figures stay NULL, never zero. No people names.';

INSERT INTO workspace.charity_lens.gold_report_vs_register
  (file_name, organisation, report_period, register_fy_end,
   report_income, register_income, currency, comparison)
SELECT
  r.file_name,
  r.organisation,
  r.report_period,
  g.fiscal_year_end                    AS register_fy_end,
  CAST(r.total_income AS BIGINT)       AS report_income,
  CAST(g.income AS BIGINT)             AS register_income,
  COALESCE(r.currency, g.currency)     AS currency,
  CASE
    WHEN r.total_income IS NOT NULL AND g.income IS NULL
      THEN 'report only'
    WHEN r.total_income IS NULL AND g.income IS NOT NULL
      THEN 'register only'
    WHEN r.total_income IS NULL AND g.income IS NULL
      THEN 'no figure'
    WHEN r.currency <> g.currency
      THEN 'currency differs'
    WHEN ABS(r.total_income - g.income) <= 0.01 * g.income
      THEN 'agree'
    ELSE CONCAT('differs by ',
         CAST(ROUND((r.total_income - g.income) / g.income * 100, 1) AS STRING), '%')
  END                                  AS comparison
FROM workspace.charity_lens.silver_report_facts r
JOIN (
  SELECT * FROM VALUES
    ('wmau_annual_report_2019-20.pdf',  'AU-ABN-74761792996'),
    ('wmca_annual_report_2025.pdf',     'CA-CRA-839736519RR0001'),
    ('wmf_annual_report_2024-25.pdf',   'US-EIN-200049703'),
    ('wmpl_raport_zarzadu_2025.pdf',    'PL-KRS-0000244732'),
    ('wmuk_annual_review_2015-16.pdf',  'GB-CHC-1144513')
  AS t (file_name, charity_id)
) m ON m.file_name = r.file_name
LEFT JOIN (
  SELECT charity_id, income, fiscal_year_end, currency
  FROM workspace.charity_lens.gold_charities
) g ON g.charity_id = m.charity_id;

-- Check
SELECT organisation, report_period, register_fy_end,
       report_income, register_income, currency, comparison
FROM workspace.charity_lens.gold_report_vs_register;
