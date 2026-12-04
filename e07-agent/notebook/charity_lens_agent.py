# Databricks notebook source
# Charity Lens agent (E07): tools, helpers and the agent, as they ran in the recording (4 Dec 2026).
# Run in a Databricks notebook on serverless compute, top to bottom. Genie Code wrote these cells from the prompts in
# ../prompts/genie_code_prompts.md; the code below is the final version, after the two fixes described in the article
# (clip 3: the HTTP client factory for the MCP call; clip 4: the output item id and reading the answer text).
# Two small differences from the recording, nothing else: the system prompt below is restored to its exact line breaks
# (the recorder had wrapped it), and the MCP URL query string is built with urlencode (same result).
# The notebook needs the tables, view, functions and index from E4 to E7 in workspace.charity_lens.
# The Genie One MCP call needs your own access to the managed server (see the article). Never print the URL it builds.

# COMMAND ----------

# MAGIC %pip install -U -q "mlflow[databricks]>=3.14" databricks-agents "unitycatalog-ai[databricks]" databricks-sdk databricks-openai "mcp<2" httpx openai nest_asyncio

# COMMAND ----------

# --- Tools 2: restart Python (own cell)
dbutils.library.restartPython()

# COMMAND ----------

# --- Tools 3: search_reports (AI Search)
import json
import mlflow
from databricks.sdk import WorkspaceClient
w = WorkspaceClient()  # workspace authentication, no tokens in code
mlflow.tracing.disable_notebook_display()
INDEX_NAME = 'workspace.charity_lens.report_chunks_idx'
def search_reports(question, file_name=None):
    """Top 3 report pages for a question, optionally restricted to one file."""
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
            'text': hit[2][:1500],
            'score': hit[3],
        }
        for hit in resp.result.data_array
    ]
# --- test ---
hits = search_reports('What financial goal did Wikimedia Polska set for 2025?',
                      'wmpl_raport_zarzadu_2025.pdf')
for h in hits:
    print(h['file_name'], h['page_number'], round(h['score'], 4))

# COMMAND ----------

# --- Tools 4: call_uc (Unity Catalog functions)
import io
import pandas as pd
from unitycatalog.ai.core.databricks import DatabricksFunctionClient
warehouse_id = next(iter(w.warehouses.list())).id  # never printed
uc_client = DatabricksFunctionClient(client=w, warehouse_id=warehouse_id)
def call_uc(name, **args):
    """Run a UC function in workspace.charity_lens.
    Returns res.value (CSV text of the result rows) or the error text if set.
    """
    res = uc_client.execute_function(f'workspace.charity_lens.{name}', args)
    return res.error if res.error else res.value
# --- test ---
out = call_uc('report_facts', file_name='wmf_annual_report_2024-25.pdf')
row = pd.read_csv(io.StringIO(out)).iloc[0]
print(row['organisation'], row['total_income'], row['income_page'], row['currency'])

# COMMAND ----------

# --- Tools 5: ask_genie (Genie One MCP, final version)
import asyncio, datetime, json, re, time
from urllib.parse import urlencode
import httpx, nest_asyncio
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
nest_asyncio.apply()  # the notebook already runs an event loop
def _clean(text):
    """Strip everything that must not be shown: comments, details/code blocks,
    anchors, links and the status line."""
    text = re.sub(r'<!--.*?-->', '', text, flags=re.S)                     # HTML comments
    text = re.sub(r'<details[^>]*>.*?</details>', '', text, flags=re.S | re.I)  # <details> blocks
    text = re.sub(r'```.*?```', '', text, flags=re.S)                     # fenced code blocks
    text = re.sub(r'\[[^\]]*\]\(#[^)]*\)', '', text)                      # markdown anchors
    text = re.sub(r'\[[^\]]*\]\(\s*<?https?://[^)]*\)', '', text)        # markdown links
    text = re.sub(r'https?://\S+', '', text)                               # bare links
    text = re.sub(r'^\s*\*\*Status:\*\*\s*completed.*$', '', text, flags=re.M)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()
