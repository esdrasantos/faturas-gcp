"""Cria os datasets, a tabela externa da prata e (re)gera as tabelas ouro no BigQuery.

Uso:  python src/atualizar_ouro.py
Roda os arquivos de sql/ em ordem alfabética (00_, 10_, 20_...).
"""
import os
from pathlib import Path

from dotenv import load_dotenv
from google.cloud import bigquery

load_dotenv()
PROJETO = os.environ["GCP_PROJECT"]
BUCKET = os.environ["GCS_BUCKET"]
LOCAL = os.environ.get("BQ_LOCATION", "us-central1")  # mesma região do bucket
PASTA_SQL = Path(__file__).resolve().parent.parent / "sql"


def criar_datasets(cliente: bigquery.Client) -> None:
    for nome in ["faturas_prata", "faturas_ouro"]:
        dataset = bigquery.Dataset(f"{PROJETO}.{nome}")
        dataset.location = LOCAL
        cliente.create_dataset(dataset, exists_ok=True)


def atualizar_ouro() -> None:
    cliente = bigquery.Client(project=PROJETO, location=LOCAL)
    criar_datasets(cliente)
    for arquivo in sorted(PASTA_SQL.glob("*.sql")):
        sql = arquivo.read_text(encoding="utf-8")
        sql = sql.replace("{projeto}", PROJETO).replace("{bucket}", BUCKET)
        job = cliente.query(sql)
        job.result()  # espera terminar; levanta erro se o SQL falhar
        mb = (job.total_bytes_processed or 0) / 1e6
        print(f"OK {arquivo.name}  ({mb:.2f} MB lidos)")


if __name__ == "__main__":
    atualizar_ouro()
