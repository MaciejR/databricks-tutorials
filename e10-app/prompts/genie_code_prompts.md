# Genie Code prompts for E10

The prompts we pasted in the recordings, one per clip (clip 2 has two, clip 4 has four questions for the app, clip 6 has none). Clips 1, 3 and 5 run in the Episode 7 notebook "Charity Lens agent", appended below the Episode 9 cells, in one session on serverless compute. Clip 2 runs in a new workspace folder, `charity_lens_e10/app`. Agents, apps and Genie Code are not deterministic: if the result differs from ours, use the code in `app/` and `notebook/`. In every prompt the instruction to show the code first and ask before running is deliberate, so you can review before anything runs.

What the prompts do:

- Clip 1 only defines a function, calls the agent and puts the prompt and tool back. It changes nothing on the workspace.
- Clip 2 writes four files and does not create or deploy the app. The app was created and deployed by hand in the Apps page (a name, two resources: a SQL warehouse with "Can use" and the model endpoint with "Can query").
- The clip 2 fix prompt names the error, the two attributes and the missing-data case: the diagnosis was ours, the diff was Genie Code's.
- Clip 3 runs the grants for the app's identity (cell 1), reads them back (cell 2), and has two cells that run only when told: the revoke (cell 3) and the grant back (cell 4).
- Clip 5 only reads: one anonymous request and the app's status fields.
- No prompt prints the app's identity, address, host, creator, user names, emails or ids, and none names individual people.

Prompts are as pasted. The notebook cells that came out of them are in `notebook/app_cells_e10.py`; the app files in `app/` are the workspace versions after the fix in clip 2.

## Clip 1: fix the 1,500-character cut, measure Q14 before and after

```text
In the same notebook, below the existing cells, fix the 1,500-character cut in search_reports and measure Q14 before and after. Use the variables that already exist (w, search_reports, CharityLensAgent, ResponsesAgentRequest, SYSTEM_PROMPT, INDEX_NAME).

Cell 1: define search_reports_v2(question, file_name=None): the same call as search_reports (w.vector_search_indexes.query_index on INDEX_NAME, columns file_name, page_number, chunk_text, num_results=3, filters_json only when file_name is given), but 'text' is the whole chunk_text, not the first 1,500 characters. Then, for Q14 = "What was the Wikimedia Foundation's total income in its latest annual report, and on which page is it?" with file_name 'wmf_annual_report_2024-25.pdf', call search_reports and search_reports_v2 and print one line each: the label ('before: first 1,500 characters' / 'after: whole page'), the page numbers, the length of each text, and whether '208,567,153' appears in any text (True/False). Never print the text itself.

Cell 2: ask Q14 with the Episode 8 rule 6 added, before and after the fix. Save SYSTEM_PROMPT as SYSTEM_PROMPT_V1 if it is not saved yet. RULE_6 = '\n6. Before you reply "Not in the reports.", call search_reports for the named organisation (set file_name) with the key words of the question and read all three pages. If a page states the figure that was asked for, answer with it and cite it; if it is only one grant or one programme, say so.' Set SYSTEM_PROMPT = SYSTEM_PROMPT_V1 + RULE_6. Define class CharityLensAgentV2(CharityLensAgent) whose _run_tool is the same as the parent's but cuts the JSON tool result at 16,000 characters instead of 4,000 (three whole pages do not fit in 4,000). Define ask_with(agent_cls, question): build the same ResponsesAgentRequest as the ask helper, call agent_cls().predict and print the first non-empty text of response.output. First ask Q14 with CharityLensAgent and the current search_reports and print 'before:' and the answer. Then keep the old function as search_reports_v1, rebind the global name search_reports to search_reports_v2, ask Q14 with CharityLensAgentV2 and print 'after:' and the answer. Finally set SYSTEM_PROMPT = SYSTEM_PROMPT_V1 and search_reports = search_reports_v1 again and print 'prompt and tool restored'.

Print only page numbers, lengths, True/False and the two final answers. Never print report text, links, user names or ids, and never name individual people. Show me the code first, and ask before running.
```

## Clip 2: Genie Code writes the app (four files)

