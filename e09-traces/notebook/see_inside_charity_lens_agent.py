# Databricks notebook source
# E9: see inside the Charity Lens agent (traces, grants, system tables)
#
# Append these cells below the Episode 7 agent cells and the Episode 8 cells, in the same session
# (serverless compute). They need the Episode 7 objects: w, warehouse_id, search_reports, call_uc,
# ask_genie, CharityLensAgent, ResponsesAgentRequest and SYSTEM_PROMPT (the original five-rule prompt).
# If the Episode 8 session still holds the rule-6 prompt, run SYSTEM_PROMPT = SYSTEM_PROMPT_V1 first.
#
# These are the final versions that ran in our recordings on 4 December 2026, written by Genie Code from
# the prompts in prompts/. Differences from the recording (the code was not re-run after them):
#   1. Cell 4 takes the path of your own workspace home folder from the variable HOME_FOLDER. On camera
#      it was built from the user name and never printed.
#   2. Cell 4 also silences 'mlflow.tracking.fluent' (the recording silenced 'mlflow.tracing.fluent').
#   3. Cell 4 also contains a block that creates the trace experiment when it does not exist yet. It did
#      not run on camera (the experiment already existed); see PUBLISH_PACKAGE for how it was tested.
#   4. In cells 7 and 8 the first lines of the SQL (the CTE 's' that selects the columns) were not on
#      screen after Genie Code's last edit. They are written here as in the version before that edit,
#      plus the one change Genie Code reported: 's' now projects status.code AS status_code and 'root'
#      filters on it. The outputs of cells 7 and 8 matched the take.
# Nothing here runs a GRANT or REVOKE, and nothing sets a tag on the experiment or on any table (each of
# the four traces carries one tag, question_id). The only writes are the four traces of cell 6.

# COMMAND ----------

# --- Cell 1 (clip 1): load the traces that the two Episode 8 measurements left behind
import mlflow

QUESTIONS = {
    'Q06': "What were the Wikimedia Foundation's total assets in its audited balance sheet?",
    'Q08': "How did the number of Wikimedia Canada monthly donors change over the past three years?",
    'Q11': "Jaki przychód z działalności gospodarczej odnotowało Stowarzyszenie Wikimedia Polska w 2025 roku i jaką część planu to stanowiło?",
    'Q14': "What was the Wikimedia Foundation's total income in its latest annual report, and on which page is it?",
}

_e08_runs = mlflow.search_runs(
    filter_string="attributes.run_name IN ('baseline', 'fix_rule_6')"
)
e08_run_ids = {row['tags.mlflow.runName']: row['run_id']  # kept in a variable, never printed
               for _, row in _e08_runs.iterrows()}

e08_traces = {}
for _run_name, _run_id in e08_run_ids.items():
    e08_traces[_run_name] = mlflow.search_traces(
        run_id=_run_id, return_type='list', max_results=50
    )

print({name: len(traces) for name, traces in e08_traces.items()})

# COMMAND ----------

# --- Cell 2 (clip 1): which tools did the agent call, and which pages came back?
import json
import re

import pandas as pd

PAGE_IN_JSON = re.compile(r'"page_number":\s*"?(\d+)"?')


def _tool_calls_of(span):
    'Tool names called by a CHAT_MODEL span, with file_name in brackets when given.'
    out = span.outputs or {}
    if not isinstance(out, dict):
        return []
    calls = []
    for choice in out.get('choices') or []:
        for tc in (choice.get('message') or {}).get('tool_calls') or []:
            fn = tc.get('function', {})
            name = fn.get('name') or '?'
            try:
                args = json.loads(fn.get('arguments') or '{}')
            except Exception:
                args = {}
            file_name = args.get('file_name')
            calls.append(f'{name} ({file_name})' if file_name else name)
    return calls


def _pages_of(span, seen):
    "Pages and text lengths that search_reports returned in this span's tool messages."
    inputs = span.inputs or {}
    if not isinstance(inputs, dict):
        return []
    pages = []
    for msg in inputs.get('messages') or []:
        if msg.get('role') != 'tool':
            continue
        content = str(msg.get('content') or '')
        if not content.startswith('[{"file_name"'):
            continue
        if content[:200] in seen:  # the same tool message repeats in later spans
            continue
        seen.add(content[:200])
        try:
            for d in json.loads(content):
                pages.append((str(d.get('page_number')), len(d.get('text') or '')))
        except Exception:  # JSON cut off: page numbers by regex, length empty
            pages += [(m.group(1), '') for m in PAGE_IN_JSON.finditer(content)]
    return pages


