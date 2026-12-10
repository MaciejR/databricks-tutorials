"""Deploy Charity Lens in your own workspace (the deploy-it-yourself kit).

Run from a machine with the Databricks SDK and your own workspace login (a CLI profile or the notebook).
It creates the app if needed, gives it its resources, runs the grants for the app's own identity,
uploads ../app to a new folder in your home and deploys it. It prints no host, id or user name.

    pip install databricks-sdk
    DATABRICKS_CONFIG_PROFILE=<your-profile> python deploy.py
"""
import os, time
from datetime import timedelta
from databricks.sdk import WorkspaceClient
from databricks.sdk.service import apps, workspace as ws

APP = os.environ.get('APP_NAME', 'charity-lens')
MODEL = 'databricks-meta-llama-3-3-70b-instruct'
EXPERIMENT_NAME = os.environ.get('EXPERIMENT_NAME', 'charity_lens_agent_traces')  # Episode 9 experiment, traces in UC
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '..', 'app')
FILES = ['app.py', 'agent.py', 'tracing.py', 'footer.txt', 'app.yaml', 'requirements.txt']

w = WorkspaceClient()
me = w.current_user.me().user_name
warehouse = [x.id for x in w.warehouses.list()][0]
exp = [e for e in w.experiments.search_experiments(filter=f"name LIKE '%/{EXPERIMENT_NAME}'")]

resources = [
    apps.AppResource(name='sql-warehouse', sql_warehouse=apps.AppResourceSqlWarehouse(
        id=warehouse, permission=apps.AppResourceSqlWarehouseSqlWarehousePermission.CAN_USE)),
    apps.AppResource(name='serving-endpoint', serving_endpoint=apps.AppResourceServingEndpoint(
        name=MODEL, permission=apps.AppResourceServingEndpointServingEndpointPermission.CAN_QUERY)),
]
if exp:
    resources.append(apps.AppResource(name='experiment', experiment=apps.AppResourceExperiment(
        experiment_id=exp[0].experiment_id, permission=apps.AppResourceExperimentExperimentPermission.CAN_EDIT)))
else:
    print('No Episode 9 experiment found: the app will run without traces (remove MLFLOW_EXPERIMENT_ID from app.yaml).')

if APP not in [a.name for a in w.apps.list()]:
    w.apps.create_and_wait(app=apps.App(name=APP, resources=resources))
    print('app created')
else:
    w.apps.update(APP, app=apps.App(name=APP, resources=resources))
    print('app resources updated')
app = w.apps.get(APP)
if app.compute_status and app.compute_status.state.value != 'ACTIVE':
    w.apps.start_and_wait(APP)
sp = app.service_principal_client_id
who = chr(96) + sp + chr(96)   # the app identity, quoted

GRANTS = [
    'GRANT USE CATALOG ON CATALOG workspace',
    'GRANT USE SCHEMA ON SCHEMA workspace.charity_lens',
    'GRANT EXECUTE ON FUNCTION workspace.charity_lens.report_facts',
    'GRANT EXECUTE ON FUNCTION workspace.charity_lens.report_vs_register',
    'GRANT EXECUTE ON FUNCTION workspace.charity_lens.jurisdiction_summary',
    'GRANT SELECT ON TABLE workspace.charity_lens.report_chunks_idx',
]
if exp:  # writing traces to the Unity Catalog trace tables
    GRANTS += [f'GRANT SELECT, MODIFY ON TABLE workspace.charity_lens.{t}'
               for t in ('agent_otel_spans', 'agent_otel_logs', 'agent_otel_metrics', 'agent_otel_annotations')]
    GRANTS += [f'GRANT SELECT ON TABLE workspace.charity_lens.{t}' for t in ('agent_trace_metadata', 'agent_trace_unified')]
for g in GRANTS:
    r = w.statement_execution.execute_statement(statement=f'{g} TO {who}', warehouse_id=warehouse, wait_timeout='50s')
    while r.status.state.value in ('PENDING', 'RUNNING'):
        time.sleep(2); r = w.statement_execution.get_statement(r.statement_id)
    print(r.status.state.value, g)

dest = f'/Workspace/Users/{me}/charity_lens_e10/app_deploy_' + time.strftime('%Y%m%d_%H%M%S')
w.workspace.mkdirs(dest)
for f in FILES:
    with open(os.path.join(SRC, f), 'rb') as fh:
        w.workspace.upload(f'{dest}/{f}', fh, format=ws.ImportFormat.AUTO, overwrite=False)
d = w.apps.deploy(APP, apps.AppDeployment(source_code_path=dest)).result(timeout=timedelta(minutes=15))
print('deploy:', d.status.state.value)
print('Open the app from the Apps page. It asks for a sign-in, and on some workspaces it stops after 24 hours.')
