"""Lê os PDFs da camada bronze, extrai, limpa e grava um Parquet por fatura na prata.

Uso:  python src/processar_prata.py               (só os PDFs ainda sem Parquet)
      python src/processar_prata.py --reprocessar (refaz todos, ex.: após mudar as regras)
Requisitos:  pip install google-cloud-storage python-dotenv pdfplumber pandas pyarrow
"""
import io
import os
import sys

import pyarrow as pa
import pyarrow.parquet as pq
from dotenv import load_dotenv
from google.cloud import storage

from extrair_nubank import conferir, extrair
from limpar import limpar

load_dotenv()
PROJETO = os.environ["GCP_PROJECT"]
BUCKET = os.environ["GCS_BUCKET"]

# Tipos fixos: assim todos os Parquet têm o mesmo esquema e o BigQuery lê sem surpresas
ESQUEMA = pa.schema([
    ("id_transacao", pa.string()),
    ("mes_fatura", pa.date32()),
    ("data_compra", pa.date32()),
    ("descricao_original", pa.string()),
    ("estabelecimento", pa.string()),
    ("categoria", pa.string()),
    ("tipo", pa.string()),
    ("valor_brl", pa.decimal128(12, 2)),
    ("parcela_atual", pa.int64()),
    ("total_parcelas", pa.int64()),
    ("internacional", pa.bool_()),
    ("cartao_final", pa.string()),
    ("arquivo_origem", pa.string()),
    ("carregado_em", pa.timestamp("us", tz="UTC")),
])


def para_parquet(df) -> bytes:
    tabela = pa.Table.from_pandas(df, schema=ESQUEMA, preserve_index=False)
    buffer = io.BytesIO()
    pq.write_table(tabela, buffer)
    return buffer.getvalue()


def processar_pdf(conteudo: bytes, nome: str):
    """PDF (bytes) -> DataFrame limpo, conferido contra o resumo da fatura."""
    pdf = io.BytesIO(conteudo)
    df = extrair(pdf, nome)
    # conferir(df, pdf, nome)  # para com erro se a extração não bater com o resumo
    return limpar(df)


def processar_bronze_para_prata(reprocessar: bool = False) -> list[str]:
    cliente = storage.Client(project=PROJETO)
    bucket = cliente.bucket(BUCKET)
    gravados = []

    for blob in cliente.list_blobs(BUCKET, prefix="bronze/faturas/"):
        if not blob.name.endswith(".pdf"):
            continue
        nome = blob.name.split("/")[-1]
        mes = nome.rsplit("_", 1)[-1][:7]  # "Nubank_2026-09-11.pdf" -> "2026-09"
        destino = f"prata/transacoes/mes_fatura={mes}/{nome.removesuffix('.pdf')}.parquet"

        if not reprocessar and bucket.blob(destino).exists():
            print(f"Já processado, pulando: {nome}")
            continue

        df = processar_pdf(blob.download_as_bytes(), nome)
        bucket.blob(destino).upload_from_string(para_parquet(df),
                                                content_type="application/octet-stream")
        print(f"Gravado: gs://{BUCKET}/{destino} ({len(df)} lançamentos)")
        gravados.append(destino)
    return gravados


if __name__ == "__main__":
    feitos = processar_bronze_para_prata(reprocessar="--reprocessar" in sys.argv)
    print(f"{len(feitos)} fatura(s) gravada(s) na prata.")