rows = []
for run_name, traces in e08_traces.items():
    for trace in traces:
        request = str(trace.data.request)
        qid = next((q for q, text in QUESTIONS.items() if text in request), None)
        if qid is None:
            continue
        tools, pages, seen = [], [], set()
        for span in trace.data.spans:
            if span.span_type != 'CHAT_MODEL':
                continue
            tools += _tool_calls_of(span)
            pages += _pages_of(span, seen)
        rows.append({
            'id': qid,
            'run': run_name,
            'tools_called': ' > '.join(tools) if tools else '-',
            'search_reports?': 'yes' if any(t.startswith('search_reports') for t in tools) else 'no',
            'pages_returned': ', '.join(p for p, _ in pages) or '-',
            'characters_seen_per_page': ', '.join(str(n) for _, n in pages) or '-',
            'seconds': round(trace.info.execution_duration / 1000, 1),
        })
e08_tools = pd.DataFrame(rows).sort_values(['id', 'run']).reset_index(drop=True)
display(e08_tools)

# COMMAND ----------

# --- Cell 3 (clip 1): where does the income figure sit on page 28 of the Foundation report?
# Only lengths and a position are shown, never the page text.
spark.sql("""
    SELECT page_number,
           length(chunk_text) AS characters_on_page,
           instr(chunk_text, '208,567,153') AS figure_starts_at
    FROM workspace.charity_lens.gold_report_chunks
    WHERE file_name = 'wmf_annual_report_2024-25.pdf' AND page_number = 28
""").display()

# COMMAND ----------

# --- Cell 4 (clip 2): bind to the trace experiment (create it first if it does not exist yet)
import logging
import os
import time

for _name in ('mlflow', 'mlflow.tracking.fluent', 'mlflow.tracing.fluent',
              'mlflow.utils.databricks_sql_warehouse'):
    logging.getLogger(_name).setLevel(logging.WARNING)  # no experiment path or warehouse info

os.environ['MLFLOW_TRACING_SQL_WAREHOUSE_ID'] = warehouse_id  # from the Episode 7 cells, never printed

# Your own workspace home folder (the folder named after your user name). Set it here; never print it,
# never commit it. On camera the path was built from the user name.
HOME_FOLDER = None
assert HOME_FOLDER, 'set HOME_FOLDER to the path of your own workspace home folder'

TRACE_SCHEMA = 'charity_lens'   # where the six trace tables live: workspace.<TRACE_SCHEMA>
TRACE_PREFIX = 'agent'          # table prefix: agent_otel_spans, agent_trace_unified, ...
EXP_FOLDER = 'charity_lens_e09'
EXP_NAME = 'charity_lens_agent_traces'
EXPERIMENT_PATH = f'{HOME_FOLDER}/{EXP_FOLDER}/{EXP_NAME}'

# NOT on camera: the experiment already existed. The trace location can only be set when an experiment
# is created, so on a fresh workspace this block creates it with the Unity Catalog location (and the
# six tables). If the experiment exists, it does nothing.
from mlflow.entities.trace_location import UnityCatalog

if mlflow.get_experiment_by_name(EXPERIMENT_PATH) is None:
    w.workspace.mkdirs(f'{HOME_FOLDER}/{EXP_FOLDER}')
    mlflow.set_experiment(
        EXPERIMENT_PATH,
        trace_location=UnityCatalog(
            catalog_name='workspace', schema_name=TRACE_SCHEMA, table_prefix=TRACE_PREFIX),
    )

# On camera, this was the only experiment code: it exists already; no trace_location argument
exp = mlflow.set_experiment(EXPERIMENT_PATH)
SPANS = exp.trace_location.full_otel_spans_table_name
print(SPANS)
display(spark.sql(f"SHOW TABLES IN workspace.{TRACE_SCHEMA} LIKE '{TRACE_PREFIX}_*'").select('tableName'))

# COMMAND ----------

# --- Cell 5 (clip 2): spans that keep metadata only, and a client wrapper that counts tokens
import types

from mlflow.entities import SpanType

mlflow.openai.autolog(disable=True)  # automatic LLM spans would store the report text

if '_search_reports_raw' not in globals():  # keep the originals once
    _search_reports_raw, _call_uc_raw, _ask_genie_raw = search_reports, call_uc, ask_genie


def search_reports(question, file_name=None):
    'Same search, but the span records only hit metadata (no report text).'
    with mlflow.start_span(name='search_reports', span_type=SpanType.RETRIEVER) as span:
        span.set_inputs({'question': question, 'file_name': file_name})
        result = _search_reports_raw(question, file_name)
        span.set_outputs([
            {'file_name': h['file_name'], 'page_number': h['page_number'],
             'score': round(float(h['score']), 3), 'text_chars': len(h['text'])}
            for h in result
        ])
    return result


