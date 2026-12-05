# E9: See inside the agent (traces, grants, system tables)

Sixth Charity Lens episode, ninth of ten, and the fourth on the report side. The Episode 8 measurement said that one prompt rule helped two questions and broke one. Here we look inside: what the agent called on four of those questions (read from the traces Episode 8 left behind), a trace experiment stored in Unity Catalog and queried with SQL, who may call the agent's tools (read-only), and what the agent costs and who touched its services (system tables). The agent is the Episode 7 notebook agent on Llama 3.3 70B. Nothing is deployed, and nothing is changed except four new traces.

Blog post: [See Inside the Agent: Traces, Grants and System Tables](https://white-pebble-015b3e003.6.azurestaticapps.net/posts/e09-traces/)

## What's here
| Path | What |
|---|---|
| `prompts/genie_code_prompts.md` | the four Genie Code prompts used in the clips |
| `notebook/see_inside_charity_lens_agent.py` | a Databricks notebook (source format): the cells of clips 1 to 4 as they ran in the recording, plus a creation block in cell 4 that did not run on camera |
| `requirements.txt` | the packages the Episode 7 notebook already installs; Episode 9 adds no extra pin |
| `ATTRIBUTION.md` | licence and attribution for the five reports and the registers |

The notebook is the final version that ran in our recordings on 4 December 2026, written by Genie Code from the prompts in `prompts/`. Genie Code fixed errors in several of these cells on camera; the notebook contains the fixed versions. Agents, traces and system tables are not deterministic or not static: your numbers will differ from ours. The differences from the recording are listed at the top of the notebook file.

## Requirements
- E4 to E8 done: the tables, view, functions and AI Search index in `workspace.charity_lens`, the Charity Lens agent notebook from Episode 7 (`CharityLensAgent`, `SYSTEM_PROMPT`, `ResponsesAgentRequest`, `search_reports`, `call_uc`, `ask_genie`, `w`, `warehouse_id`), and, for clip 1, the two measurement runs `baseline` and `fix_rule_6` of Episode 8 in the notebook's own experiment.
- A notebook on serverless compute, with the cells appended below the Episode 7 and 8 cells in the same session. The agent must run with its original five-rule prompt (cell 6 asserts it).
- Access to the pay-per-token model endpoint `databricks-meta-llama-3-3-70b-instruct` (the agent), the Genie One MCP server, and read access to the `system.serving`, `system.billing`, `system.query` and `system.access` tables.
- The code uses your own workspace credentials through the SDK. There are no tokens, hosts or ids in this folder. The one thing you fill in is `HOME_FOLDER` in cell 4: the path of your own workspace home folder.

## Objects created
- One MLflow experiment, `charity_lens_e09/charity_lens_agent_traces` in your home folder, bound at creation to `workspace.charity_lens` with the table prefix `agent`. This creates six tables there: `agent_otel_annotations`, `agent_otel_logs`, `agent_otel_metrics`, `agent_otel_spans`, `agent_trace_metadata` and `agent_trace_unified`. The trace location cannot be changed after the experiment exists. In our recording the experiment already existed (a first attempt failed and left it, with two error traces that stay in the tables); cell 4 reuses it, and its first block creates the experiment on a fresh workspace (that block did not run on camera).
- Four traces, one per question. They hold metadata only: tool names, file names, page numbers, scores, text lengths, token counts and timings. Automatic MLflow tracing of the model calls is switched off, because it stores whole messages, report text included. Rows in these tables cannot be deleted one at a time.
- No tags, grants, endpoints, indexes, functions or models. The experiment and the six tables get no tags. Each trace carries one tag, `question_id`.

## Not in this folder
- A GRANT or REVOKE that runs. Cell 11 only prints the grants the app identity would need. The real grant, and the revoke, come in Episode 10, with the app's own identity.
- A fix for the 1,500-character cut in `search_reports`, which cell 3 measures. That fix is Episode 10.
- Budgets or alerts. This workspace has no account console.

## Data and licences
The reports are CC BY-SA 4.0 (the Foundation report: text only); attributions are in `ATTRIBUTION.md`. Annual reports can name individual people, so the prompts never display report text, trace messages or search results, and nothing in this folder contains report text. The traces Episode 8 left behind do hold full messages, so clip 1 reads only tool names, page numbers and lengths from them. The register data are covered by the E4 attributions. The audit cell counts identities and never lists them.

Charity Lens is independent and not endorsed by any of these publishers. Information, not financial or legal advice.
