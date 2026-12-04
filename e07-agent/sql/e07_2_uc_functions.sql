-- E7 step 2: three SQL table functions the agent calls as tools. Run in the SQL editor, in this order.
-- Needs silver_report_facts_clean (e07_1), gold_report_vs_register (E6) and gold_jurisdiction_summary (E5).
-- The COMMENT texts are what an agent reads as the tool description.
-- The statements as shown in the Genie Code chat and run in the recording (4 Dec 2026), then the three test calls.

CREATE FUNCTION workspace.charity_lens.report_facts(
  file_name STRING COMMENT 'Report PDF file name, e.g. wmf_annual_report_2024-25.pdf'
)
RETURNS TABLE (
  file_name STRING, organisation STRING, report_period STRING, total_income DOUBLE, income_page INT,
  total_expenditure DOUBLE, expenditure_page INT, currency STRING, programme_countries_clean ARRAY<STRING>
)
COMMENT 'Returns the one row of report facts for the given report file: organisation, report period, stated total income and total expenditure with the page numbers where they appear, currency, and the cleaned programme-country list. A NULL total_income or total_expenditure means the report itself states no such total, never zero.'
RETURN
SELECT f.file_name, f.organisation, f.report_period, f.total_income, f.income_page,
       f.total_expenditure, f.expenditure_page, f.currency, f.programme_countries_clean
FROM workspace.charity_lens.silver_report_facts_clean AS f
WHERE f.file_name = report_facts.file_name;

CREATE FUNCTION workspace.charity_lens.report_vs_register(
  file_name STRING COMMENT 'Report PDF file name, e.g. wmf_annual_report_2024-25.pdf'
)
RETURNS TABLE (
  organisation STRING, report_period STRING, register_fy_end DATE, report_income BIGINT,
  register_income BIGINT, currency STRING, comparison STRING
)
COMMENT 'Returns the one row comparing a report with the charity register for the given report file: organisation, report period, register fiscal-year end, income as stated in the report and in the register, currency, and a comparison verdict. A NULL report_income or register_income means that side has no stated figure, never zero.'
RETURN
SELECT r.organisation, r.report_period, r.register_fy_end, r.report_income, r.register_income, r.currency, r.comparison
FROM workspace.charity_lens.gold_report_vs_register AS r
WHERE r.file_name = report_vs_register.file_name;

CREATE FUNCTION workspace.charity_lens.jurisdiction_summary(
  jurisdiction STRING COMMENT 'Jurisdiction code: AU, CA, GB-EAW, PL or US, e.g. AU'
)
RETURNS TABLE (
  jurisdiction STRING, currency STRING, organisations BIGINT, share_with_income DOUBLE,
  median_income_local DECIMAL(18,2), median_basis STRING
)
COMMENT 'Returns the one summary row for the given jurisdiction code (AU, CA, GB-EAW, PL, US) from the jurisdiction summary: local currency, organisation count, share of organisations with income, and median income in the local currency. A NULL median_income_local means there is no usable median, and median_basis says which organisations the median counts.'
RETURN
SELECT j.jurisdiction, j.currency, j.organisations, j.share_with_income, j.median_income_local, j.median_basis
FROM workspace.charity_lens.gold_jurisdiction_summary AS j
WHERE j.jurisdiction = jurisdiction_summary.jurisdiction;

SELECT * FROM workspace.charity_lens.report_facts('wmf_annual_report_2024-25.pdf');
SELECT * FROM workspace.charity_lens.jurisdiction_summary('AU');
SELECT * FROM workspace.charity_lens.report_vs_register('wmf_annual_report_2024-25.pdf');
