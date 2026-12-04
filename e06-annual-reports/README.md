# E6: Reading annual reports as data

Third Charity Lens episode. We turn five Wikimedia annual reports (CC BY-SA 4.0) into data in Unity Catalog: parse the PDFs with `ai_parse_document` into `bronze_report_pages`, extract one row of facts per report with `ai_extract` into `silver_report_facts` (with the source page for every money figure), compare the reports with the E4 registers in `gold_report_vs_register`, and index the pages with AI Search so that the next episode's agent can cite page numbers.

Blog post: [Reading Annual Reports as Data](https://white-pebble-015b3e003.6.azurestaticapps.net/posts/e06-annual-reports/)

## What's here
| Path | What |
|---|---|
| `prompts/genie_code_prompts.md` | the six Genie Code prompts used in the clips |
| `fallback/` | the SQL and notebook code that ran in our recording, numbered in run order, plus the extraction schema. See `fallback/README.md` |
| `ATTRIBUTION.md` | licence and attribution for the five reports |

## Note on `silver_report_facts`
The SQL statement that created `silver_report_facts` is not in this folder: Databricks keeps only a redacted copy of it in query history. The table is reproduced from the clip 3 prompt in `prompts/genie_code_prompts.md` together with the extraction schema in `fallback/e06_2_extract_schema.json`. Genie Code's SQL may differ in detail from ours, so check the result against the blog post.

## Requirements
- The E4 tables in `workspace.charity_lens`, in particular `gold_charities`, and the volume `raw`.
- The five PDFs, downloaded from the sources in `ATTRIBUTION.md` into `/Volumes/workspace/charity_lens/raw/reports/` together with `ATTRIBUTION.md`. We don't store them here.
- A SQL warehouse, and a notebook on serverless compute for the index step.

## Objects created (all in `workspace.charity_lens`)
`bronze_report_pages`, `silver_report_facts`, `gold_report_vs_register`, `gold_report_chunks`, and the AI Search index `report_chunks_idx`. Nothing from E4 is changed.

## Data and licences
The reports are CC BY-SA 4.0 (the Foundation report: text only); attributions are in `ATTRIBUTION.md`. Annual reports can name individual people (trustees, staff, volunteers), so the prompts never display page content and the extraction schema holds no personal-name fields. Nothing in this folder contains report text. The register data are covered by the E4 attributions.

Charity Lens is independent and not endorsed by any of these publishers. Information, not financial or legal advice.
