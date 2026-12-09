# Databricks notebook source
# E10: the Charity Lens agent as an app - the notebook cells (fix the cut, grants for the app identity, outsider check)
#
# Append these cells below the Episode 7 agent cells (and the Episode 9 cells), in the same session (serverless
# compute). They need the Episode 7 objects: w, search_reports, CharityLensAgent, ResponsesAgentRequest,
# SYSTEM_PROMPT, INDEX_NAME, json. If you run them in a fresh session, run the Episode 7 setup cells first: our
# first recording of cell 3 failed with a NameError ('w' is not defined) because we had not.
# The app itself (app/) must exist under the name charity-lens before cells 3 to 8 run.
#
# Cells 1-2 (clip 1): written by Genie Code from clip1_prompt. Cells 3-6 (clip 3): from clip3_prompt; cells 5 and 6
# run only when you say so (revoke and grant back). Cells 7-8 (clip 5): from clip5_prompt.
# These are the final versions that ran in the recordings of 6 and 9 December 2026. Nothing prints the app's
# identity: it stays in the variable app_identity. Cells 3 to 6 change permissions on workspace.charity_lens.

# COMMAND ----------

# DBTITLE 1,search_reports_v2 — whole page, Q14 cut measured
def search_reports_v2(question, file_name=None):
    """Top 3 report pages for a question, optionally restricted to one file.
    Same as search_reports, but 'text' is the whole chunk_text, not the
    first 1,500 characters."""
    filters_json = json.dumps({'file_name': file_name}) if file_name else None
    resp = w.vector_search_indexes.query_index(
        index_name=INDEX_NAME,
        columns=['file_name', 'page_number', 'chunk_text'],
        query_text=question,
        num_results=3,
        filters_json=filters_json,
    )
    return [
        {
            'file_name': hit[0],
            'page_number': int(float(hit[1])),  # the index returns a float
            'text': hit[2],  # the whole page, no 1,500-character cut
            'score': hit[3],
        }
        for hit in resp.result.data_array
    ]

# --- Q14: the 1,500-character cut, before and after ---
Q14 = "What was the Wikimedia Foundation's total income in its latest annual report, and on which page is it?"
for label, fn in (("before: first 1,500 characters", search_reports),
                  ('after: whole page', search_reports_v2)):
    hits = fn(Q14, 'wmf_annual_report_2024-25.pdf')
    pages = [h['page_number'] for h in hits]
    lengths = [len(h['text']) for h in hits]
    found = any('208,567,153' in h['text'] for h in hits)
    print(f'{label} | pages {pages} | lengths {lengths} | figure found: {found}')
# COMMAND ----------
# DBTITLE 1,Q14 — rule 6 before and after the cut fix
# --- Q14 with the Episode 8 rule 6, before and after the tool fix ---
if 'SYSTEM_PROMPT_V1' not in globals():
    SYSTEM_PROMPT_V1 = SYSTEM_PROMPT  # keep the original prompt once

RULE_6 = '\n6. Before you reply "Not in the reports.", call search_reports for the named organisation (set file_name) with the key words of the question and read all three pages. If a page states the figure that was asked for, answer with it and cite it; if it is only one grant or one programme, say so.'
SYSTEM_PROMPT = SYSTEM_PROMPT_V1 + RULE_6


class CharityLensAgentV2(CharityLensAgent):
    'Same agent, but tool results keep 16,000 characters — three whole pages do not fit in 4,000.'

    def _run_tool(self, name, args):
        try:
            if name == 'search_reports':
                result = search_reports(**args)
            elif name in ('report_facts', 'report_vs_register', 'jurisdiction_summary'):
                result = call_uc(name, **args)
            elif name == 'ask_genie':
                result = ask_genie(args['question'])
            else:
                return f'Unknown tool {name}.'
            return json.dumps(result)[:16000]  # three whole pages do not fit in 4,000
        except Exception as e:  # a tool error must not stop the loop
            return f'Tool error: {e}'[:300]


def ask_with(agent_cls, question):
    'Same as the ask helper, but with the agent class given.'
    agent = agent_cls()
    request = ResponsesAgentRequest(
        input=[{'role': 'user',
                'content': [{'type': 'input_text', 'text': question}]}]
    )
    response = agent.predict(request)

    def _text(item):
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
            print(text)
            return


