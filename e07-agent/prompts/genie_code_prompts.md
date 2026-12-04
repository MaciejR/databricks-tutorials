# Genie Code prompts for E7

The four prompts we pasted in the recordings, one per clip. Clips 1 and 2 run in the SQL editor, clips 3 and 4 in one notebook on serverless compute (clip 4 continues in the notebook of clip 3). Agents are not deterministic: if the result differs from ours, use the code in `sql/` and `notebook/`. In every prompt the instruction to show the code first and ask before running is deliberate, so you can review before anything runs.

Two edits for publication. First, the prompts we pasted also named a private working schema in the list of places not to write to. We removed that name; the rule itself ("write only to workspace.charity_lens") is unchanged. Second, in the clip 3 prompt the MCP URL query string was written out as a literal; here it is described in words (the parameter `o` is your workspace id). The code that Genie Code wrote is the same either way.

## Clip 1: clean the country lists into a view (SQL editor)

```text
In the SQL editor, create the view workspace.charity_lens.silver_report_facts_clean over workspace.charity_lens.silver_report_facts. Write only to the workspace.charity_lens schema. Do not use workspace.default or any other catalog or schema, do not create a pipeline, and do not ALTER, UPDATE, INSERT into, REPLACE or DROP any existing table.

In silver_report_facts the column programme_countries is an ARRAY<STRING> whose elements are JSON strings such as {"value":"Poland"}. In the view, unwrap every element with from_json(x, 'value STRING').value (use transform) and call the result programme_countries_clean (ARRAY<STRING>). Then keep a country only if it is the organisation's own organisation_country, or if the country is found in that report's own text. To get the text, build one lowercase string per file_name by concatenating chunk_text from workspace.charity_lens.gold_report_chunks (concat_ws and collect_list, grouped by file_name) and test the country with rlike. Match the lowercase country name; for these countries also accept these local-language stems: Ukraine 'ukrain'; Poland 'polsk|polsce'; Portugal 'portugal'; Italy 'włoch'; Austria 'austri'; Switzerland 'szwajcar'. Never read workspace.charity_lens.bronze_report_pages.

The view must return exactly these columns: file_name, organisation, organisation_country, report_period, period_start_year, total_income, income_page, total_expenditure, expenditure_page, currency, programme_countries_clean. Do not select headline_activities, and do not select any bronze or chunk text into the output.

Never extract, store, or show people's names. Show me the SQL first, and ask before running. After the view is created, run one SELECT that joins the view to silver_report_facts on file_name and shows only these three columns, ordered by organisation: organisation, programme_countries as before_cleaning, programme_countries_clean as after_cleaning. Never use SELECT * and never show headline_activities.
```

## Clip 2: three functions the agent can call (SQL editor)

```text
In the SQL editor, create three SQL table functions in workspace.charity_lens that an agent can call as tools. Write only to the workspace.charity_lens schema. Do not use workspace.default or any other catalog or schema, do not create a pipeline, and do not change any existing table or view.

1. workspace.charity_lens.report_facts(file_name STRING): returns the one row for that report from the view workspace.charity_lens.silver_report_facts_clean, with the columns file_name, organisation, report_period, total_income, income_page, total_expenditure, expenditure_page, currency and programme_countries_clean. Do not read silver_report_facts, headline_activities or any bronze table.
2. workspace.charity_lens.report_vs_register(file_name STRING): returns the one row for that report from workspace.charity_lens.gold_report_vs_register, with the columns organisation, report_period, register_fy_end, report_income, register_income, currency and comparison.
3. workspace.charity_lens.jurisdiction_summary(jurisdiction STRING): returns the one row for that jurisdiction code (AU, CA, GB-EAW, PL, US) from workspace.charity_lens.gold_jurisdiction_summary, with the columns jurisdiction, currency, organisations, share_with_income, median_income_local and median_basis.

Name the parameters exactly file_name and jurisdiction. Qualify every column with a table alias and qualify the parameter with the function name in the WHERE clause (for example WHERE c.file_name = report_facts.file_name), so a column is never compared with itself. Give every function a COMMENT that says in one plain sentence what it returns and when a total is NULL, and give every parameter a COMMENT with an example value. The comments are what the agent will read as the tool description.

Never extract, store, or show people's names. Show me the SQL first, and ask before running. After the functions are created, run these three calls as three separate statements and show only their results: SELECT * FROM workspace.charity_lens.report_facts('wmf_annual_report_2024-25.pdf'); SELECT * FROM workspace.charity_lens.jurisdiction_summary('AU'); SELECT * FROM workspace.charity_lens.report_vs_register('wmf_annual_report_2024-25.pdf').
```

## Clip 3: the tools, in a notebook

