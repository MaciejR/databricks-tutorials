"""Charity Lens agent: the Episode 7 tool loop, run by the app itself.

WorkspaceClient() with no arguments picks up the app's own identity from
the app environment. No tokens, hosts or ids in this file.
"""

import asyncio
import datetime
import json
import os
import re
import time

import httpx
from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sql import StatementParameterListItem
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

w = WorkspaceClient()  # inside an app: the app's own identity

WAREHOUSE_ID = os.environ['WAREHOUSE_ID']  # required, set by app.yaml
SERVING_ENDPOINT = os.environ.get('SERVING_ENDPOINT', 'databricks-meta-llama-3-3-70b-instruct')
CHARITY_SCHEMA = os.environ.get('CHARITY_SCHEMA', 'workspace.charity_lens')
INDEX_NAME = os.environ.get('INDEX_NAME', CHARITY_SCHEMA + '.report_chunks_idx')
TOOL_RESULT_CAP = int(os.environ.get('TOOL_RESULT_CAP', '16000'))

MAX_TOOL_ROUNDS = 6

SYSTEM_PROMPT = '''You are Charity Lens, an assistant that answers donors' questions about charities. Use your tools; never answer from memory.
Rules:
1. For anything an annual report says, call search_reports (add file_name when the question names one organisation) or report_facts, and cite every report-based statement as [file_name, p. N] using the page_number the tool returned.
2. For register numbers (counts, medians) use jurisdiction_summary or ask_genie and name the source as "register". Report figures and register figures are different things: say which is which, and state the currency and the year.
3. If the tools do not return the answer, reply exactly "Not in the reports." and add one sentence on what was checked. Never guess, and never add up line items to invent a total. An amount for one grant or programme is not an organisation's total income.
4. Never name individual people.
5. Keep answers to three sentences or fewer.'''

REPORT_FILES = [
    'wmau_annual_report_2019-20.pdf',
    'wmca_annual_report_2025.pdf',
    'wmf_annual_report_2024-25.pdf',
    'wmpl_raport_zarzadu_2025.pdf',
    'wmuk_annual_review_2015-16.pdf',
]

TOOLS = [
    {
        'type': 'function',
        'function': {
            'name': 'search_reports',
            'description': 'Semantic search over the pages of the five annual reports. '
                           'Pass file_name when the question names one organisation; '
                           'omit it to search all five reports.',
            'parameters': {
                'type': 'object',
                'properties': {
                    'question': {'type': 'string', 'description': 'Question or topic to search for.'},
                    'file_name': {'type': 'string', 'enum': REPORT_FILES,
                                  'description': 'Optional: restrict to one report.'},
                },
                'required': ['question'],
            },
        },
    },
    {
        'type': 'function',
        'function': {
            'name': 'report_facts',
            'description': 'Key financial figures from one annual report '
                           '(total income, expenditure, currency, page). '
                           'Runs a Unity Catalog function.',
            'parameters': {
                'type': 'object',
                'properties': {'file_name': {'type': 'string', 'enum': REPORT_FILES}},
                'required': ['file_name'],
            },
        },
    },
    {
        'type': 'function',
        'function': {
            'name': 'report_vs_register',
            'description': "Compare one annual report's figures with the register "
                           'figures for the same organisation. Runs a Unity Catalog function.',
            'parameters': {
                'type': 'object',
                'properties': {'file_name': {'type': 'string', 'enum': REPORT_FILES}},
                'required': ['file_name'],
            },
        },
    },
    {
        'type': 'function',
        'function': {
            'name': 'jurisdiction_summary',
            'description': 'Register counts and median income for one jurisdiction '
                           '(register data, not report data). Runs a Unity Catalog function.',
            'parameters': {
                'type': 'object',
                'properties': {'jurisdiction': {'type': 'string',
                                               'enum': ['AU', 'CA', 'GB-EAW', 'PL', 'US']}},
                'required': ['jurisdiction'],
            },
        },
    },
    {
        'type': 'function',
        'function': {
            'name': 'ask_genie',
            'description': 'Free-form number questions about the charity registers '
                           '(register data, not report data).',
            'parameters': {
                'type': 'object',
                'properties': {'question': {'type': 'string'}},
                'required': ['question'],
            },
        },
    },
]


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
            'text': hit[2],  # the whole chunk, no cut
            'score': hit[3],
        }
        for hit in resp.result.data_array
    ]


def _state(value):
    """Enum or string -> plain string, so comparisons work with either."""
    return str(getattr(value, 'value', value))


def call_uc(name, **args):
    """Run a UC function via Statement Execution; return the rows as dicts."""
    markers = ', '.join(':' + k for k in args)
    st = w.statement_execution.execute_statement(
        statement=f'SELECT * FROM {CHARITY_SCHEMA}.{name}({markers})',
        parameters=[StatementParameterListItem(name=k, value=str(v))
                    for k, v in args.items()],
        warehouse_id=WAREHOUSE_ID,
        wait_timeout='50s',
    )
    while _state(st.status.state) in ('PENDING', 'RUNNING'):
        time.sleep(2)
        st = w.statement_execution.get_statement(st.statement_id)
    if _state(st.status.state) != 'SUCCEEDED':
        raise RuntimeError(st.status.error.message if st.status.error
                           else _state(st.status.state))
    columns = [c.name for c in st.manifest.schema.columns]
    rows = getattr(st.result, 'data_array', None) or []  # no data_array = no rows
    return [dict(zip(columns, row)) for row in rows]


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


