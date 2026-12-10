"""Build the app footer from Unity Catalog tags (run by the deployer, not by the app).

Reads the attribution, licence and source tags that Episode 4 put on the five register tables and writes
footer.txt next to app.py. The app only serves the text, so its identity needs no extra grant to read tags.
"""
import os, sys, time
from databricks.sdk import WorkspaceClient

w = WorkspaceClient()                                   # the deployer's identity
WAREHOUSE_ID = os.environ.get('WAREHOUSE_ID') or [x.id for x in w.warehouses.list()][0]
TABLES = ['silver_uk_charities', 'silver_ca_charities', 'silver_au_charities',
          'silver_us_charities', 'silver_pl_charities']
REPORTS = ('Reports: annual reports of Wikimedia Australia (2019-20), Wikimedia Canada (2025), Wikimedia Foundation '
           '(2024-25), Wikimedia Polska (2025) and Wikimedia UK (2015-16), CC BY-SA 4.0. Figures extracted by us, '
           'not endorsed by the organisations.')

sql = ("SELECT table_name, tag_name, tag_value FROM workspace.information_schema.table_tags "
       "WHERE schema_name = 'charity_lens' AND tag_name IN ('attribution', 'licence', 'source') "
       "AND table_name IN (" + ', '.join(f"'{t}'" for t in TABLES) + ")")
r = w.statement_execution.execute_statement(statement=sql, warehouse_id=WAREHOUSE_ID, wait_timeout='50s')
while r.status.state.value in ('PENDING', 'RUNNING'):
    time.sleep(2); r = w.statement_execution.get_statement(r.statement_id)
tags = {}
for table, name, value in r.result.data_array or []:
    tags.setdefault(table, {})[name] = value

lines = [REPORTS, 'Registers:']
for t in TABLES:
    tg = tags.get(t, {})
    if 'attribution' not in tg:
        sys.exit(f'{t} has no attribution tag: fix the tag, not the footer')
    lines.append(f"- {tg.get('source', t)}. {tg['attribution']} Licence: {tg.get('licence', 'licence tag missing')}.")

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'footer.txt')
open(out, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
print('\n'.join(lines))