def call_uc(name, **args):
    'Same UC call, but the span records only the result length.'
    with mlflow.start_span(name='call_uc', span_type=SpanType.TOOL) as span:
        span.set_inputs({'name': name, **args})
        result = _call_uc_raw(name, **args)
        span.set_outputs({'characters': len(str(result))})
    return result


def ask_genie(question):
    'Same Genie question, but the span records only the answer length.'
    with mlflow.start_span(name='ask_genie', span_type=SpanType.TOOL) as span:
        span.set_inputs({'question': question})
        result = _ask_genie_raw(question)
        span.set_outputs({'characters': len(str(result))})
    return result


class TracedCharityLensAgent(CharityLensAgent):
    'Same agent, but each LLM call is traced with metadata only (no messages).'

    def __init__(self):
        super().__init__()
        real_create = self.client.chat.completions.create

        def traced_create(**kwargs):
            with mlflow.start_span(name='llm_call', span_type=SpanType.CHAT_MODEL) as span:
                span.set_inputs({'model': kwargs.get('model'),
                                 'messages': len(kwargs.get('messages') or [])})
                resp = real_create(**kwargs)
                usage = getattr(resp, 'usage', None)  # prompt_tokens/completion_tokens, not input/output
                span.set_outputs({
                    'tool_calls': [tc.function.name
                                   for c in (resp.choices or [])
                                   for tc in (c.message.tool_calls or [])],
                    'input_tokens': usage.prompt_tokens if usage else None,
                    'output_tokens': usage.completion_tokens if usage else None,
                })
                return resp

        # Replacing create() on the real client in place had no effect in a test. A stand-in object
        # with all three layers (chat.completions.create) does; a missing 'completions' layer fails.
        self.client = types.SimpleNamespace(
            chat=types.SimpleNamespace(completions=types.SimpleNamespace(create=traced_create)))


@mlflow.trace(name='charity_lens_question', span_type='AGENT')
def ask_traced(question_id, question):
    'Ask exactly like ask(), but traced, and return the final answer text.'
    mlflow.update_current_trace(tags={'question_id': question_id})
    agent = TracedCharityLensAgent()
    request = ResponsesAgentRequest(
        input=[{'role': 'user',
                'content': [{'type': 'input_text', 'text': question}]}]
    )
    response = agent.predict(request)

    def _text(item):
        'Final-answer text from an output item, wherever the interface puts it.'
        d = item if isinstance(item, dict) else (
            item.model_dump(exclude_none=True) if hasattr(item, 'model_dump') else {}
        )
        if d.get('text'):
            return d['text']
        content = d.get('content')
        if isinstance(content, str) and content:
            return content
        if isinstance(content, list):
            parts = [p.get('text', '') if isinstance(p, dict)
                     else str(getattr(p, 'text', '') or '') for p in content]
            return ''.join(parts) or None
        return None

    for item in response.output:
        text = _text(item)
        if text:
            return text
    return ''

# COMMAND ----------

# --- Cell 6 (clip 2): ask the four questions traced (the answers are returned, never printed)
assert '\n6. ' not in SYSTEM_PROMPT  # the agent must run with its original five rules

for qid, question in QUESTIONS.items():
    start = time.time()
    ask_traced(qid, question)
    print(qid, f'{time.time() - start:.1f} s')

# COMMAND ----------

# --- Cell 7 (clip 2): tool spans per question, from the spans table (successful traces only)
for _attempt in range(30):  # traces land in the table within about half a minute
    _ok = spark.sql(f"""
        SELECT count(DISTINCT trace_id) AS n
        FROM {SPANS}
        WHERE name = 'charity_lens_question'
          AND status.code = 'STATUS_CODE_OK'
    """).first()['n']  # error rows from earlier failed attempts stay in the table and never count here
    if _ok >= 4:
        break
    time.sleep(10)