```text
Create a Databricks App called Charity Lens in this folder (charity_lens_e10/app). It runs the Episode 7 agent loop itself: a FastAPI page with one question box, and every call made with the app's own identity. Write four files.

agent.py
- w = WorkspaceClient() with no arguments (inside an app it uses the app's own identity). No tokens, hosts or ids in the code.
- Settings from environment variables: WAREHOUSE_ID (required), SERVING_ENDPOINT (default databricks-meta-llama-3-3-70b-instruct), CHARITY_SCHEMA (default workspace.charity_lens), INDEX_NAME (default CHARITY_SCHEMA + '.report_chunks_idx'), TOOL_RESULT_CAP (default 16000).
- Copy SYSTEM_PROMPT (the five rules, without rule 6), REPORT_FILES and the five tool definitions (TOOLS) from the notebook "Charity Lens agent" exactly.
- search_reports(question, file_name=None): w.vector_search_indexes.query_index(index_name=INDEX_NAME, columns=['file_name','page_number','chunk_text'], query_text=question, num_results=3, filters_json=json.dumps({'file_name': file_name}) if file_name else None); return a list of dicts file_name, page_number (int(float(...))), text (the whole chunk_text, no cut), score, from resp.result.data_array.
- call_uc(name, **args): run SELECT * FROM {CHARITY_SCHEMA}.{name}(:arg) with w.statement_execution.execute_statement(statement=..., parameters=[StatementParameterListItem(name=arg, value=str(value))], warehouse_id=WAREHOUSE_ID, wait_timeout='50s'); poll get_statement every 2 s while the state is PENDING or RUNNING; raise RuntimeError with status.error.message if it did not succeed; return the rows as a list of dicts using manifest.schema.columns names.
- ask_genie(question): the same Genie One MCP code as the notebook (streamablehttp_client to w.config.host + '/ai-gateway/mcp-services/system.ai.genie_one_mcp?o=' + str(w.get_workspace_id()), headers=w.config.authenticate(), an httpx.AsyncClient factory with a 200 s timeout, ClientSession with read_timeout_seconds 180, genie_ask then genie_poll_response every 5 s for up to 150 s, the same _clean function), but run it with asyncio.run(...) instead of nest_asyncio: FastAPI runs plain def endpoints in worker threads without an event loop.
- answer(question): the tool loop from CharityLensAgent.predict with plain dict messages: client = w.serving_endpoints.get_open_ai_client(); client.chat.completions.create(model=SERVING_ENDPOINT, messages=..., tools=TOOLS, temperature=0, max_tokens=700); up to 6 rounds; tool results as json.dumps(result, default=str)[:TOOL_RESULT_CAP]; a tool error becomes 'Tool error: ...' (cut to 300 characters) and does not stop the loop. Return {'answer': text, 'calls': [...]} with one record per tool call: tool, ok (True/False), seconds, and for search_reports the page numbers. Never put report text or arguments other than file_name in the records.
- check_tools(): one small call per dependency, each in try/except, returning a list of {'check', 'ok', 'error', 'seconds'}: 'model endpoint' (a 3-token completion of 'Reply OK'), 'search_reports (index)' (search 'total income'), 'report_facts (function)' (wmf_annual_report_2024-25.pdf), 'jurisdiction_summary (function)' ('PL'), 'ask_genie (Genie One MCP)' (open the MCP session and list its tools only). Error texts: remove links, emails, UUIDs and numbers of 10 or more digits, keep the first 160 characters.

app.py
- FastAPI app. GET / returns one HTML page (no external scripts or fonts): title "Charity Lens", one line "Ask about five Wikimedia chapters: their annual reports and the charity registers.", a textarea, an "Ask" button and a "Check tools" button, a status line ("Thinking...", then "Answered in N s"), the answer as plain text, and a small table of the tool calls (tool, ok, seconds, pages) or of the checks (check, ok, error). Footer, small grey text: "Sources: annual reports of Wikimedia Australia (2019-20), Wikimedia Canada (2025), Wikimedia Foundation (2024-25), Wikimedia Polska (2025) and Wikimedia UK (2015-16), CC BY-SA 4.0. Figures extracted by us, not endorsed by the organisations. Register data: national charity registers, see the repository ATTRIBUTION.md."
- POST /api/ask with JSON {question} returns agent.answer plus 'seconds'; any exception becomes {'answer': 'Error: ...' (scrubbed, 300 characters), 'calls': []}. GET /api/check returns agent.check_tools(). The page calls the API with relative paths (api/ask, api/check).
- At the bottom: uvicorn.run(app, host='0.0.0.0', port=int(os.environ.get('DATABRICKS_APP_PORT', '8000'))).

app.yaml
command: ['python', 'app.py'] and env: WAREHOUSE_ID valueFrom sql-warehouse, SERVING_ENDPOINT valueFrom serving-endpoint, CHARITY_SCHEMA value workspace.charity_lens.

requirements.txt
fastapi, uvicorn, databricks-sdk>=0.60, openai, httpx, mcp<2 (one per line).

Do not create the app, deploy it or change any permission: only write the four files. Never put user names, emails, hosts or ids in the files. Show me each file before you save it.
```