def _mcp_url():
    return (w.config.host.rstrip('/')
            + '/ai-gateway/mcp-services/system.ai.genie_one_mcp?o='
            + str(w.get_workspace_id()))


def _http_client(**kwargs):  # force a 200 s timeout on every request
    kwargs.pop('timeout', None)
    return httpx.AsyncClient(timeout=httpx.Timeout(200.0), **kwargs)


def ask_genie(question):
    """Ask Genie One over MCP; poll until done; return cleaned text."""
    async def _run():
        async with streamablehttp_client(_mcp_url(), headers=w.config.authenticate(),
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
        # FastAPI runs plain def endpoints in worker threads without an
        # event loop, so asyncio.run is safe here.
        return asyncio.run(_run())
    except Exception as e:
        raise RuntimeError(re.sub(r'https?://\S+', '[redacted]', str(e))) from None


def _secs(t0):
    return round(time.monotonic() - t0, 2)


def answer(question):
    """The CharityLensAgent tool loop with plain dict messages.

    Returns {'answer': text, 'calls': [one metadata record per tool call]}.
    """
    client = w.serving_endpoints.get_open_ai_client()
    messages = [
        {'role': 'system', 'content': SYSTEM_PROMPT},
        {'role': 'user', 'content': question},
    ]
    calls = []

    def _run_tool(name, args):
        t0 = time.monotonic()
        try:
            if name == 'search_reports':
                result = search_reports(**args)
            elif name in ('report_facts', 'report_vs_register', 'jurisdiction_summary'):
                result = call_uc(name, **args)
            elif name == 'ask_genie':
                result = ask_genie(args['question'])
            else:
                return f'Unknown tool {name}.', {'tool': name, 'ok': False, 'seconds': _secs(t0)}
            record = {'tool': name, 'ok': True, 'seconds': _secs(t0)}
            if name == 'search_reports':
                record['pages'] = [hit['page_number'] for hit in result]
            if args.get('file_name'):
                record['file_name'] = args['file_name']
            return json.dumps(result, default=str)[:TOOL_RESULT_CAP], record
        except Exception as e:  # a tool error must not stop the loop
            record = {'tool': name, 'ok': False, 'seconds': _secs(t0)}
            if args.get('file_name'):
                record['file_name'] = args['file_name']
            return f'Tool error: {e}'[:300], record

    for _ in range(MAX_TOOL_ROUNDS):
        resp = client.chat.completions.create(
            model=SERVING_ENDPOINT,
            messages=messages,
            tools=TOOLS,
            temperature=0,
            max_tokens=700,
        )
        msg = resp.choices[0].message
        messages.append(msg.model_dump(exclude_none=True))
        if not msg.tool_calls:
            return {'answer': msg.content, 'calls': calls}
        for tc in msg.tool_calls:
            try:
                args = json.loads(tc.function.arguments or '{}')
            except json.JSONDecodeError:
                args = {}
            content, record = _run_tool(tc.function.name, args)
            calls.append(record)
            messages.append({
                'role': 'tool',
                'tool_call_id': tc.id,
                'content': content,
            })
    return {'answer': 'The agent did not reach a final answer within its six tool rounds.',
            'calls': calls}


def scrub_error(text, limit=160):
    """Remove links, emails, UUIDs and numbers of 10+ digits; keep the first characters."""
    text = re.sub(r'https?://\S+', '', text)
    text = re.sub(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+', '', text)
    text = re.sub(r'[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}'
                  r'-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}', '', text)
    text = re.sub(r'\d{10,}', '', text)
    return text[:limit]


def check_tools():
    """One small call per dependency; returns metadata only."""
    results = []

    def _record(name, fn):
        t0 = time.monotonic()
        try:
            fn()
            results.append({'check': name, 'ok': True, 'error': None,
                            'seconds': _secs(t0)})
        except Exception as e:
            results.append({'check': name, 'ok': False,
                            'error': scrub_error(str(e)), 'seconds': _secs(t0)})

    def _model_endpoint():
        client = w.serving_endpoints.get_open_ai_client()
        resp = client.chat.completions.create(
            model=SERVING_ENDPOINT,
            messages=[{'role': 'user', 'content': 'Reply OK'}],
            max_tokens=3,
        )
        if not resp.choices[0].message.content:
            raise RuntimeError('empty completion')

    def _genie_mcp():  # open the MCP session and list its tools only
        async def _run():
            async with streamablehttp_client(_mcp_url(), headers=w.config.authenticate(),
                                             httpx_client_factory=_http_client) as (read, write, _):
                async with ClientSession(read, write,
                                         read_timeout_seconds=datetime.timedelta(seconds=180)) as session:
                    await session.initialize()
                    listed = await session.list_tools()
                    return [t.name for t in listed.tools]
        if not asyncio.run(_run()):
            raise RuntimeError('the MCP server listed no tools')

    _record('model endpoint', _model_endpoint)
    _record('search_reports (index)', lambda: search_reports('total income'))
    _record('report_facts (function)',
            lambda: call_uc('report_facts', file_name='wmf_annual_report_2024-25.pdf'))
    _record('jurisdiction_summary (function)',
            lambda: call_uc('jurisdiction_summary', jurisdiction='PL'))
    _record('ask_genie (Genie One MCP)', _genie_mcp)
    return results
