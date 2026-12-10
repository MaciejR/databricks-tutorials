# Deploy Charity Lens in your own workspace

What "public" means in this series: the code, the prompts and the recorded run are public, and anyone with a Databricks workspace can run the same app there. A Databricks App always asks for a sign-in.

## Before you start
- Episodes 4 to 9 done in your workspace: the tables, the three functions and `report_chunks_idx` in `workspace.charity_lens`, and (for traces) the Episode 9 experiment `charity_lens_agent_traces` with its Unity Catalog trace tables.
- Databricks Apps enabled, one SQL warehouse, and the pay-per-token endpoint `databricks-meta-llama-3-3-70b-instruct`.
- The right to grant on `workspace` and `workspace.charity_lens`.

## Steps (about 10 minutes, most of it waiting)
1. `python app/make_footer.py` reads the licence, attribution and source tags of the five register tables and writes `app/footer.txt`. The app only serves that text.
2. `python deploy/deploy.py` creates or updates the app `charity-lens` with three resources (warehouse, model endpoint, experiment), runs the grants for the app's own identity, uploads `app/` to a new folder in your home and deploys it.
3. Open the app from the Apps page, click "Check tools", then ask a question.
4. When you are done, stop the app from the Apps page (or `databricks apps stop charity-lens`).

## What the app's identity gets
USE CATALOG on `workspace`, USE SCHEMA on `workspace.charity_lens`, EXECUTE on the three functions and SELECT on the index table (the Episode 9 list), plus SELECT and MODIFY on the four trace tables and SELECT on the two trace views, so it can write its traces. Nothing else.

## Tested
On 10 December 2026 the update path of this kit (resources, grants, upload, deploy) ran against the existing `charity-lens` app: the deploy succeeded in 44 s, one question was answered in 4.3 s, and its trace arrived in the Episode 9 trace tables. Creating a new app from nothing was not run again (Episode 10 clip 2 did that).
