# E8: Is the agent any good? (evaluating the Charity Lens agent)

Fifth Charity Lens episode, eighth of ten, and the third on the report side. We measure the agent from Episode 7: a 24-question test set with expected facts and pages, three code scorers and four LLM judges, one run of `mlflow.genai.evaluate` in the notebook (no serving endpoint), a row-by-row read of the failures, and one change to the system prompt measured the same way. The judge is Qwen 3 Next 80B, a different model family from the agent's Llama 3.3 70B. The test set stays in memory; this folder publishes it as JSON. Nothing is deployed.

Blog post: [Is the Agent Any Good? Evaluating the Charity Lens Agent](https://white-pebble-015b3e003.6.azurestaticapps.net/posts/e08-evaluation/)

## What's here
| Path | What |
|---|---|
| `prompts/eval_set.json` | the 24-question test set: id, category, question, expected facts, expected citations, must_abstain |
| `prompts/genie_code_prompts.md` | the four Genie Code prompts used in the clips |
| `notebook/evaluate_charity_lens_agent.py` | a Databricks notebook (source format): load the test set, `predict_fn`, the three code scorers and four judges, the baseline and `fix_rule_6` runs, and the before/after comparison, as they ran in the recording |
| `requirements.txt` | the packages the Episode 7 notebook already installs; Episode 8 adds no extra pin |
| `ATTRIBUTION.md` | licence and attribution for the five reports and the registers |

The notebook is the final version that ran in our recording on 4 December 2026, written by Genie Code from the prompts in `prompts/`. Agents and LLM judges are not deterministic, so yours may come out a little different. One small difference from the recording is listed at the top of the notebook file.

## Requirements
- E4 to E7 done: the tables, view, functions and AI Search index in `workspace.charity_lens`, and the Charity Lens agent notebook from Episode 7 (`CharityLensAgent`, `SYSTEM_PROMPT`, `ResponsesAgentRequest`, and the five tools).
- A notebook on serverless compute. Append these cells below the Episode 7 agent cells in the same session, or run the Episode 7 notebook first in this session so the class and the prompt exist.
- Access to the pay-per-token model endpoints `databricks-meta-llama-3-3-70b-instruct` (the agent) and `databricks-qwen3-next-80b-a3b-instruct` (the judges).
- The code uses your own workspace credentials through the SDK. There are no tokens, hosts or ids in this folder; fill in nothing.

## Objects created
None in Unity Catalog. The test set is a Python list. The two measurement runs are named MLflow runs (`baseline` and `fix_rule_6`) in the notebook's own experiment. This episode does not create a table, dataset, index, endpoint or model, and it does not bind a new experiment. A last cell puts the original Episode 7 system prompt back.

## Data and licences
The reports are CC BY-SA 4.0 (the Foundation report: text only); attributions are in `ATTRIBUTION.md`. Annual reports can name individual people, so the prompts never display report text, the agent's system prompt forbids naming people, and nothing in this folder contains report text. The register data are covered by the E4 attributions.

The test set contains expected facts and page numbers, not report prose. One question is in Polish, the language of that report. No question names a person.

Charity Lens is independent and not endorsed by any of these publishers. Information, not financial or legal advice.
