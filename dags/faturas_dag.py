"""Pipeline das faturas: PDF -> bronze -> prata -> ouro.

Roda uma vez por dia. Se não houver PDF novo em dados/entrada/ nem fatura
nova no bronze, as tarefas terminam rápido e o ouro não é recriado.
"""
from datetime import datetime, timedelta

from airflow.sdk import Param, dag, get_current_context, task


@dag(
    dag_id="faturas_pipeline",
    schedule="@daily",
    start_date=datetime(2026, 12, 1),
    catchup=False,  # não tenta rodar os dias passados
    tags=["faturas"],
    default_args={"retries": 2, "retry_delay": timedelta(minutes=2)},
    params={
        # Marque ao disparar à mão para recriar o ouro mesmo sem fatura nova
        # (ex.: depois de mudar um arquivo .sql ou as regras de categoria).
        "forcar_ouro": Param(False, type="boolean", title="Recriar o ouro mesmo sem fatura nova"),
    },
)
def faturas_pipeline():
    # Os imports ficam DENTRO das tarefas: o Airflow relê este arquivo a cada
    # poucos segundos, e importar pandas/pdfplumber aqui em cima deixaria isso lento.

    @task
    def subir_bronze() -> list[str]:
        from subir_bronze import subir_para_bronze
        return subir_para_bronze()

    @task
    def processar_prata(enviados: list[str]) -> list[str]:
        # 'enviados' só existe para criar a dependência; o script processa
        # qualquer PDF do bronze que ainda não tenha Parquet na prata.
        from processar_prata import processar_bronze_para_prata
        return processar_bronze_para_prata()

    @task.short_circuit
    def tem_fatura_nova(gravados: list[str]) -> bool:
        # Se nada novo foi gravado na prata (e não pediram para forçar),
        # pula as tarefas seguintes.
        forcar = get_current_context()["params"]["forcar_ouro"]
        print(f"{len(gravados)} fatura(s) nova(s) na prata; forcar_ouro={forcar}")
        return len(gravados) > 0 or forcar

    @task
    def atualizar_ouro() -> None:
        from atualizar_ouro import atualizar_ouro as rodar_sql
        rodar_sql()

    gravados = processar_prata(subir_bronze())
    tem_fatura_nova(gravados) >> atualizar_ouro()


faturas_pipeline()
