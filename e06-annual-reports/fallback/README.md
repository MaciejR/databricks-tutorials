# E6 fallback: the report layer in SQL

Use this to rebuild the tables if Genie Code's output differs from ours. Run in the SQL editor on the SQL warehouse (catalog `workspace`, schema `charity_lens`), in order. Input: the five PDFs in `/Volumes/workspace/charity_lens/raw/reports/` (see `../ATTRIBUTION.md`) and the E4 table `gold_charities`.

| File | What it does |
|---|---|
| `e06_1_bronze_report_pages.sql` | `bronze_report_pages`: one row per page element, parsed with `ai_parse_document` (993 elements, 149 pages) |
| `e06_2_extract_schema.json` | the `ai_extract` schema behind `silver_report_facts`. The statement itself is not reproduced: Databricks keeps only a redacted copy of it in query history, so use the clip 3 prompt in `../prompts/genie_code_prompts.md` |
| `e06_3_report_vs_register.sql` | `gold_report_vs_register`: report income next to register income, years and currencies kept as stated |
| `e06_4_report_chunks.sql` | `gold_report_chunks`: one row per page (147), change data feed on |
| `e06_5_search_index.py` | notebook cells: create the AI Search Delta Sync index `report_chunks_idx` and wait until it is ready |
| `e06_6_vector_search.sql` | two `vector_search` queries (English and Polish), file, page and score only |

The SQL files are the statements that ran in our recording (4 December 2026; the bronze statements ran on 2 December), copied from the query history without changes except for the check comments.
