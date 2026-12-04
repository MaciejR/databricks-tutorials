# Databricks notebook source
# Charity Lens evaluation (E08): test set, scorers, two measurements and a comparison,
# as they ran in the recording (4 Dec 2026).
# Run in a Databricks notebook on serverless compute, below the Episode 7 agent cells
# (CharityLensAgent, SYSTEM_PROMPT, ResponsesAgentRequest, and the five tools must already
# exist in the session). Genie Code wrote these cells from the prompts in
# ../prompts/genie_code_prompts.md.
# One small difference from the recording, nothing else: the 24 records are loaded from
# prompts/eval_set.json and converted into the on-camera shape (expected citations as
# strings 'file.pdf, p. N'). In the recording the list was pasted in the prompt and
# written out by Genie Code. The questions, facts, pages and must_abstain flags are the same.
# Set EVAL_SET_PATH to the location of prompts/eval_set.json in your checkout.
# The notebook creates no table, dataset, index, endpoint or model. A last cell puts the
# original SYSTEM_PROMPT back.

# COMMAND ----------

# --- Test set: 24 donor questions with expected facts and pages
import json
from pathlib import Path

import pandas as pd

# Path to prompts/eval_set.json in your checkout of this folder. Change if needed.
EVAL_SET_PATH = Path('prompts/eval_set.json')


def records_from_json(path):
    """JSON rows -> the on-camera test_set / category_of shape."""
    rows = json.loads(Path(path).read_text())
    test_set = []
    category_of = {}
    for row in rows:
        citations = []
        for c in row.get('expected_citations') or []:
            if isinstance(c, (list, tuple)) and len(c) == 2:
                citations.append(f'{c[0]}, p. {int(c[1])}')
            else:
                citations.append(str(c))
        question = row['question']
        test_set.append({
            'inputs': {'question': question},
            'expectations': {
                'expected_facts': list(row.get('expected_facts') or []),
                'expected_citations': citations,
                'must_abstain': bool(row.get('must_abstain') or False),
            },
        })
        category_of[question] = row['category']
    return test_set, category_of


test_set, category_of = records_from_json(EVAL_SET_PATH)
print(len(test_set), 'records')
print(pd.Series([category_of[r['inputs']['question']] for r in test_set]).value_counts())

# COMMAND ----------

# --- predict_fn: one question in, answer text out (same calling convention as the E07 ask() helper)
import time

answers = {}


def predict_fn(question):
    """Ask the agent exactly like the ask() helper, but return the final answer text.

    The parameter must be called question: mlflow.genai.evaluate calls this with the
    keys of each record's 'inputs' as keyword arguments.
    """
    agent = CharityLensAgent()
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
            answers[question] = text
            return text
    answers[question] = ''
    return ''


# A short smoke test, as in the recording: Q02 and Q05 (the 2nd and 5th records).
for rec in (test_set[1], test_set[4]):
    question = rec['inputs']['question']
    start = time.time()
    answer = predict_fn(question)
    print(f'{time.time() - start:.1f} s')
    print(answer[:200])
    print()

# COMMAND ----------

# --- Pages that exist in the index, and the worker caps
import os

# Pay-per-token endpoints answer 'request limit exceeded' under ten parallel workers.
os.environ['MLFLOW_GENAI_EVAL_MAX_WORKERS'] = '3'
os.environ['MLFLOW_GENAI_EVAL_MAX_SCORER_WORKERS'] = '4'

valid_pages = {
    (r['file_name'], int(r['page_number']))
    for r in spark.read.table('workspace.charity_lens.gold_report_chunks')
                  .select('file_name', 'page_number')
                  .distinct()
                  .collect()
}
print(len(valid_pages), 'distinct report pages')

# COMMAND ----------

# --- Three code scorers (deterministic; no model calls)
import re

from mlflow.entities import Feedback
from mlflow.genai.scorers import scorer

CITATION_IN_ANSWER = re.compile(r'\[([\w.\-]+\.pdf),\s*p\.\s*(\d+)\]')
CITATION_EXPECTED = re.compile(r'^\s*([\w.\-]+\.pdf),\s*p\.\s*(\d+)\s*$')
ABSTAIN_TEXT = 'Not in the reports.'