spark.sql(f"""
    WITH s AS (
        SELECT trace_id, name, start_time_unix_nano,
               variant_get(attributes, "$['mlflow.spanType']", 'string')   AS span_type,
               variant_get(attributes, "$['mlflow.spanInputs']", 'string') AS inputs_json,
               status.code AS status_code
        FROM {SPANS}
    ),
    root AS (  -- the successful traces only
        SELECT trace_id,
               get_json_object(inputs_json, '$.question_id') AS question_id
        FROM s
        WHERE name = 'charity_lens_question'
          AND status_code = 'STATUS_CODE_OK'
    ),
    steps AS (
        SELECT s.trace_id, s.name, s.start_time_unix_nano,
               CASE WHEN get_json_object(s.inputs_json, '$.file_name') IS NOT NULL
                    THEN concat(s.name, ' (',
                                get_json_object(s.inputs_json, '$.file_name'), ')')
                    ELSE s.name END AS step
        FROM s
        JOIN root ON s.trace_id = root.trace_id
        WHERE s.span_type IN ('TOOL', 'RETRIEVER')
    )
    SELECT r.question_id,
           coalesce(nullif(array_join(
               transform(array_sort(array_agg(struct(st.start_time_unix_nano, st.step))),
                         x -> x.step), ' > '), ''), '-') AS tool_and_retriever_spans,
           count_if(st.name = 'search_reports')                               AS search_reports_spans
    FROM root r
    LEFT JOIN steps st ON r.trace_id = st.trace_id
    GROUP BY r.question_id
    ORDER BY question_id
""").display()

# COMMAND ----------

# --- Cell 8 (clip 2): time and tokens per question, from the same spans
spark.sql(f"""
    WITH s AS (
        SELECT trace_id, name, start_time_unix_nano, end_time_unix_nano,
               variant_get(attributes, "$['mlflow.spanType']", 'string')    AS span_type,
               variant_get(attributes, "$['mlflow.spanInputs']", 'string')  AS inputs_json,
               variant_get(attributes, "$['mlflow.spanOutputs']", 'string') AS outputs_json,
               status.code AS status_code
        FROM {SPANS}
    ),
    root AS (  -- the successful traces only
        SELECT trace_id,
               get_json_object(inputs_json, '$.question_id')          AS question_id,
               (end_time_unix_nano - start_time_unix_nano) / 1000000000 AS seconds
        FROM s
        WHERE name = 'charity_lens_question'
          AND status_code = 'STATUS_CODE_OK'
    ),
    work AS (
        SELECT s.trace_id, s.name, s.span_type,
               (s.end_time_unix_nano - s.start_time_unix_nano) / 1000000000 AS seconds,
               s.outputs_json
        FROM s
        JOIN root ON s.trace_id = root.trace_id
        WHERE s.name = 'llm_call' OR s.span_type IN ('TOOL', 'RETRIEVER')
    )
    SELECT r.question_id                                             AS question_id,
           round(r.seconds, 1)                                       AS root_span_seconds,
           count_if(w.name = 'llm_call')                             AS llm_call_spans,
           round(coalesce(sum(CASE WHEN w.name = 'llm_call'
                                   THEN w.seconds END), 0), 1) AS llm_call_seconds,
           round(coalesce(sum(CASE WHEN w.span_type IN ('TOOL', 'RETRIEVER')
                                   THEN w.seconds END), 0), 1)  AS tool_span_seconds,
           coalesce(sum(CASE WHEN w.name = 'llm_call'
                             THEN coalesce(cast(get_json_object(w.outputs_json, '$.input_tokens') AS BIGINT), 0)
                                + coalesce(cast(get_json_object(w.outputs_json, '$.output_tokens') AS BIGINT), 0)
                             ELSE 0 END), 0)                         AS input_plus_output_tokens
    FROM root r
    LEFT JOIN work w ON r.trace_id = w.trace_id
    GROUP BY r.question_id, r.seconds
    ORDER BY question_id
""").display()

# COMMAND ----------

# --- Cell 9 (clip 3): the six objects the agent's tools use, and who owns them
# Owners are shown as 'you (owner)' or 'another principal', never by name.
display(spark.sql("""
SELECT object, type, owner
FROM (
  SELECT routine_name AS object,
         'function' AS type,
         CASE WHEN routine_owner = current_user()
              THEN 'you (owner)' ELSE 'another principal' END AS owner
  FROM workspace.information_schema.routines
  WHERE routine_schema = 'charity_lens' AND routine_type = 'FUNCTION'
  UNION ALL
  SELECT table_name,
         lower(table_type),
         CASE WHEN table_owner = current_user()
              THEN 'you (owner)' ELSE 'another principal' END
  FROM workspace.information_schema.tables
  WHERE table_schema = 'charity_lens'
    AND table_name IN ('report_chunks_idx', 'gold_report_chunks', 'silver_report_facts')
)
ORDER BY type, object
"""))

# COMMAND ----------

