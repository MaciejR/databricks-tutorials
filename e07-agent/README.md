# E7: The agent (search, tools, Genie, citations)

Fourth Charity Lens episode, seventh of ten, and the second on the report side. We build the agent: a chat model (Llama 3.3 70B, an open model) with five tools, that answers donors' questions from the registers and from five Wikimedia annual reports, cites `[file_name, p. N]` for everything it takes from a report, and says "Not in the reports." when the tools don't have the answer. We clean one list column first, wrap three SQL functions as tools, add AI Search and the Genie One MCP server as tools, and then ask four questions.

Blog post: [Building the Agent: Search, Tools, Genie and Citations](https://white-pebble-015b3e003.6.azurestaticapps.net/posts/e07-agent/)

## What's here
| Path | What |
|---|---|
| `prompts/genie_code_prompts.md` | the four Genie Code prompts used in the clips |
| `sql/e07_1_silver_report_facts_clean.sql` | the view `silver_report_facts_clean` that unwraps and filters `programme_countries`, plus the before/after query |
| `sql/e07_2_uc_functions.sql` | the table functions `report_facts`, `report_vs_register`, `jurisdiction_summary`, plus one test call each |
| `notebook/charity_lens_agent.py` | a Databricks notebook (source format): the three kinds of tools, the system prompt, `CharityLensAgent` and the four questions, as they ran in the recording |
| `requirements.txt` | the packages the notebook installs, and the pin that matters (`mcp<2`) |
| `ATTRIBUTION.md` | licence and attribution for the five reports and the registers |

The SQL and the notebook are the final versions that ran in our recording on 4 December 2026, with Genie Code's fixes included. Agents are not deterministic, so yours may come out a little different. The two small differences from the recording are listed at the top of the notebook file.

## Requirements
- E4 to E6 done: the tables in `workspace.charity_lens` (in particular `silver_report_facts`, `gold_report_chunks`, `gold_report_vs_register`, `gold_jurisdiction_summary`) and the AI Search index `report_chunks_idx`.
- A SQL warehouse for the two SQL files, and a notebook on serverless compute for the agent.
- Access to the Genie One MCP server, `system.ai.genie_one_mcp` ([docs](https://docs.databricks.com/aws/en/agents/mcp-tools/genie-mcp)), and to the Genie space from E5.
- Access to the pay-per-token model endpoint `databricks-meta-llama-3-3-70b-instruct`.
- The code uses your own workspace credentials through the SDK. There are no tokens, hosts or ids in this folder; fill in nothing.

## Objects created
In `workspace.charity_lens`: the view `silver_report_facts_clean` and the three functions `report_facts`, `report_vs_register` and `jurisdiction_summary`. The notebook creates no table, index, endpoint or model. Nothing from E4 to E6 is changed. This episode has no serving endpoint: deployment is Episode 10.

## Data and licences
The reports are CC BY-SA 4.0 (the Foundation report: text only); attributions are in `ATTRIBUTION.md`. Annual reports can name individual people, so the prompts never display report text, the agent's system prompt forbids naming people, and nothing in this folder contains report text. The register data are covered by the E4 attributions.

Tool output is untrusted input. The Genie One MCP reply contains an instruction for the caller to include a link to the workspace in its answer. The notebook strips comments, code blocks and every link from the reply before the model sees it. Keep that behaviour if you adapt the code.

Charity Lens is independent and not endorsed by any of these publishers. Information, not financial or legal advice.