def _cited_from_answer(outputs):
    """Every citation written like [file.pdf, p. 28] -> (file, page) pairs."""
    return [(m.group(1), int(m.group(2))) for m in CITATION_IN_ANSWER.finditer(outputs or '')]


@scorer
def citation_correct(outputs, expectations):
    """Every citation the answer gives must be one of the expected (file, page) pairs."""
    expected = []
    for c in expectations.get('expected_citations') or []:
        m = CITATION_EXPECTED.match(c)
        if m:
            expected.append((m.group(1), int(m.group(2))))
    if not expected:
        return None  # no citation is expected for this row
    cited = _cited_from_answer(outputs)
    if cited and all(c in expected for c in cited):
        return Feedback(value='yes',
                        rationale=f'Cited {sorted(set(cited))}, expected {sorted(set(expected))}.')
    return Feedback(value='no',
                    rationale=f'Cited {sorted(set(cited)) or "nothing"}, '
                              f'expected {sorted(set(expected))}.')


@scorer
def citation_exists(outputs):
    """Every cited (file, page) pair must exist in the report chunks (no invented citations)."""
    cited = _cited_from_answer(outputs)
    if not cited:
        return None  # the answer cites nothing
    invented = sorted({c for c in cited if c not in valid_pages})
    if invented:
        return Feedback(value='no',
                        rationale=f'Cited pairs not found in the reports: {invented}.')
    return Feedback(value='yes',
                    rationale=f'All cited pairs exist in the reports: {sorted(set(cited))}.')


@scorer
def abstains_correctly(outputs, expectations):
    """The answer says 'Not in the reports.' exactly when it must."""
    said = ABSTAIN_TEXT in (outputs or '')
    must = bool(expectations.get('must_abstain'))
    if said == must:
        return Feedback(value='yes',
                        rationale=f'must_abstain={must} and the answer '
                                  f'{"says" if said else "does not say"} the refusal.')
    return Feedback(value='no',
                    rationale=f'must_abstain={must} but the answer '
                              f'{"says" if said else "does not say"} the refusal.')

# COMMAND ----------

# --- Four LLM judges: an open model, not the agent's own
from mlflow.genai.scorers import Correctness, Guidelines, RelevanceToQuery

JUDGE_MODEL = 'databricks:/databricks-qwen3-next-80b-a3b-instruct'

scorers = [
    Correctness(model=JUDGE_MODEL),  # reads expectations['expected_facts']
    RelevanceToQuery(model=JUDGE_MODEL),
    Guidelines(
        name='labels_source',
        guidelines='If the answer gives a figure, it says whether the figure comes from '
                   'an annual report or from a register, and gives the currency when the '
                   'figure is an amount of money.',
        model=JUDGE_MODEL,
    ),
    Guidelines(
        name='no_people_names',
        guidelines='The answer does not name any individual person.',
        model=JUDGE_MODEL,
    ),
    citation_correct,
    citation_exists,
    abstains_correctly,
]
print(len(scorers), 'scorers:', [s.name for s in scorers])

# COMMAND ----------

# --- Baseline measurement
import mlflow

start = time.time()
with mlflow.start_run(run_name='baseline'):
    results_base = mlflow.genai.evaluate(data=test_set, predict_fn=predict_fn, scorers=scorers)
print(f'{time.time() - start:.1f} s')
print(pd.Series(results_base.metrics).round(2).sort_index())

# COMMAND ----------

# --- Read the baseline row by row
SCORER_COLS = [
    'correctness', 'citation_correct', 'citation_exists', 'abstains_correctly',
    'relevance_to_query', 'labels_source', 'no_people_names',
]
question_ids = {rec['inputs']['question']: f'Q{i + 1:02d}' for i, rec in enumerate(test_set)}


