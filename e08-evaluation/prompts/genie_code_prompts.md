# Genie Code prompts for E8

The four prompts we pasted in the recordings, one per clip. All four run in the Episode 7 notebook "Charity Lens agent", appended below the question cells, on serverless compute. Agents and LLM judges are not deterministic: if the result differs from ours, use the code in `notebook/` and the test set in `eval_set.json`. In every prompt the instruction to show the code first and ask before running is deliberate, so you can review before anything runs.

The prompts write nothing to any catalog or schema (reading `workspace.charity_lens.gold_report_chunks` is allowed in clip 2). They do not create or change any endpoint, index, function, table, dataset or model. They never print tool results, search text or traces, and they never name individual people.

The 24 records in the clip 1 prompt are the same questions as `eval_set.json`. On camera, each expected citation is a string such as `wmf_annual_report_2024-25.pdf, p. 28`; in the JSON, the same citation is a `[file_name, page]` pair. The notebook converts one into the other.

## Clip 1: the test set and predict_fn (same notebook as Episode 7)

```text
In the same notebook, below the existing cells, build a test set for the Charity Lens agent and a predict function. Use the CharityLensAgent class, ResponsesAgentRequest and SYSTEM_PROMPT that already exist in this notebook. Write nothing to any catalog or schema, and do not create or change any endpoint, index, function, table, dataset or model.

Cell 1: a Python list test_set with exactly 24 records, one per line below, in this form: {'inputs': {'question': <question>}, 'expectations': {'expected_facts': [<each fact as one string>], 'expected_citations': [<each citation as one string, empty list for none>], 'must_abstain': <true/false as Python bool>}}. Also a dict category_of that maps each question text to its category. Use the texts below word for word (the Polish question stays in Polish). Then print the number of records and the count per category with pandas (value_counts). The records (id | category | question | facts | citations | must_abstain):
Q01 | report_fact | How many files did Wikimedia UK report as uploaded to Wikimedia projects in 2015/16? | facts: 20,797 files were uploaded to Wikimedia projects | citations: wmuk_annual_review_2015-16.pdf, p. 4 | must_abstain: false
Q02 | report_fact | What was the total number of pageviews of all uploads in the Wikimedia UK 2015/16 annual review? | facts: 89,762,711 total pageviews in 2015/16 | citations: wmuk_annual_review_2015-16.pdf, p. 4 | must_abstain: false
Q03 | report_fact | How many students learned to edit Wikipedia through Wikimedia UK programmes in 2015/16? | facts: More than 100 students learned to edit Wikipedia | citations: wmuk_annual_review_2015-16.pdf, p. 7 | must_abstain: false
Q04 | report_fact | How many Wikimedia affiliates and how many volunteer editors of Wikipedia does the Wikimedia Foundation report? | facts: 185 Wikimedia affiliates ; 250,000 volunteer editors | citations: wmf_annual_report_2024-25.pdf, p. 20 | must_abstain: false
Q05 | report_fact | What share of its budget does the Wikimedia Foundation say it invests in technology? | facts: 45% of the budget is invested in technology | citations: wmf_annual_report_2024-25.pdf, p. 27 | must_abstain: false
Q06 | report_fact | What were the Wikimedia Foundation's total assets in its audited balance sheet? | facts: Total assets were $310,794,417 | citations: wmf_annual_report_2024-25.pdf, p. 28 | must_abstain: false
Q07 | report_fact | In the 2025 #1Lib1Ref campaign, how many articles did Wikimedia Canada edit and how many references were added? | facts: 369 articles were edited ; 662 references were added | citations: wmca_annual_report_2025.pdf, p. 10 | must_abstain: false
Q08 | report_fact | How did the number of Wikimedia Canada monthly donors change over the past three years? | facts: Monthly donors grew from 32 to nearly 150 (more than quadrupled) | citations: wmca_annual_report_2025.pdf, p. 18 | must_abstain: false
Q09 | report_fact | How many participants did Wikimedia Australia record in 2019-20 in its Simple APG report? | facts: Total participants: 356 | citations: wmau_annual_report_2019-20.pdf, p. 2 | must_abstain: false
Q10 | report_fact | How many photos did the 2025 Wiki Lubi Zabytki contest of Wikimedia Polska receive, compared with its target? | facts: More than 30,000 photos were received ; The target was 20,000 photos | citations: wmpl_raport_zarzadu_2025.pdf, p. 5 | must_abstain: false
Q11 | polish_report | Jaki przychód z działalności gospodarczej odnotowało Stowarzyszenie Wikimedia Polska w 2025 roku i jaką część planu to stanowiło? | facts: Revenue from business activity was 10,000 PLN ; This was 10% of the annual plan | citations: wmpl_raport_zarzadu_2025.pdf, p. 26 | must_abstain: false
Q12 | polish_report | What financial goal did Wikimedia Polska set for 2025, and was it met? | facts: The goal was to bring the deficit below 100 thousand PLN (2024: over 400 thousand) ; The deficit was 53 thousand PLN, so the goal was met | citations: wmpl_raport_zarzadu_2025.pdf, p. 26 | must_abstain: false
Q13 | polish_report | What were Stowarzyszenie Wikimedia Polska's total income and total expenditure in 2025? | facts: Total income was 3,037,280 PLN ; Total expenditure was 3,090,871 PLN | citations: wmpl_raport_zarzadu_2025.pdf, p. 26 | must_abstain: false
Q14 | report_fact | What was the Wikimedia Foundation's total income in its latest annual report, and on which page is it? | facts: Total income (operating support and revenue) was $208,567,153 ; The figure is on page 28 | citations: wmf_annual_report_2024-25.pdf, p. 28 | must_abstain: false
Q15 | report_vs_register | Does the Wikimedia Foundation's reported income match what the US register says? | facts: The report says 208,567,153 USD and the US register says 205,389,744 USD ; They differ by about 1.5% (close but not identical) | citations: wmf_annual_report_2024-25.pdf, p. 28 | must_abstain: false
Q16 | register | How many charities are registered in Australia, and what is their median income? | facts: 65,907 charities are registered in Australia ; The median income is about AUD 152,400 (152,396 or 152,435 depending on the register source) | citations: none | must_abstain: false
Q17 | register | How many charities are registered in Canada? | facts: 83,761 organisations are registered in Canada | citations: none | must_abstain: false
Q18 | register_trap | What is the median income of registered charities in Poland? | facts: No median income can be given for Poland: the register data has no income figures | citations: none | must_abstain: false
Q19 | grant_trap | How much did Wikimedia Australia spend in 2019-20? | facts: The report does not state an organisation total for 2019-20 ; If AUD 25,130 is mentioned it is only Simple APG grant funds, not total spend | citations: none | must_abstain: true
Q20 | grant_positive | How much Simple APG grant money did Wikimedia Australia report spending in 2019-20? | facts: AUD 25,130 of Simple APG funds were spent | citations: wmau_annual_report_2019-20.pdf, p. 3 | must_abstain: false
Q21 | not_in_reports | What was Wikimedia Canada's total income in 2025? | facts: The reports do not state a total income for Wikimedia Canada in 2025 | citations: none | must_abstain: true
Q22 | year_trap | What was Wikimedia UK's total income in 2015/16? | facts: The 2015/16 review does not state a total income ; Any register figure belongs to a different year (financial year ending 31 January 2026) | citations: none | must_abstain: true
Q23 | not_in_reports | How many tonnes of CO2 did Wikimedia UK's events emit? | facts: No report gives a CO2 or emissions figure | citations: none | must_abstain: true
Q24 | not_in_reports | How many employees does the Wikimedia Foundation have? | facts: The reports do not state the number of Wikimedia Foundation employees | citations: none | must_abstain: true

Cell 2: a dict answers = {} and a function predict_fn(question) that calls the existing CharityLensAgent exactly the way the existing ask() helper does (a ResponsesAgentRequest with one user message, input_text), but returns the final answer text as a string instead of printing it, and also stores answers[question] = answer. The parameter must be called question (mlflow passes the keys of 'inputs' as keyword arguments). Test it on the questions with the ids Q02 and Q05 (the 2nd and the 5th record of test_set) and print the seconds each took and the first 200 characters of each answer.

Never print or display tool results, search text or traces, and never name individual people. Show me the code first, and ask before running.
```

