"""Run the existing DVC graph through Prefect and record evidence in unified MLflow."""
import hashlib
import json
import os
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
os.environ.setdefault('PREFECT_HOME',str(ROOT/'work/mlops/prefect'))
os.environ.setdefault('DVC_SITE_CACHE_DIR',str(ROOT/'work/dvc-site-cache'))
os.environ['MLFLOW_DISABLE_TELEMETRY']='1'
import mlflow
from prefect import flow, task


@task
def reproduce():
    subprocess.run([str(ROOT/'.venv/Scripts/python.exe'),'-m','dvc','repro','unemployment_vertical_benchmark'],cwd=ROOT,check=True)
@task
def record():
    out=ROOT/'reports/ml/unemployment/vertical'
    report=json.loads((out/'benchmark.json').read_text(encoding='utf-8'))
    mlflow.set_tracking_uri('sqlite:///'+(ROOT/'work/mlops/mlflow.db').as_posix())
    experiment = mlflow.set_experiment('beyond-numbers/unified/HCP_Chomage/vertical-h1')
    from mlflow.tracking import MlflowClient

    client = MlflowClient()
    dataset_hash = hashlib.sha256((out / 'gold_chomage.csv').read_bytes()).hexdigest()
    lock_hash = hashlib.sha256((ROOT / 'dvc.lock').read_bytes()).hexdigest()
    finished = client.search_runs(
        [experiment.experiment_id],
        f"attributes.status = 'FINISHED' and params.dataset_sha256 = '{dataset_hash}'",
    )
    runs=[]
    for result in report['results']:
        parameters = json.dumps(result['params'])
        scores = {
            **result['test'],
            'validation_mae': result['validation_mae'],
            'validation_std': result['validation_std'],
        }
        existing = next(
            (run for run in finished if run.data.params.get('model') == result['model']
             and run.data.params.get('parameters') == parameters
             and all(run.data.metrics.get(key) == value for key, value in scores.items())),
            None,
        )
        if existing is not None:
            runs.append(existing.info.run_id)
            continue
        with mlflow.start_run(run_name=result['model']) as run:
            mlflow.log_params({
                'horizon': 1,
                'model': result['model'],
                'parameters': parameters,
                'git_commit': subprocess.check_output(
                    ['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True
                ).strip(),
                'dataset_sha256': dataset_hash,
                'dvc_lock_sha256': lock_hash,
            })
            mlflow.log_metrics({**scores, 'evaluation_seconds': result['seconds']})
            mlflow.set_tags({'promotion':'not_approved','source':'certified_csv_snapshot','postgresql_extraction':'BLOCKED'})
            for name in ['predictions.png','residuals.png','predictions.csv','benchmark.json','eda.json']:
                mlflow.log_artifact(str(out/name))
            runs.append(run.info.run_id)
    assert all(client.get_run(run_id).info.status == 'FINISHED' for run_id in runs)
    (out/'mlflow_runs.json').write_text(json.dumps({'tracking_uri':mlflow.get_tracking_uri(),'run_ids':runs},indent=2),encoding='utf-8')
    return runs
@flow(name='Beyond Numbers — chômage vertical')
def main():
    reproduce()
    print(record())
if __name__=='__main__':
    main()