```text
In a new notebook (serverless), build the three kinds of tools for the Charity Lens agent, one cell each, and test each once. Write only to the workspace.charity_lens schema (this notebook creates no tables). Do not use workspace.default or any other catalog or schema, and do not create or change any endpoint, index, function or table.

Cell 1: %pip install -U -q "mlflow[databricks]>=3.14" databricks-agents "unitycatalog-ai[databricks]" databricks-sdk databricks-openai "mcp<2" httpx openai nest_asyncio, then restart Python in the next cell.
Cell 2: import what is needed, create a WorkspaceClient (workspace authentication, no tokens in code) and call mlflow.tracing.disable_notebook_display(). Define search_reports(question, file_name=None): query the AI Search index workspace.charity_lens.report_chunks_idx with the WorkspaceClient (w.vector_search_indexes.query_index, columns file_name, page_number and chunk_text, num_results 3, and a filters_json of {"file_name": file_name} only when file_name is given). Return a list of dicts with file_name, page_number (cast to int, the index returns a float), text (chunk_text cut to 1500 characters) and score. Test it with search_reports('What financial goal did Wikimedia Polska set for 2025?', 'wmpl_raport_zarzadu_2025.pdf') and print only file_name, page_number and score of each hit. Never print or display text.
Cell 3: define call_uc(name, **args) that runs a Unity Catalog function in workspace.charity_lens with unitycatalog.ai.core.databricks.DatabricksFunctionClient (client=w, warehouse_id taken from the first entry of w.warehouses.list(); never print the warehouse id) and returns res.value (a CSV text of the result rows), or the error text if res.error is set. Test it with call_uc('report_facts', file_name='wmf_annual_report_2024-25.pdf'): parse the CSV text with pandas and print only organisation, total_income, income_page and currency of the first row.
Cell 4: define ask_genie(question) that calls the Genie One MCP server with the mcp Python SDK over streamable HTTP. The URL is the workspace host from w.config.host (no trailing slash) plus '/ai-gateway/mcp-services/system.ai.genie_one_mcp' plus a query string with the single parameter o, whose value is str(w.get_workspace_id()). Authenticate with w.config.authenticate() headers, use an httpx AsyncClient with a 200 second timeout and a ClientSession with read_timeout_seconds=datetime.timedelta(seconds=180) (a timedelta, not an int). Call the tool genie_ask with {'question': question}, parse the JSON text to get response_id and conversation_id, then call genie_poll_response with those two ids every 5 seconds until the returned text no longer starts with 'Still running' (give up after 150 seconds). Before returning, remove HTML comments, <details> blocks, fenced code blocks, markdown anchors like [text](#...), a '**Status:** completed' line and every http(s) link from the text. Make it work inside a notebook that already runs an event loop (nest_asyncio). Never print or log the URL, the host, the workspace id or any link. Test it once with ask_genie('How many charities are registered in Australia, and what is their median income?') and print the elapsed seconds and only the first non-empty line of the answer.

Never print or display chunk_text or any report text, and never name individual people. Show me the code first, and ask before running.
```

## Clip 4: the agent and four donor questions (same notebook)

```text
In the same notebook, below the existing cells, add the Charity Lens agent and ask it four donor questions. Use the helper functions search_reports, call_uc and ask_genie that already exist in this notebook. Write nothing to any catalog or schema, and do not create or change any endpoint, index, function, table or model.

Cell 1: a variable SYSTEM_PROMPT with exactly this text:
You are Charity Lens, an assistant that answers donors' questions about charities. Use your tools; never answer from memory.
Rules:
1. For anything an annual report says, call search_reports (add file_name when the question names one organisation) or report_facts, and cite every report-based statement as [file_name, p. N] using the page_number the tool returned.
2. For register numbers (counts, medians) use jurisdiction_summary or ask_genie and name the source as "register". Report figures and register figures are different things: say which is which, and state the currency and the year.
3. If the tools do not return the answer, reply exactly "Not in the reports." and add one sentence on what was checked. Never guess, and never add up line items to invent a total. An amount for one grant or programme is not an organisation's total income.
4. Never name individual people.
5. Keep answers to three sentences or fewer.

Cell 2: the tool list in the OpenAI tool format, five tools: search_reports(question, file_name optional; the five file names are wmau_annual_report_2019-20.pdf, wmca_annual_report_2025.pdf, wmf_annual_report_2024-25.pdf, wmpl_raport_zarzadu_2025.pdf, wmuk_annual_review_2015-16.pdf); report_facts(file_name); report_vs_register(file_name); jurisdiction_summary(jurisdiction, a code such as AU, CA, GB-EAW, PL or US); ask_genie(question, for free-form number questions about the registers). report_facts, report_vs_register and jurisdiction_summary run through call_uc.
Cell 3: a class CharityLensAgent(ResponsesAgent) from mlflow.pyfunc. Its predict method calls the chat model databricks-meta-llama-3-3-70b-instruct through databricks_openai.DatabricksOpenAI(workspace_client=w) (the databricks-openai package is already installed; do not use the deprecated w.serving_endpoints.get_open_ai_client()), with the system prompt, the tool list, temperature 0 and max_tokens 700. Loop at most 6 times: when the model returns tool calls, run each one, append the result as a tool message (JSON, cut to 4000 characters, a tool error becomes a short text and does not stop the loop), and call the model again; when it answers without tool calls, return that text with self.create_text_output_item. Do not use any other model, and do not name a Foundation Model other than that one.
Cell 4: a helper ask(question) that creates the agent, calls predict with one user message and prints only the final answer text. Never print tool results, search text or traces.
Cells 5 to 8, one question per cell, each calling ask: 'What financial goal did Wikimedia Polska set for 2025, and was it met?' then 'Does the Wikimedia Foundation's reported income match what the US register says?' then 'How much did Wikimedia Australia spend in 2019-20?' then 'What were Stowarzyszenie Wikimedia Polska's total income and total expenditure in 2025?'.

Never display chunk_text, bronze content or any report text, and never name individual people. Show me the code first, and ask before running the cells.
```