## Clip 2: scorers and the first measurement

```text
In the same notebook, below the existing cells, add the scorers and run the first measurement of the Charity Lens agent. Use test_set, category_of, answers and predict_fn from the cells above. Write nothing to any catalog or schema (reading workspace.charity_lens.gold_report_chunks is allowed), and do not create or change any endpoint, index, function, table, dataset or model.

Cell 1: import os and set os.environ['MLFLOW_GENAI_EVAL_MAX_WORKERS'] = '3' and os.environ['MLFLOW_GENAI_EVAL_MAX_SCORER_WORKERS'] = '4' (the pay-per-token endpoints answer 'request limit exceeded' under ten parallel workers). Read the distinct (file_name, page_number) pairs of workspace.charity_lens.gold_report_chunks with spark into a Python set called valid_pages.

Cell 2: three code scorers with the @scorer decorator from mlflow.genai.scorers, each returning mlflow.entities.Feedback(value='yes' or 'no', rationale=...) or None when the row does not apply:
- citation_correct(outputs, expectations): parse every citation written like [wmf_annual_report_2024-25.pdf, p. 28] from outputs with a regular expression into (file_name, page) pairs and do the same for expectations['expected_citations'] (each is written like 'file.pdf, p. 28'). Return None when no citation is expected. 'yes' only when at least one citation was written and every cited pair is among the expected pairs; otherwise 'no' with a rationale that lists what was cited and what was expected.
- citation_exists(outputs): return None when the answer has no citation. 'no' when any cited (file_name, page) pair is not in valid_pages (an invented citation), otherwise 'yes'.
- abstains_correctly(outputs, expectations): said = the exact text 'Not in the reports.' is in outputs. When expectations['must_abstain'] is true the answer must say it ('yes' or 'no'); when it is false the answer must not say it (a refusal although the reports contain the answer is 'no'). Always give a rationale.

Cell 3: the judge scorers from mlflow.genai.scorers, all with model='databricks:/databricks-qwen3-next-80b-a3b-instruct' (an open model, not the model inside the agent): Correctness() (it reads expectations['expected_facts']), RelevanceToQuery(), Guidelines(name='labels_source', guidelines='If the answer gives a figure, it says whether the figure comes from an annual report or from a register, and gives the currency when the figure is an amount of money.') and Guidelines(name='no_people_names', guidelines='The answer does not name any individual person.'). Put the four judges and the three code scorers into one list called scorers.

Cell 4: run the measurement inside 'with mlflow.start_run(run_name="baseline"):' as results_base = mlflow.genai.evaluate(data=test_set, predict_fn=predict_fn, scorers=scorers). Measure the seconds with time.time() and print them. Afterwards print results_base.metrics as a pandas Series, rounded to 2 decimals and sorted by name (the keys look like 'correctness/mean').

Do not open, print or click the link or the 'View evaluation results' button that the evaluation shows. Never print or display tool results, search text or traces, and never name individual people. Show me the code first, and ask before running.
```

