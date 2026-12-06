
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator


PROJECT = "/opt/airflow/project"

default_args = {
    "owner": "data-engineering",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=2),
}

with DAG(
    dag_id="bcrp_indicadores_pipeline",
    description="Pipeline de indicadores macroeconomicos del Peru",
    default_args=default_args,
    start_date=datetime(2026, 12, 1),
    schedule="0 8 5 * *",
    catchup=False,
    tags=["BCRP", "Ingenieria de Datos"],
) as dag:

    extraccion = BashOperator(
        task_id="extraccion_bcrp",
        bash_command=f"cd {PROJECT} && python src/extract.py",
    )

    transformacion = BashOperator(
        task_id="transformacion_silver",
        bash_command=f"cd {PROJECT} && python src/transform.py",
    )

    construccion_gold = BashOperator(
        task_id="construccion_gold",
        bash_command=f"cd {PROJECT} && python src/build_gold.py",
    )

    carga_postgresql = BashOperator(
        task_id="carga_postgresql",
        bash_command=f"cd {PROJECT} && python src/load.py",
    )

    pruebas_calidad = BashOperator(
        task_id="pruebas_calidad",
        bash_command=(
            f"cd {PROJECT} && "
            "python -m unittest discover -s tests -v"
        ),
    )

    (
        extraccion
        >> transformacion
        >> construccion_gold
        >> carga_postgresql
        >> pruebas_calidad
    )
