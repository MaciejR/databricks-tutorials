# E10: Charity Lens as a Databricks App

Seventh Charity Lens episode, tenth and last of the series, and the fifth on the report side. Episode 9 ended with two promises: fix the 1,500-character cut in `search_reports`, and run the grants for the app's own identity for real. Here we do both, with a small FastAPI app that runs the Episode 7 agent loop itself: the cut fixed and Q14 measured again, the app written by Genie Code, created with two resources and deployed, the Episode 9 grants run for the app's identity, one grant revoked and given back, four donor questions asked in the deployed app, and a plain statement of what "deployed" means on this workspace.

Blog post: [From Notebook to App: Deploying the Charity Lens Agent with Its Own Identity](https://white-pebble-015b3e003.6.azurestaticapps.net/posts/e10-app/)

## What's here
| Path | What |
|---|---|
| `app/agent.py` | the agent loop of Episode 7, run by the app: the five tools, `answer` and `check_tools`. The workspace version after the fix of `call_uc` shown in clip 2 |
| `app/app.py` | the FastAPI page (question box, Ask, Check tools) and the endpoints `/api/ask` and `/api/check`, with the attribution footer |
| `app/app.yaml` | the start command and three environment variables: the warehouse and the model endpoint (both from the app's resources) and the schema |
| `app/requirements.txt` | the packages the app installs |
| `notebook/app_cells_e10.py` | a Databricks notebook (source format): the cells of clips 1, 3 and 5 as they ran (fix the cut and measure Q14; grant, verify, revoke and re-grant for the app's identity; an anonymous request and the app's status fields) |
| `prompts/genie_code_prompts.md` | the Genie Code prompts of clips 1, 2, 3 and 5, and the four questions asked in clip 4 |
| `requirements.txt` | the packages the notebook cells use (the Episode 7 environment plus `requests`) |
| `ATTRIBUTION.md` | licence and attribution for the five reports and the registers |

The app files are the final versions on the workspace after the recordings of 9 December 2026, written by Genie Code from the prompts in `prompts/`. The first version of `call_uc` read `st.state` and `st.id` on the statement response; clip 2 shows the bug and the fix (`st.status.state`, `st.statement_id`, and a missing `data_array` read as no rows). Agents, apps and Genie Code are not deterministic: your numbers will differ from ours.

## Requirements
- E4 to E9 done: the tables, view, three functions (`report_facts`, `report_vs_register`, `jurisdiction_summary`) and the AI Search index `report_chunks_idx` in `workspace.charity_lens`, the Genie space of Episode 5, and the Charity Lens agent notebook of Episode 7 (`w`, `search_reports`, `CharityLensAgent`, `ResponsesAgentRequest`, `SYSTEM_PROMPT`, `INDEX_NAME`).
- Databricks Apps enabled on your workspace, a SQL warehouse, and access to the pay-per-token model endpoint `databricks-meta-llama-3-3-70b-instruct`.
- Your own user folder: put the four files of `app/` in a workspace folder such as `<your-user-folder>/charity_lens_e10/app`, then create an app named `charity-lens` from that folder in the Apps page.
- App resources, as in clip 2: a SQL warehouse with "Can use" (resource key `sql-warehouse`) and the model endpoint with "Can query" (resource key `serving-endpoint`). These two keys are what `app.yaml` refers to.
- To run the grant cells you need to be allowed to grant on `workspace` and `workspace.charity_lens`. The code uses your own workspace credentials through the SDK and the app's own identity inside the app. There are no tokens, hosts or ids in this folder.

## Order of work
1. Run the notebook cells 1 and 2 (the fixed tool and Q14 before and after). They put the prompt and the tool back.
2. Create the app from `app/` with the two resources and deploy it. Click "Check tools": the index and the functions are denied until step 3.
3. Run cells 3 and 4 (the Episode 9 grants for the app's identity, and SHOW GRANTS on the three functions and the index). Click "Check tools" again: no redeploy is needed.
4. Optional: cell 5 revokes EXECUTE on `report_vs_register` (Q15 then fails), cell 6 grants it back. Run each only when you mean to.
5. Cells 7 and 8 read what an anonymous visitor gets and the app's state. They print no address and no id.

## Objects created and changed
- One app, `charity-lens`, with its own service principal (created by Databricks with the app). The code never prints the identity's name or id.
- Permissions: the six statements of cell 3 (USE CATALOG on `workspace`, USE SCHEMA on `workspace.charity_lens`, EXECUTE on three functions, SELECT on the index table), all for the app's identity. Cell 5 revokes one of them and cell 6 gives it back.
- Nothing else: no tables, functions, endpoints, indexes, tags or experiments, and no traces. The app writes none.

## Not in this folder
- Tracing of the app. The agent code in `app/` is a copy of the notebook agent, not a logged model, and writes no traces.
- A fix for Q11: the search still returns the wrong pages for the Polish report question. Q15 still gives only the register side of the comparison.
- A public address. The app is reachable only by signed-in users of the workspace, and the documentation says an app stops after up to 24 hours (see the blog post for the quote and the link). We have not waited 24 hours: documented, not observed.
- Report files or report text.

## Data and licences
The reports are CC BY-SA 4.0 (the Foundation report: text only); attributions are in `ATTRIBUTION.md`. Annual reports can name individual people, so the system prompt forbids naming them, the app's tool records hold no report text, and nothing in this folder contains report text. The register data are covered by the E4 attributions.

Charity Lens is independent and not endorsed by any of these publishers. Information, not financial or legal advice.