# --- Cell 10 (clip 3): SHOW GRANTS per tool
grants_targets = (
    [('FUNCTION ' + f, f'SHOW GRANTS ON FUNCTION workspace.charity_lens.{f}')
     for f in ('report_facts', 'report_vs_register', 'jurisdiction_summary')]
    + [('TABLE report_chunks_idx',
        'SHOW GRANTS ON TABLE workspace.charity_lens.report_chunks_idx'),
       ('MCP SERVICE genie_one_mcp',
        'SHOW GRANTS ON MCP SERVICE system.ai.genie_one_mcp')]
)

for obj, stmt in grants_targets:
    rows = [{k.lower(): v for k, v in r.asDict().items()}
            for r in spark.sql(stmt).collect()]
    # drop every user principal; only non-user grantees may be shown
    rows = [r for r in rows if '@' not in (r.get('principal') or '')]
    print(obj)
    if rows:
        for r in rows:
            print(f"  {r.get('principal')}  {r.get('actiontype')}  {r.get('objecttype')}")
    else:
        print('  no grants besides the owner')
    print()

# COMMAND ----------

# --- Cell 11 (clip 3): app grants, printed only
# print only: never execute these. The app identity is created in Episode 10.
print('Grants the app identity charity-lens-app would need (NOT executed):')
print()
print('GRANT USE CATALOG ON CATALOG workspace TO `charity-lens-app`;')
print('GRANT USE SCHEMA ON SCHEMA workspace.charity_lens TO `charity-lens-app`;')
for f in ('report_facts', 'report_vs_register', 'jurisdiction_summary'):
    print(f'GRANT EXECUTE ON FUNCTION workspace.charity_lens.{f} TO `charity-lens-app`;')
print('GRANT SELECT ON TABLE workspace.charity_lens.report_chunks_idx TO `charity-lens-app`;')
print()
print('-- EXECUTE on the Genie One MCP server is already granted to all account users on system.ai.')

# COMMAND ----------

# --- Cell 12 (clip 3): licence and personal-data tags on the register tables
# (the tags themselves were set in Episodes 4 and 5; this cell only reads them)
display(spark.sql("""
SELECT table_name,
       max(CASE WHEN tag_name = 'licence' THEN tag_value END) AS licence,
       max(CASE WHEN tag_name = 'contains_pii' THEN tag_value END) AS contains_pii
FROM workspace.information_schema.table_tags
WHERE schema_name = 'charity_lens' AND table_name RLIKE '^silver_'
GROUP BY table_name
ORDER BY table_name
"""))

# COMMAND ----------

# --- Cell 13 (clip 4): requests and tokens per model today (UTC), workspace-wide
display(spark.sql("""
SELECT e.entity_name AS model,
       count(*) AS requests,
       sum(u.input_token_count) AS input_tokens,
       sum(u.output_token_count) AS output_tokens
FROM system.serving.endpoint_usage u
JOIN system.serving.served_entities e
  ON u.served_entity_id = e.served_entity_id
WHERE u.request_time >= current_date()
GROUP BY e.entity_name
ORDER BY requests DESC
"""))

# COMMAND ----------

# --- Cell 14 (clip 4): usage by product, last 7 days
display(spark.sql("""
SELECT billing_origin_product AS product,
       usage_unit,
       round(sum(usage_quantity), 2) AS total_usage
FROM system.billing.usage
WHERE usage_date >= current_date() - INTERVAL 7 DAYS
GROUP BY billing_origin_product, usage_unit
ORDER BY total_usage DESC
"""))

# COMMAND ----------

# --- Cell 15 (clip 4): SQL statements today (UTC): counts and average duration only
display(spark.sql("""
SELECT statement_type,
       count(*) AS statements,
       round(avg(total_duration_ms) / 1000, 1) AS avg_seconds
FROM system.query.history
WHERE start_time >= current_date()
GROUP BY statement_type
ORDER BY statements DESC
LIMIT 8
"""))

# COMMAND ----------

# --- Cell 16 (clip 4): audit events by service today (UTC); identities are counted, never listed
# Genie Code's first version used AT TIME ZONE, which this SQL dialect rejects (PARSE_SYNTAX_ERROR);
# convert_timezone is the fix it made through Diagnose.
display(spark.sql("""
SELECT service_name,
       count(*) AS events,
       count(DISTINCT user_identity.email) AS identities,
       date_format(convert_timezone('UTC', max(event_time)), 'HH:mm') AS last_event_utc
FROM system.access.audit
WHERE event_date = current_date()
  AND service_name IN ('mcpService', 'mlflowTrace', 'vectorSearch',
                       'aibiGenie', 'unityCatalog', 'serving')
GROUP BY service_name
ORDER BY events DESC
"""))
