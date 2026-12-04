-- E6 step 5c: similarity search. Run in the SQL editor on the SQL warehouse after the index is ready.
-- Select only file, page and score: the search returns pages, not answers.

-- Query 1 (English)
SELECT file_name, page_number, search_score
FROM vector_search(
  index => 'workspace.charity_lens.report_chunks_idx',
  query_text => 'Which page states the total income and total expenditure of the organisation?',
  num_results => 5
)
ORDER BY search_score DESC;

-- Query 2 (Polish)
SELECT file_name, page_number, search_score
FROM vector_search(
  index => 'workspace.charity_lens.report_chunks_idx',
  query_text => 'przychody i koszty stowarzyszenia w 2025 roku',
  num_results => 5
)
ORDER BY search_score DESC;
