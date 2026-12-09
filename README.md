# Databricks tutorials

Companion code for a hands-on blog series. We build a Support Copilot on Databricks, one episode at a time, mostly with Genie Code in Agent mode. Each folder holds what the matching post asks you to use: data, skills, prompts and a reference SQL fallback for when the agent's output differs from ours.

| Episode | Folder | What's inside |
|---|---|---|
| E1: One Prompt, One Pipeline | [`e01-genie-code-pipeline/`](e01-genie-code-pipeline/) | Messy support-ticket data generator (`data_generator/`), the same data pre-generated with seed 42 (`raw_data.zip`), the extra ticket batch for the incremental step (`extra/`), the `support-copilot-medallion` skill and prompts (`prompts/`), reference bronze/silver/gold SQL (`fallback_pipeline/`) |
| E2: Documents into Data | [`e02-agent-bricks-documents/`](e02-agent-bricks-documents/) | PDF attachment generator and ground truth (`data_generator/`), the 48 generated PDFs plus index (`raw_data.zip`), the `support-copilot-documents` skill and prompts (`prompts/`), reference SQL and a scoring query (`fallback/`) |
| E3: Modeling the Business with Unity Catalog | [`e03-uc-semantics/`](e03-uc-semantics/) | The `support-copilot-semantics` skill and prompts (`prompts/`), four numbered SQL files: key checks, the duplicate fix, keys and comments, the metric view (`fallback/`) |
| E4: Five National Charity Registers | [`e04-five-registers/`](e04-five-registers/) | First Charity Lens episode: the `charity-lens-registers` skill and prompts (`prompts/`), bronze/silver/gold fallback SQL, licence tags and checks (`fallback/`), the upload allow-list and staging script (`upload/`). No register data: download it from the publishers listed in the folder README |
| E5: One Ontology for Five Registers | [`e05-charity-ontology/`](e05-charity-ontology/) | Second Charity Lens episode: the `charity-lens-ontology` skill, Genie Code prompts, Genie Agent setup and Page drafts (`prompts/`), the ontology, keys and metric views in plain SQL plus three reference CSVs (`fallback/`). Built on the E4 tables; no new source data |
| E6: Reading Annual Reports as Data | [e06-annual-reports/](e06-annual-reports/) | Third Charity Lens episode: Genie Code prompts (prompts/), the SQL and notebook code that ran in the recording, the extraction schema and reference SQL (fallback/), attribution for the five CC BY-SA reports. No report files and no report text |
| E7: The agent (search, tools, Genie, citations) | [e07-agent/](e07-agent/) | Fourth Charity Lens episode: Genie Code prompts (prompts/), the view and the three Unity Catalog functions (sql/), the agent notebook with the AI Search, function and Genie One MCP tools (notebook/), attribution for the five CC BY-SA reports. No report files and no report text |
| E8: Is the agent any good? (evaluating the Charity Lens agent) | [e08-evaluation/](e08-evaluation/) | Fifth Charity Lens episode: the 24-question test set (prompts/eval_set.json), the Genie Code prompts (prompts/), the evaluation notebook with predict_fn, three code scorers, four judges, and the before/after comparison (notebook/), attribution for the five CC BY-SA reports. No report files and no report text |
| E9: See inside the agent (traces, grants, system tables) | [e09-traces/](e09-traces/) | Sixth Charity Lens episode: the Genie Code prompts (prompts/), one notebook with the cells of the four clips: Episode 8 traces read back, traces stored in Unity Catalog and queried with SQL, read-only permission checks with the app's GRANT script printed and not run, and cost and audit counts from the system tables, plus attribution for the five CC BY-SA reports. No report files and no report text |
| E10: Charity Lens as a Databricks App | [e10-app/](e10-app/) | Seventh and last Charity Lens episode: the FastAPI app that runs the agent with its own identity (app/), the cells that fix the 1,500-character cut, grant and revoke for the app's identity and read what an outsider sees (notebook/), the Genie Code prompts (prompts/), and attribution for the five CC BY-SA reports. No report files and no report text |

## How to use it with Databricks

1. Sign up for Databricks (see the [Databricks sign-up page](https://www.databricks.com/learn/free-edition)). Serverless compute and the starter SQL warehouse are all we need.
2. Create the schema and volume once:
   ```sql
   CREATE SCHEMA IF NOT EXISTS workspace.support_copilot;
   CREATE VOLUME IF NOT EXISTS workspace.support_copilot.raw;
   ```
3. Load the E1 data: run `python e01-genie-code-pipeline/data_generator/generate_support_data.py --out <folder> --seed 42` (standard library only), or unzip `e01-genie-code-pipeline/raw_data.zip`. Upload the folders to `/Volumes/workspace/support_copilot/raw/` (Catalog > workspace > support_copilot > raw > Upload to this volume).
4. Copy a skill folder from `eNN-.../prompts/skills/` to `/Users/{username}/.assistant/skills/` in your workspace, then start a **new** Genie Code chat so it picks the skill up.
5. Follow the post. If your agent's output differs from ours (agents are not deterministic), run the SQL in the episode's fallback folder to get the exact tables used in the rest of the series.

Episodes build on each other: E2 and E3 expect the E1 tables in `workspace.support_copilot`.

## Data

E1–E3 data is synthetic, made by the generators in this repo: fictional companies and people, `example.com` emails, invented invoices and screenshots. Nothing comes from real customers. From E4 on we use real open data from national charity registers; it is not stored here, and each episode folder lists the sources and licences.

## Licence

Code, SQL, skills and prompts: [MIT](LICENSE). The synthetic data is released under the same terms.