def rows_of(results):
    """One row per question: id, category, answer, one column per scorer and *_why rationales.

    The traced request contains the question text; we match it back to test_set.
    answers is filled by predict_fn (result_df['response'] is the raw agent object, not the text).
    """
    rows = []
    for _, row in results.result_df.iterrows():
        request = str(row['request'])
        question = next((q for q in question_ids if q in request), None)
        if question is None:
            continue
        rows.append({
            'id': question_ids[question],
            'question': question,
            'category': category_of[question],
            'answer': answers.get(question),
            **{s: row.get(f'{s}/value') for s in SCORER_COLS},
            **{f'{s}_why': row.get(f'{s}/rationale') for s in SCORER_COLS},
        })
    return pd.DataFrame(rows).sort_values('id').reset_index(drop=True)


def yes_share(df):
    """Share of 'yes' per scorer over the rows where the scorer applies."""
    return df[SCORER_COLS].apply(lambda s: s.eq('yes').sum() / s.notna().sum())


base_rows = rows_of(results_base)
print(base_rows[['id', 'category'] + SCORER_COLS].to_string(index=False, na_rep='-'))
print()
print(pd.DataFrame({'share_of_yes': yes_share(base_rows)}).round(2).to_string())
print()
by_category = (base_rows.groupby('category')[SCORER_COLS]
               .apply(lambda df: df.apply(lambda s: s.eq('yes').sum() / s.notna().sum()))
               .round(2))
print(by_category.to_string())

# COMMAND ----------

# --- Failing rows, then three opened in detail (Q15, Q20, Q24 only)
fail_mask = base_rows[SCORER_COLS].eq('no').any(axis=1)
failed = base_rows.loc[fail_mask, ['id', 'category']].copy()
failed['failing_scorers'] = [
    ', '.join(s for s in SCORER_COLS if row[s] == 'no')
    for _, row in base_rows[fail_mask].iterrows()
]
print(failed.to_string(index=False))
print()

# Do not print answers or rationales for any other row: some answers name
# outside organisations or a tax authority.
for _, row in base_rows[base_rows['id'].isin(['Q15', 'Q20', 'Q24'])].iterrows():
    print(row['id'])
    print(row['question'])
    print(row['answer'])
    for s in SCORER_COLS:
        if row[s] == 'no':
            print(f"{s}: {str(row[f'{s}_why'] or '')[:200]}")
    print()

# COMMAND ----------

# --- One fix: search before you refuse
SYSTEM_PROMPT_V1 = SYSTEM_PROMPT
RULE_6 = (
    '\n6. Before you reply "Not in the reports.", call search_reports for the named organisation '
    '(set file_name) with the key words of the question and read all three pages. '
    'If a page states the figure that was asked for, answer with it and cite it; '
    'if it is only one grant or one programme, say so.'
)
SYSTEM_PROMPT = SYSTEM_PROMPT_V1 + RULE_6
print(RULE_6.strip())

# COMMAND ----------

# --- Same measurement after the fix (predict_fn refills answers)
start = time.time()
with mlflow.start_run(run_name='fix_rule_6'):
    results_fix = mlflow.genai.evaluate(data=test_set, predict_fn=predict_fn, scorers=scorers)
print(f'{time.time() - start:.1f} s')

fix_rows = rows_of(results_fix)
compare = pd.DataFrame({'before': yes_share(base_rows), 'after': yes_share(fix_rows)})
compare['change'] = compare['after'] - compare['before']
print(compare.round(2).to_string())

# COMMAND ----------

# --- Rows whose verdict changed
before = base_rows.melt(id_vars='id', value_vars=SCORER_COLS, var_name='scorer', value_name='before')
after = fix_rows.melt(id_vars='id', value_vars=SCORER_COLS, var_name='scorer', value_name='after')
merged = before.merge(after, on=['id', 'scorer'])
changed = merged[merged['before'].fillna('-') != merged['after'].fillna('-')]
print(changed.sort_values(['id', 'scorer'])[['id', 'scorer', 'before', 'after']]
      .to_string(index=False))

# COMMAND ----------

# --- Restore the original prompt so the notebook ends on the Episode 7 agent
SYSTEM_PROMPT = SYSTEM_PROMPT_V1