def ask_genie(question):
    """Ask Genie One over MCP; poll until done; return cleaned text."""
    async def _run():
        url = (w.config.host.rstrip('/')
               + '/ai-gateway/mcp-services/system.ai.genie_one_mcp?'
               + urlencode({'o': w.get_workspace_id()}))   # never print this URL
        def _http_client(**kwargs):  # force a 200 s timeout on every request
            kwargs.pop('timeout', None)
            return httpx.AsyncClient(timeout=httpx.Timeout(200.0), **kwargs)
        async with streamablehttp_client(url, headers=w.config.authenticate(),
                                         httpx_client_factory=_http_client) as (read, write, _):
            async with ClientSession(read, write,
                                     read_timeout_seconds=datetime.timedelta(seconds=180)) as session:
                await session.initialize()
                started = json.loads((await session.call_tool(
                    'genie_ask', {'question': question})).content[0].text)
                t0 = time.monotonic()
                while time.monotonic() - t0 < 150:
                    await asyncio.sleep(5)
                    poll = await session.call_tool(
                        'genie_poll_response',
                        {'response_id': started['response_id'],
                         'conversation_id': started['conversation_id']})
                    txt = poll.content[0].text
                    if not txt.lstrip().startswith('Still running'):
                        return _clean(txt)
                return 'Genie did not finish within 150 s'
    try:
        return asyncio.get_event_loop().run_until_complete(_run())
    except Exception as e:
        raise RuntimeError(re.sub(r'https?://\S+', '[redacted]', str(e))) from None
# --- test ---
t = time.time()
answer = ask_genie('How many charities are registered in Australia, and what is their median income?')
print('elapsed:', round(time.time() - t, 1), 's')
print(next(l for l in answer.splitlines() if l.strip()))

# COMMAND ----------

# --- Agent 1: the system prompt
SYSTEM_PROMPT = '''You are Charity Lens, an assistant that answers donors' questions about charities. Use your tools; never answer from memory.
Rules:
1. For anything an annual report says, call search_reports (add file_name when the question names one organisation) or report_facts, and cite every report-based statement as [file_name, p. N] using the page_number the tool returned.
2. For register numbers (counts, medians) use jurisdiction_summary or ask_genie and name the source as "register". Report figures and register figures are different things: say which is which, and state the currency and the year.
3. If the tools do not return the answer, reply exactly "Not in the reports." and add one sentence on what was checked. Never guess, and never add up line items to invent a total. An amount for one grant or programme is not an organisation's total income.
4. Never name individual people.
5. Keep answers to three sentences or fewer.'''

# COMMAND ----------

# --- Agent 2: the tool list (OpenAI tool format)
REPORT_FILES = [
    'wmau_annual_report_2019-20.pdf',
    'wmca_annual_report_2025.pdf',
    'wmf_annual_report_2024-25.pdf',
    'wmpl_raport_zarzadu_2025.pdf',
    'wmuk_annual_review_2015-16.pdf',
]
TOOLS = [
    {'type': 'function', 'function': {
        'name': 'search_reports',
        'description': 'Semantic search over the pages of the five annual reports. Pass file_name when the question names one organisation; omit it to search all five reports.',
        'parameters': {'type': 'object',
            'properties': {'question': {'type': 'string', 'description': 'Question or topic to search for.'},
                           'file_name': {'type': 'string', 'enum': REPORT_FILES, 'description': 'Optional: restrict to one report.'}},
            'required': ['question']}}},
    {'type': 'function', 'function': {
        'name': 'report_facts',
        'description': 'Key financial figures from one annual report (total income, expenditure, currency, page). Runs a Unity Catalog function.',
        'parameters': {'type': 'object', 'properties': {'file_name': {'type': 'string', 'enum': REPORT_FILES}}, 'required': ['file_name']}}},
    {'type': 'function', 'function': {
        'name': 'report_vs_register',
        'description': "Compare one annual report's figures with the register figures for the same organisation. Runs a Unity Catalog function.",
        'parameters': {'type': 'object', 'properties': {'file_name': {'type': 'string', 'enum': REPORT_FILES}}, 'required': ['file_name']}}},
    {'type': 'function', 'function': {
        'name': 'jurisdiction_summary',
        'description': 'Register counts and median income for one jurisdiction (register data, not report data). Runs a Unity Catalog function.',
        'parameters': {'type': 'object', 'properties': {'jurisdiction': {'type': 'string', 'enum': ['AU', 'CA', 'GB-EAW', 'PL', 'US']}}, 'required': ['jurisdiction']}}},
    {'type': 'function', 'function': {
        'name': 'ask_genie',
        'description': 'Free-form number questions about the charity registers (register data, not report data).',
        'parameters': {'type': 'object', 'properties': {'question': {'type': 'string'}}, 'required': ['question']}}},
]

