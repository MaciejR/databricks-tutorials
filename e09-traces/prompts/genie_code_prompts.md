# Genie Code prompts for E9

The four prompts we pasted in the recordings, one per clip. All four run in the Episode 7 notebook "Charity Lens agent", appended below the Episode 8 cells, in one session, on serverless compute. Agents, traces and Genie Code are not deterministic: if the result differs from ours, use the code in `notebook/`. In every prompt the instruction to show the code first and ask before running is deliberate, so you can review before anything runs.

What the prompts write: only clip 2 writes, and only traces: four question runs into the experiment that already exists and is already bound to `workspace.charity_lens` with the table prefix `agent`. Clips 1, 3 and 4 only read. No prompt runs a GRANT or REVOKE, sets a tag, or creates or changes an endpoint, index, function, model or table. They never print tool results, report text, trace or span ids, links, user names or emails, and they never name individual people.

Two small differences from what we pasted:

- Clip 2 pasted the path of the experiment with the user name of our workspace home folder in it. Here the path is written as `{home_folder}/charity_lens_e09/charity_lens_agent_traces`, and the prompt asks for `home_folder` instead of a user name. Everything else in the prompt is as pasted.
- In clip 2 Genie Code silenced the loggers `mlflow`, `mlflow.tracing.fluent` and `mlflow.utils.databricks_sql_warehouse`; the prompt names `mlflow.tracking.fluent`. The notebook uses the names as they ran.

## Clip 1: what the agent did in Episode 8 (read-only)

```text
In the same notebook, below the existing cells, read the traces that the two measurements of Episode 8 left behind and show what the agent did on four questions. Only read: write nothing to any catalog or schema, and do not create or change any experiment, run, endpoint, index, function, table or model. Do not run the agent.

Cell 1: a dict QUESTIONS with these four ids and exact question texts:
Q06: What were the Wikimedia Foundation's total assets in its audited balance sheet?
Q08: How did the number of Wikimedia Canada monthly donors change over the past three years?
Q11: Jaki przychód z działalności gospodarczej odnotowało Stowarzyszenie Wikimedia Polska w 2025 roku i jaką część planu to stanowiło?
Q14: What was the Wikimedia Foundation's total income in its latest annual report, and on which page is it?
Find the runs named baseline and fix_rule_6 in this notebook's experiment with mlflow.search_runs(filter_string="attributes.run_name IN ('baseline', 'fix_rule_6')"). For each run, load its traces with mlflow.search_traces(run_id=..., return_type='list', max_results=50) into a dict e08_traces keyed by the run name. Keep the run ids in variables and never print them. Print only the number of traces per run.

Cell 2: for every trace whose request contains one of the four questions, walk its CHAT_MODEL spans. From each span's outputs (choices[0].message.tool_calls) collect the tool names the model called, with the file_name argument in brackets when there is one. From the messages with role 'tool' that start with '[{"file_name"' collect the page_number of every page that search_reports returned and the length of each page's 'text' (if the JSON is cut off, take the page numbers with a regular expression and leave the length empty). Build a pandas DataFrame e08_tools with the columns id, run, tools called (joined with ' > '), search_reports? ('yes' or 'no'), pages returned, characters seen per page and seconds (execution_duration / 1000, 1 decimal). Sort by id and run and display it.

Cell 3: with spark, read the page_number, the length of chunk_text as characters_on_page and instr(chunk_text, '208,567,153') as figure_starts_at for file_name 'wmf_annual_report_2024-25.pdf' and page 28 from workspace.charity_lens.gold_report_chunks, and display it. Do not display chunk_text.

Never print or display message contents, tool results, search text, any ids or links, and never name individual people. Show me the code first, and ask before running.
```

## Clip 2: traces in Unity Catalog