## Clip 2: the fix for call_uc

```text
Check tools in the Charity Lens app says: report_facts and jurisdiction_summary failed with "'StatementResponse' object has no attribute 'state'". Fix call_uc in charity_lens_e10/app/agent.py only: the state is in st.status.state (not st.state), get_statement needs st.statement_id (not st.id), and treat a missing result.data_array as no rows. Change nothing else in the file and no other file. Do not deploy or run anything. Show me the diff before you save it.
```

## Clip 3: grants for the app's identity, revoke one, grant it back

```text
In the notebook "Charity Lens agent", below the existing cells, give the Charity Lens app's own identity exactly what its tools need, and nothing else. The app is called charity-lens.

Cell 1: app_identity = w.apps.get('charity-lens').service_principal_client_id. Never print, display or log app_identity or any statement that contains it. Run, with spark.sql, each statement of the Episode 9 list with the principal written as `{app_identity}` in backticks: GRANT USE CATALOG ON CATALOG workspace, GRANT USE SCHEMA ON SCHEMA workspace.charity_lens, GRANT EXECUTE ON FUNCTION for workspace.charity_lens.report_facts, report_vs_register and jurisdiction_summary, GRANT SELECT ON TABLE workspace.charity_lens.report_chunks_idx. For each statement print one line: the statement with the principal replaced by `charity-lens app`, then 'done'.

Cell 2: SHOW GRANTS on the three functions and on TABLE workspace.charity_lens.report_chunks_idx. Keep only rows whose Principal equals app_identity, and print them as: object, 'charity-lens app', ActionType. Never print the Principal value itself.

Cell 3 (run only when I say so): REVOKE EXECUTE ON FUNCTION workspace.charity_lens.report_vs_register FROM the app identity, printed the same way as cell 1.

Cell 4 (run only when I say so): GRANT EXECUTE ON FUNCTION workspace.charity_lens.report_vs_register TO the app identity again, printed the same way.

Never display user names, emails, group names or ids, and never name individual people. Do not run SHOW GRANTS on the catalog. Show me the code first, and ask before running.
```

## Clip 4: the four questions asked in the app (pasted, no Genie Code prompt)

```text
What was the Wikimedia Foundation's total income in its latest annual report, and on which page is it?
How do the Wikimedia UK report's figures compare with the register?
How many charities are in the Polish register, and what is their median income?
Jaki przychód z działalności gospodarczej odnotowało Stowarzyszenie Wikimedia Polska w 2025 roku i jaką część planu to stanowiło?
```

## Clip 5: what an outsider sees, and the stop and expiry fields

```text
In the notebook "Charity Lens agent", below the existing cells, check what an outsider sees and what the platform says about how long the app runs.

Cell 1: app = w.apps.get('charity-lens'). Send one GET request to app.url with the requests library, with no Authorization header and allow_redirects=False, timeout 30 s. Print only: the status code, and 'redirects to Databricks sign-in' if the Location header contains 'oidc' or 'login', otherwise 'other'. Never print app.url, the Location header or any host.

Cell 2: print the app's compute status and app status (state names only) and the time of the active deployment's last update in UTC, from app.compute_status.state, app.app_status.state and app.active_deployment.update_time. Then print every field name of app.as_dict() that contains 'stop' or 'expir', or 'no stop or expiry field' if there is none. Never print ids, the url, the service principal fields or the creator.

Never print user names, emails, hosts or ids. Show me the code first, and ask before running.
```