# COMMAND ----------

# --- Agent 3: CharityLensAgent (final version)
import json
from databricks_openai import DatabricksOpenAI
from mlflow.pyfunc import ResponsesAgent
from mlflow.types.responses import ResponsesAgentRequest, ResponsesAgentResponse
MODEL = 'databricks-meta-llama-3-3-70b-instruct'
MAX_TOOL_ROUNDS = 6
def _to_text_message(item):
    'One request input item (dict or pydantic) -> a plain chat message with text content.'
    d = item if isinstance(item, dict) else item.model_dump(exclude_none=True)
    content = d.get('content')
    if isinstance(content, str):
        text = content
    else:
        text = ' '.join(
            (p.get('text', '') if isinstance(p, dict) else str(getattr(p, 'text', '') or ''))
            for p in content or []
        )
    return {'role': d.get('role', 'user'), 'content': text}
class CharityLensAgent(ResponsesAgent):
    'Donor Q&A agent: one chat model, the five Charity Lens tools, tool loop.'
    def __init__(self):
        super().__init__()
        self.client = DatabricksOpenAI(workspace_client=w)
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
            return json.dumps(result)[:4000]  # tool result as JSON, capped at 4000 chars
        except Exception as e:  # a tool error must not stop the loop
            return f'Tool error: {e}'[:300]
    def predict(self, request: ResponsesAgentRequest) -> ResponsesAgentResponse:
        messages = [{'role': 'system', 'content': SYSTEM_PROMPT}]
        messages += [_to_text_message(i) for i in request.input]
        for _ in range(MAX_TOOL_ROUNDS):
            resp = self.client.chat.completions.create(
                model=MODEL,
                messages=messages,
                tools=TOOLS,
                temperature=0,
                max_tokens=700,
            )
            msg = resp.choices[0].message
            messages.append(msg)
            if not msg.tool_calls:
                return ResponsesAgentResponse(
                    output=[self.create_text_output_item(id='msg_final', text=msg.content)]
                )
            for tc in msg.tool_calls:
                try:
                    args = json.loads(tc.function.arguments or '{}')
                except json.JSONDecodeError:
                    args = {}
                messages.append({
                    'role': 'tool',
                    'tool_call_id': tc.id,
                    'content': self._run_tool(tc.function.name, args),
                })
        return ResponsesAgentResponse(output=[self.create_text_output_item(
            id='msg_limit', text='The agent did not reach a final answer within its six tool rounds.')])

# COMMAND ----------

# --- Agent 4: ask() helper (final version)
def ask(question):
    'Create the agent, ask one question, print only the final answer text.'
    agent = CharityLensAgent()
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
            print(text)
            return

# COMMAND ----------

# --- Agent 5: the four donor questions
ask('What financial goal did Wikimedia Polska set for 2025, and was it met?')
ask("Does the Wikimedia Foundation's reported income match what the US register says?")
ask('How much did Wikimedia Australia spend in 2019-20?')
ask("What were Stowarzyszenie Wikimedia Polska's total income and total expenditure in 2025?")