```text
In the same notebook, below the existing cells, ask the four questions again and write their traces to the experiment that already exists. Do not create a new experiment or a new trace location, and do not create or change any endpoint, index, function, model or table.

Cell 1: import os, time and logging. First set logging.getLogger(name).setLevel(logging.WARNING) for the names 'mlflow', 'mlflow.tracking.fluent' and 'mlflow.utils.databricks_sql_warehouse', so MLflow does not print the experiment path or warehouse details. Set os.environ['MLFLOW_TRACING_SQL_WAREHOUSE_ID'] to warehouse_id (never print it). Put the path of your own workspace home folder in a variable home_folder (never print it). Call only mlflow.set_experiment(f'{home_folder}/charity_lens_e09/charity_lens_agent_traces') — no trace_location argument; the experiment already exists and is already bound to workspace.charity_lens with prefix agent. Save exp.trace_location.full_otel_spans_table_name as SPANS and print it. Display only the tableName column of SHOW TABLES IN workspace.charity_lens LIKE 'agent_*'.

Cell 2: spans that record metadata only. Call mlflow.openai.autolog(disable=True), so automatic LLM spans do not store report text. If '_search_reports_raw' is not defined yet, save search_reports, call_uc and ask_genie as _search_reports_raw, _call_uc_raw and _ask_genie_raw. Redefine each with the same signature: open a span (RETRIEVER for search_reports, TOOL for the others), set the arguments as inputs, call the raw function and return its result. Outputs: search_reports keeps file_name, page_number, float(score) to 3 decimals and text_chars; the other two keep only {'characters': len(str(result))}.

Then a class TracedCharityLensAgent(CharityLensAgent). In __init__, after super(), set real_create = self.client.chat.completions.create. Replace self.client with this exact object, so the call path has all three attributes .chat.completions.create (a missing 'completions' layer fails): types.SimpleNamespace(chat=types.SimpleNamespace(completions=types.SimpleNamespace(create=...))). The new create opens a span named 'llm_call' (span_type CHAT_MODEL), sets inputs {'model': ..., 'messages': the number of messages}, calls real_create, and sets outputs to the tool-call names plus input_tokens=resp.usage.prompt_tokens and output_tokens=resp.usage.completion_tokens — those are the field names on usage; do not read usage.input_tokens or usage.output_tokens; use None if usage is missing.

Finally a function ask_traced(question_id, question) decorated with @mlflow.trace(name='charity_lens_question', span_type='AGENT') that calls mlflow.update_current_trace(tags={'question_id': question_id}), asks TracedCharityLensAgent() the way ask() does, and returns the final answer text.

Cell 3: first assert that '\n6. ' is not in SYSTEM_PROMPT (the agent must run with its original five rules). Then for each entry of QUESTIONS call ask_traced(id, question) and print only the id and the seconds it took. Do not print the answers.

Cell 4: with spark.sql over SPANS, wait until there are 4 traces whose root span has status.code = 'STATUS_CODE_OK' (if the count is below 4, wait 10 seconds and try again, at most 30 times). Leave any other rows already in the table; do not delete them, and do not include them in this count or in the two tables. Then, from those successful traces only, display one row per question_id: the question_id from the root span's attributes:['mlflow.spanInputs']['question_id'], the TOOL and RETRIEVER spans in start order joined with ' > ' (name plus the file_name input in brackets), and the number of search_reports spans.

Cell 5: from the same successful traces, display per question_id the root span's seconds, the number of llm_call spans, the seconds spent in llm_call spans and in tool spans, and the sum of input_tokens and output_tokens from the llm_call outputs. Round seconds to 1 decimal.

Never print or display trace ids, span ids, tool results, report text or answers, and never name individual people. Show me the code first, and ask before running.
```

## Clip 3: who may call what (read-only, nothing is granted)

```text
In the same notebook, below the existing cells, show who may call the agent's tools, using Unity Catalog. Only read: do not run any GRANT or REVOKE, and do not create or change anything.

Cell 1: one table from workspace.information_schema: the three functions in the charity_lens schema (routines) and the tables report_chunks_idx, gold_report_chunks and silver_report_facts (tables), with the columns object, type (function, or the table_type in lower case) and owner, where owner is 'you (owner)' when the owner equals current_user() and 'another principal' otherwise. Never show the owner's name. Display it.

Cell 2: run SHOW GRANTS ON FUNCTION for the three functions, SHOW GRANTS ON TABLE workspace.charity_lens.report_chunks_idx and SHOW GRANTS ON MCP SERVICE system.ai.genie_one_mcp. Drop every row whose Principal contains '@'. For each statement print the object and the remaining rows (Principal, ActionType, ObjectType), or 'no grants besides the owner' when nothing is left.

Cell 3: do not run this one, only print it: the GRANT statements that a separate identity for the Charity Lens app would need, for a principal written as `charity-lens-app` (the app's own identity, created in Episode 10): USE CATALOG on workspace, USE SCHEMA on workspace.charity_lens, EXECUTE on each of the three functions, SELECT on the index workspace.charity_lens.report_chunks_idx. Add a comment line that EXECUTE on the Genie One MCP server is already granted to all account users on system.ai.

Cell 4: from workspace.information_schema.table_tags, one row per table in charity_lens whose name starts with silver_, with the values of the tags licence and contains_pii as two columns. Do not show the other tags. Display it.

Never display user names, emails, group names or ids, and never name individual people. Show me the code first, and ask before running.
```

## Clip 4: cost and access from the system tables (read-only)

```text
In the same notebook, below the existing cells, show what the agent costs and who touched its services, from the system tables. Only read, aggregate everything, and never select a column that holds a person, an email, an id, a request text or a statement text.

Cell 1: from system.serving.endpoint_usage joined with system.serving.served_entities on served_entity_id: for today (request_time >= current_date()), one row per entity_name as model with the number of requests and the sums of input_token_count and output_token_count, sorted by requests.

Cell 2: from system.billing.usage for the last 7 days: billing_origin_product as product, usage_unit and the sum of usage_quantity rounded to 2 decimals, sorted by that sum.

Cell 3: from system.query.history for today: statement_type, the number of statements and the average total_duration_ms in seconds (1 decimal), top 8.

Cell 4: from system.access.audit for event_date = current_date() and the services mcpService, mlflowTrace, vectorSearch, aibiGenie, unityCatalog and serving: service_name, the number of events, the number of distinct user_identity.email as identities (a count only, never the values) and the time of the last event as HH:mm (UTC). Sorted by events.

Display each result with display(). Never display emails, user names, ids, request or statement texts, and never name individual people. Show me the code first, and ask before running.
```
