"""Envia os PDFs de dados/entrada/ para a camada bronze do bucket
e move cada um para dados/processados/ depois do envio.

Uso:  python subir_bronze.py
Requisitos:  pip install google-cloud-storage python-dotenv
             gcloud auth application-default login   (uma vez)
"""
import os
import re
import shutil
from pathlib import Path

from dotenv import load_dotenv
from google.api_core.exceptions import PreconditionFailed
from google.cloud import storage

load_dotenv()  # lê GCP_PROJECT e GCS_BUCKET do arquivo .env

PROJETO = os.environ["GCP_PROJECT"]
BUCKET = os.environ["GCS_BUCKET"]
PASTA_ENTRADA = Path("dados/entrada")
PASTA_PROCESSADOS = Path("dados/processados")

# "Nubank_2026-09-11.pdf" -> banco "nubank", ano "2026"
RE_NOME = re.compile(r"^(?P<banco>[A-Za-z]+)_(?P<ano>\d{4})-\d{2}-\d{2}\.pdf$")


def caminho_bronze(arquivo: Path) -> str:
    m = RE_NOME.match(arquivo.name)
    if not m:
        raise ValueError(f"Nome fora do padrão Banco_AAAA-MM-DD.pdf: {arquivo.name}")
    return f"bronze/faturas/banco={m['banco'].lower()}/ano={m['ano']}/{arquivo.name}"


def subir_para_bronze() -> list[str]:
    cliente = storage.Client(project=PROJETO)
    bucket = cliente.bucket(BUCKET)
    PASTA_PROCESSADOS.mkdir(parents=True, exist_ok=True)

    enviados = []
    for pdf in sorted(PASTA_ENTRADA.glob("*.pdf")):
        destino = caminho_bronze(pdf)
        blob = bucket.blob(destino)
        try:
            # if_generation_match=0: só grava se o arquivo ainda NÃO existir no bucket.
            # Assim o bronze nunca é sobrescrito por engano.
            blob.upload_from_filename(str(pdf), content_type="application/pdf",
                                      if_generation_match=0)
            print(f"Enviado: gs://{BUCKET}/{destino}")
        except PreconditionFailed:
            print(f"Já existia, pulando: gs://{BUCKET}/{destino}")

        shutil.move(str(pdf), PASTA_PROCESSADOS / pdf.name)
        enviados.append(destino)
    return enviados


if __name__ == "__main__":
    caminhos = subir_para_bronze()
    print(f"{len(caminhos)} arquivo(s) no bronze.")