# before: rule 6, but search_reports still cuts each page at 1,500 characters
print('before:')
ask_with(CharityLensAgent, Q14)

# after: the whole page reaches the model (tool JSON capped at 16,000 chars)
search_reports_v1 = search_reports
search_reports = search_reports_v2
print('after:')
ask_with(CharityLensAgentV2, Q14)

# restore the original prompt and tool
SYSTEM_PROMPT = SYSTEM_PROMPT_V1
search_reports = search_reports_v1
print('prompt and tool restored')
# COMMAND ----------
# DBTITLE 1,App identity — grant what the tools need
# Grant the charity-lens app identity exactly what its tools need — nothing else.
# app_identity is never printed, displayed or logged.
app_identity = w.apps.get('charity-lens').service_principal_client_id

_grant_stmts = [
    f'GRANT USE CATALOG ON CATALOG workspace TO `{app_identity}`',
    f'GRANT USE SCHEMA ON SCHEMA workspace.charity_lens TO `{app_identity}`',
    f'GRANT EXECUTE ON FUNCTION workspace.charity_lens.report_facts TO `{app_identity}`',
    f'GRANT EXECUTE ON FUNCTION workspace.charity_lens.report_vs_register TO `{app_identity}`',
    f'GRANT EXECUTE ON FUNCTION workspace.charity_lens.jurisdiction_summary TO `{app_identity}`',
    f'GRANT SELECT ON TABLE workspace.charity_lens.report_chunks_idx TO `{app_identity}`',
]
for _stmt in _grant_stmts:
    spark.sql(_stmt)
    print(_stmt.replace(f'`{app_identity}`', '`charity-lens app`'), 'done')
# COMMAND ----------
# DBTITLE 1,App identity — verify with SHOW GRANTS
# Verify: SHOW GRANTS on the three functions and the vector index table.
# Keep only rows whose Principal equals app_identity; never print the Principal value.
for _obj in (
    'FUNCTION workspace.charity_lens.report_facts',
    'FUNCTION workspace.charity_lens.report_vs_register',
    'FUNCTION workspace.charity_lens.jurisdiction_summary',
    'TABLE workspace.charity_lens.report_chunks_idx',
):
    for _row in spark.sql(f'SHOW GRANTS ON {_obj}').collect():
        if _row['Principal'] == app_identity:
            print(_obj, 'charity-lens app', _row['ActionType'])
# COMMAND ----------
# DBTITLE 1,App identity — revoke report_vs_register (run only when told)
# Run ONLY when instructed.
app_identity = w.apps.get('charity-lens').service_principal_client_id
_stmt = f'REVOKE EXECUTE ON FUNCTION workspace.charity_lens.report_vs_register FROM `{app_identity}`'
spark.sql(_stmt)
print(_stmt.replace(f'`{app_identity}`', '`charity-lens app`'), 'done')
# COMMAND ----------
# DBTITLE 1,App identity — re-grant report_vs_register (run only when told)
# Run ONLY when instructed.
app_identity = w.apps.get('charity-lens').service_principal_client_id
_stmt = f'GRANT EXECUTE ON FUNCTION workspace.charity_lens.report_vs_register TO `{app_identity}`'
spark.sql(_stmt)
print(_stmt.replace(f'`{app_identity}`', '`charity-lens app`'), 'done')
# COMMAND ----------
# DBTITLE 1,App access — anonymous GET, printed safe
import requests

app = w.apps.get('charity-lens')
r = requests.get(app.url, allow_redirects=False, timeout=30)

loc = r.headers.get('Location', '')
print(r.status_code)
print('redirects to Databricks sign-in' if ('oidc' in loc or 'login' in loc) else 'other')
# COMMAND ----------
# DBTITLE 1,App status — compute, deployment, stop/expiry fields
app = w.apps.get('charity-lens')

print('compute_status:', app.compute_status.state)
print('app_status:', app.app_status.state)
print('active deployment update_time (UTC):', app.active_deployment.update_time)

fields = [k for k in app.as_dict() if 'stop' in k or 'expir' in k]
print(fields if fields else 'no stop or expiry field')
