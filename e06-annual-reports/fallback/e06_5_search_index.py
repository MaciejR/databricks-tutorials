# E6 step 5b: AI Search (Delta Sync) index over workspace.charity_lens.gold_report_chunks.
# Databricks notebook. Run the cells in order, one per cell. This is the code Genie Code wrote in our recording.

# Cell 1
# %pip install databricks-vectorsearch
# dbutils.library.restartPython()

# Cell 2: client and endpoint lookup (workspace authentication, no tokens in code)
from databricks.vector_search.client import VectorSearchClient

client = VectorSearchClient()
endpoints = client.list_endpoints()["endpoints"]
endpoint_name = endpoints[0]["name"]  # use the workspace's one AI Search endpoint
# Do not print, display or log endpoint_name or the endpoint list.

# Cell 3: create the index (assign the result so nothing is printed)
index = client.create_delta_sync_index(
    endpoint_name=endpoint_name,
    index_name="workspace.charity_lens.report_chunks_idx",
    source_table_name="workspace.charity_lens.gold_report_chunks",
    pipeline_type="TRIGGERED",
    primary_key="chunk_id",
    embedding_source_column="chunk_text",
    embedding_model_endpoint_name="databricks-gte-large-en",
)

# Cell 4: poll until ready. In our run: ready=true with 147 rows after 267 s (about 4.5 minutes).
import time

start = time.time()
while True:
    status = index.describe()["status"]
    ready = status.get("ready")
    row_count = status.get("indexed_row_count") or 0
    elapsed = int(time.time() - start)
    print(f"elapsed={elapsed}s ready={str(ready).lower()} indexed_rows={row_count}", flush=True)
    if ready:
        break
    time.sleep(20)

print(f"Index ready after {int((time.time() - start) / 60)} min(s)")
