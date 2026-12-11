"""Charity Lens app: one question box; the agent loop runs as the app itself."""

import html
import os
import time

import uvicorn
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

import agent

answer = agent.answer
if os.environ.get('MLFLOW_EXPERIMENT_ID'):           # from the experiment resource in app.yaml
    import mlflow
    import tracing
    mlflow.set_tracking_uri('databricks')
    mlflow.set_experiment(experiment_id=os.environ['MLFLOW_EXPERIMENT_ID'])
    answer = tracing.instrument(agent)                 # Episode 9 rules: metadata-only spans

app = FastAPI(title='Charity Lens')

_FOOTER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'footer.txt')
ATTRIBUTION = open(_FOOTER, encoding='utf-8').read().strip()   # written by make_footer.py from Unity Catalog tags


class AskBody(BaseModel):
    question: str


PAGE = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Charity Lens</title>
<style>
  body { font-family: system-ui, sans-serif; max-width: 720px; margin: 2rem auto;
         padding: 0 1rem; color: #222; }
  textarea { width: 100%; box-sizing: border-box; height: 5rem; font: inherit;
             padding: .5rem; }
  button { font: inherit; padding: .4rem 1rem; margin: .3rem .3rem .3rem 0; }
  #status { margin: .8rem 0; color: #555; }
  #answer { white-space: pre-wrap; margin: .8rem 0; }
  table { border-collapse: collapse; margin: .8rem 0; width: 100%; }
  th, td { border: 1px solid #ccc; padding: .3rem .5rem; text-align: left;
           font-size: .9rem; }
  footer { margin-top: 2rem; color: #888; font-size: .75rem; white-space: pre-line; }
</style>
</head>
<body>
<h1>Charity Lens</h1>
<p>Ask about five Wikimedia chapters: their annual reports and the charity registers.</p>
<textarea id="question" placeholder="Your question..."></textarea>
<br>
<button id="ask">Ask</button>
<button id="check">Check tools</button>
<div id="status"></div>
<div id="answer"></div>
<div id="table"></div>
<footer>__ATTRIBUTION__</footer>
<script>
const $ = id => document.getElementById(id);

function renderTable(headers, rows) {
  if (!rows.length) { $('table').innerHTML = ''; return; }
  $('table').innerHTML =
    '<table><tr>' + headers.map(h => '<th>' + h + '</th>').join('') + '</tr>' +
    rows.map(r => '<tr>' + r.map(c => '<td>' + c + '</td>').join('') + '</tr>').join('') +
    '</table>';
}

async function ask() {
  const q = $('question').value.trim();
  if (!q) return;
  $('ask').disabled = true; $('check').disabled = true;
  $('status').textContent = 'Thinking...';
  $('answer').textContent = '';
  renderTable([], []);
  try {
    const res = await fetch('api/ask', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({question: q})
    });
    const data = await res.json();
    $('status').textContent = 'Answered in ' + data.seconds + ' s';
    $('answer').textContent = data.answer || '';
    renderTable(['tool', 'ok', 'seconds', 'pages'],
      (data.calls || []).map(c => [c.tool, c.ok, c.seconds, (c.pages || []).join(', ')]));
  } catch (e) {
    $('status').textContent = 'Request failed';
  } finally {
    $('ask').disabled = false; $('check').disabled = false;
  }
}

async function check() {
  $('ask').disabled = true; $('check').disabled = true;
  $('status').textContent = 'Checking...';
  $('answer').textContent = '';
  renderTable([], []);
  try {
    const res = await fetch('api/check');
    const data = await res.json();
    $('status').textContent = 'Checked';
    renderTable(['check', 'ok', 'error'],
      data.map(c => [c.check, c.ok, c.error || '']));
  } catch (e) {
    $('status').textContent = 'Request failed';
  } finally {
    $('ask').disabled = false; $('check').disabled = false;
  }
}

$('ask').addEventListener('click', ask);
$('check').addEventListener('click', check);
</script>
</body>
</html>'''


@app.get('/', response_class=HTMLResponse)
def home():
    return PAGE.replace('__ATTRIBUTION__', html.escape(ATTRIBUTION))


@app.post('/api/ask')
def api_ask(body: AskBody):
    start = time.monotonic()
    try:
        result = answer(body.question, source='app') if answer is not agent.answer else answer(body.question)
    except Exception as e:
        return {'answer': agent.scrub_error('Error: ' + str(e), limit=300), 'calls': []}
    result['seconds'] = round(time.monotonic() - start, 1)
    return result


@app.get('/api/check')
def api_check():
    return agent.check_tools()


if __name__ == '__main__':
    uvicorn.run(app, host='0.0.0.0', port=int(os.environ.get('DATABRICKS_APP_PORT', '8000')))