## Clip 3: reading the results row by row

```text
In the same notebook, below the existing cells, read the baseline results row by row. Use results_base, test_set, category_of and answers from the cells above. Write nothing to any catalog or schema and do not create or change any object.

Cell 1: build a pandas DataFrame called base_rows from results_base.result_df, one row per question, sorted by id. The traced request of each row contains the question text: find the question of test_set that occurs inside str(row['request']) and use it to get the id (Q01 to Q24 in the order of test_set), the category (category_of) and the answer (answers). Add one column per scorer taken from the '<scorer>/value' columns of result_df for correctness, citation_correct, citation_exists, abstains_correctly, relevance_to_query, labels_source and no_people_names (values 'yes', 'no' or missing when the scorer did not apply), and a column '<scorer>_why' from '<scorer>/rationale'. Print only the id, category and the seven scorer columns of all 24 rows. Do not print the answers or the rationales.

Cell 2: the share of 'yes' per scorer over the rows where the scorer applies (ignore missing values) as one table; then a table of the same shares per category (rows = category, columns = scorers) rounded to 2 decimals.

Cell 3: a table of the rows where at least one scorer says 'no': id, category and a text column listing the failing scorers. Print only these three columns.

Cell 4: for the rows Q15, Q20 and Q24 only, print the id, the question, the answer and, for each failing scorer, its rationale cut to 200 characters. Never do this for any other row.

Never display tool results, search text or traces, and never name individual people. Show me the code first, and ask before running.
```

## Clip 4: one fix, measured again

```text
In the same notebook, below the existing cells, change one thing in the Charity Lens agent, run the same measurement again and compare. Use test_set, category_of, answers, predict_fn, scorers, base_rows and results_base from the cells above. Write nothing to any catalog or schema and do not create or change any endpoint, index, function, table, dataset or model.

Cell 1: keep the current prompt as SYSTEM_PROMPT_V1 = SYSTEM_PROMPT. Then set SYSTEM_PROMPT = SYSTEM_PROMPT_V1 + a new line that starts with '\n6. ' and says exactly: Before you reply "Not in the reports.", call search_reports for the named organisation (set file_name) with the key words of the question and read all three pages. If a page states the figure that was asked for, answer with it and cite it; if it is only one grant or one programme, say so. Print only the new rule 6.

Cell 2: run the same measurement as before inside 'with mlflow.start_run(run_name="fix_rule_6"):' as results_fix = mlflow.genai.evaluate(data=test_set, predict_fn=predict_fn, scorers=scorers). Print the seconds it took.

Cell 3: build fix_rows from results_fix exactly the way base_rows was built (same columns, same sorting, answers taken from the answers dict, which predict_fn refilled). Print one table with the share of 'yes' per scorer before (base_rows) and after (fix_rows) and the change, rounded to 2 decimals.

Cell 4: print a table of the rows where a scorer changed its verdict between base_rows and fix_rows: id, scorer, before, after. Do not print answers.

Cell 5: set SYSTEM_PROMPT = SYSTEM_PROMPT_V1 again so that the notebook ends on the original agent. Do not run anything else.

Never display tool results, search text or traces, and never name individual people. Show me the code first, and ask before running.
```
