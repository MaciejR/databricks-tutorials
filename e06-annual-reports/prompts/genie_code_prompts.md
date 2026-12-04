# Genie Code prompts for E6

The prompts we pasted in the recordings, one per clip (clip 1, the upload, was done with a script and has no prompt). Paste each into Genie Code in the SQL editor, or in a notebook for 5b. Agents are not deterministic: if the result differs from ours, use the SQL in `fallback/`.

## Clip 2: parse the PDFs (SQL editor)

```text
In the SQL editor, create the table workspace.charity_lens.bronze_report_pages from the PDFs in /Volumes/workspace/charity_lens/raw/reports/ using ai_parse_document. Read only PDF files in that folder; skip ATTRIBUTION.md and any other non-PDF file. Write only to workspace.charity_lens. Do not use workspace.default or any other catalog or schema, and do not create a pipeline.

One row per parsed element, with: the file name, the page number, the element type, the content, and the confidence. Use ai_parse_document schema version 2.0, and turn off figure descriptions so the run stays cheaper. Parse each PDF once and store the result; do not re-parse a file.

Never extract, list or store people's names as their own field. Do not try to identify people in the text.

Show me the SQL first, and ask before running. After the table is built, show a per-document count of pages and of elements. Do not list element content in that summary.
```

## Clip 3: extract the facts table (SQL editor)

```text
In the SQL editor, create the table workspace.charity_lens.silver_report_facts from workspace.charity_lens.bronze_report_pages. Write only to the workspace.charity_lens schema. Do not use workspace.default or any other catalog or schema, and do not create a pipeline.

One row per report, using file_name as the report key. There are five reports. Concatenate each report's content in page_number order, and prefix every element with an explicit [Page N] marker that uses the existing 1-based page_number column, so a source page can be returned for each figure. Keep table elements: the totals are often in tables.

Use one ai_extract call per report, not one call per page or element. Call ai_extract with a JSON schema and options => map('version', '2.1', 'mode', 'precision'). Do not use ai_query, and do not name a Foundation Model endpoint.

Extract these fields: organisation name; country of the organisation; report title as written; the period the report covers, as written, plus a start year; total income as stated (numeric); total expenditure as stated (numeric); currency as an ISO 4217 code; the 1-based source page number for the income figure and for the expenditure figure; programme countries; and three to five headline activities as short phrases.

Rules for the money figures: use only an organisation-level total that the report itself states (for example "total operating support and revenue", "total operating expenses", "przychody", "koszty"). Do not sum grants, line items, or programme costs to invent a total. Do not estimate, inflate, or carry a figure from a different year than the one the report attaches to it. If the report does not state a total, set that numeric column to NULL and set a boolean not-stated flag for that figure (for example income_not_stated or expenditure_not_stated). Some reports, including a Simple APG narrative or an annual review, may not contain full accounts. An amount that covers only one grant, fund or programme (for example "Simple APG funds spent this year" or a single grant received) is not an organisation-level total: leave the total NULL and flag it as not stated. Set currency only when at least one total is stated; otherwise leave it NULL.

Reports may be in English or Polish. Keep numbers, currency, and the report period exactly as stated. Never extract, store, or include people's names, including in the headline activities. Store programme countries as a non-empty ARRAY<STRING> of country names (use the organisation's own country if the report names no other), and check that the column is populated before you finish.

Show me the SQL first, and ask before running. Do not run extra checks that display the headline activities or any bronze content. After the table is built, show only these columns, so the grid fits on camera: file_name, organisation, report_period, total_income, income_page, total_expenditure, expenditure_page, currency.
```

## Clip 4: report against register (SQL editor)

```text
In the SQL editor, create the table workspace.charity_lens.gold_report_vs_register by comparing workspace.charity_lens.silver_report_facts with the register table workspace.charity_lens.gold_charities. Write only to the workspace.charity_lens schema. Do not use workspace.default or any other catalog or schema, and do not create a pipeline.

One row per report, keyed by file_name. There are five reports. From silver_report_facts read only these columns: file_name, organisation, report_period, total_income, currency. Never select any other column of silver_report_facts, and never read bronze_report_pages or any other bronze table.

Match each report to its register entry on gold_charities.charity_id with this fixed list. Do not match by name. wmau_annual_report_2019-20.pdf = AU-ABN-74761792996; wmca_annual_report_2025.pdf = CA-CRA-839736519RR0001; wmf_annual_report_2024-25.pdf = US-EIN-200049703; wmpl_raport_zarzadu_2025.pdf = PL-KRS-0000244732; wmuk_annual_review_2015-16.pdf = GB-CHC-1144513. From gold_charities read only charity_id, income, fiscal_year_end and currency.

Keep both sides' own years: the report period as written, and the register fiscal_year_end date as register_fy_end. Do not align, adjust or convert years or currencies. Keep a row even when one side has no figure, and leave a missing value as NULL, never zero. Store both incomes as BIGINT: report_income and register_income. The currency column is the report currency when the report states one, otherwise the register currency.

Add a text column comparison for income, with exactly these values. If only the report has income: report only. If only the register has income: register only. If neither has: no figure. If both have income and the currencies differ: currency differs. If both have income in the same currency: agree when the two figures are within 1% of the register figure, otherwise "differs by X%", where X is (report minus register) divided by register times 100, rounded to one decimal place.

Never extract, store, or show people's names. Show me the SQL first, and ask before running. Do not run extra checks that select the other silver columns or any bronze content. After the table is built, show only these columns, so the grid fits on camera: organisation, report_period, register_fy_end, report_income, register_income, currency, comparison.
```

## Clip 5a: chunk table (SQL editor)

```text
In the SQL editor, create the table workspace.charity_lens.gold_report_chunks from workspace.charity_lens.bronze_report_pages. Write only to the workspace.charity_lens schema. Do not use workspace.default or any other catalog or schema, and do not create a pipeline.

Use CREATE OR REPLACE TABLE ... AS SELECT without a column list. Enable change data feed in the same statement with TBLPROPERTIES (delta.enableChangeDataFeed = true), because an AI Search index will sync from this table.

One row per report page. Group the bronze rows by file_name and page_number and concatenate the content of the page's elements with concat_ws and a newline. Output exactly these columns: chunk_id (file_name, then '#p', then the page number left-padded to three digits, so each value is unique and stable), file_name, page_number (keep the existing 1-based INT), chunk_text. Skip pages whose text is shorter than 20 characters. Do not use ai_query or any AI function, and do not split pages into smaller pieces.

Show me the SQL first, and ask before running. Never display chunk_text or any bronze content, including in checks. After the table is built, show only one row with: the number of rows, the number of distinct file_name values, the shortest and the longest chunk length (length of chunk_text), and the value of delta.enableChangeDataFeed from SHOW TBLPROPERTIES.
```

## Clip 5b: AI Search index (notebook)

```text
Create a notebook cell flow that builds an AI Search (vector search) Delta Sync index over workspace.charity_lens.gold_report_chunks. Write only to the workspace.charity_lens schema.

Cell 1: %pip install databricks-vectorsearch, then restart Python.
Cell 2: create a VectorSearchClient (workspace authentication, no tokens in code). This workspace has exactly one AI Search endpoint. Look it up in code, as the first entry of client.list_endpoints()["endpoints"], and keep the name in a variable. Never print, display or log the endpoint name or the endpoint list. Do not create a new endpoint and do not delete or change any existing endpoint or index.
Cell 3: call client.create_delta_sync_index on that endpoint with index_name workspace.charity_lens.report_chunks_idx, source_table_name workspace.charity_lens.gold_report_chunks, pipeline_type TRIGGERED, primary_key chunk_id, embedding_source_column chunk_text, embedding_model_endpoint_name databricks-gte-large-en. Assign the result to a variable so nothing is printed.
Cell 4: wait until the index is ready, polling every 20 seconds and printing only one short line per poll: elapsed seconds, ready true or false, and indexed row count (use index.describe()["status"], do not print the whole describe output). At the end print the total elapsed minutes.

Never show chunk_text or any table content. Show me the code first and ask before running.
```

## Clip 5c: similarity search (SQL editor)

```text
In the SQL editor, run a similarity search over the AI Search index workspace.charity_lens.report_chunks_idx with the vector_search table function (query_text and num_results, no other options). Do not create any object and write nothing.

Run two queries, one at a time, each as its own statement:
1. query_text 'Which page states the total income and total expenditure of the organisation?', num_results 5.
2. query_text 'przychody i koszty stowarzyszenia w 2025 roku', num_results 5.

In both queries SELECT only file_name, page_number and search_score, ORDER BY search_score DESC. Never select chunk_text, chunk_id or any other column, and never use SELECT *.

Show me the SQL first, and ask before running.
```

