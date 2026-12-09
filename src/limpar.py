"""Limpeza da camada prata: estabelecimento, categoria, mascaramento e id."""
import csv
import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ARQUIVO_REGRAS = Path(__file__).with_name("regras_categoria.csv")

# Prefixos de adquirentes/intermediários que aparecem antes do nome da loja
RE_PREFIXO = re.compile(r"^(IFD|EBN|PG|EC|ZP|ASA|PB|MP|PAG|SUMUP|SHOPEE|MERCADOLIVRE)\s?\*\s?")


def carregar_regras() -> list[tuple[str, str]]:
    with open(ARQUIVO_REGRAS, encoding="utf-8") as f:
        return [(r["padrao"].upper(), r["categoria"]) for r in csv.DictReader(f)]


def normalizar_estabelecimento(descricao: str) -> str:
    texto = descricao.upper().strip()
    if texto.startswith("UBER"):
        return "UBER"
    if "IFOOD" in texto:
        return "IFOOD"
    texto = RE_PREFIXO.sub("", texto)
    texto = re.sub(r"\s+", " ", texto)
    return texto.strip(" *-.")


def categorizar(descricao: str, regras) -> str:
    texto = descricao.upper()
    for padrao, categoria in regras:  # a primeira regra que bate vence
        if padrao in texto:
            return categoria
    return "Outros"


def limpar(df: pd.DataFrame) -> pd.DataFrame:
    regras = carregar_regras()
    df = df.copy()

    df.loc[df["tipo"] == "pagamento", "descricao_original"] = "PAGAMENTO DA FATURA"

    df["estabelecimento"] = df["descricao_original"].map(normalizar_estabelecimento)
    # Pix e boletos pagos no crédito: a descrição guarda o destinatário,
    # e o estabelecimento agrupa todos como "PIX NO CREDITO".
    df.loc[df["tipo"] == "financiamento", "estabelecimento"] = "PIX NO CREDITO"
    df["categoria"] = df["descricao_original"].map(lambda d: categorizar(d, regras))
    df.loc[df["tipo"].isin(["pagamento", "financiamento"]), "categoria"] = "Financeiro"
    df.loc[df["tipo"] == "iof", "categoria"] = "Taxas e IOF"
    df["internacional"] = df["descricao_original"].str.contains("IOF|USD|EUR", case=False)

    # id estável: o mesmo PDF reprocessado gera os mesmos ids (a ordem da linha
    # diferencia duas compras iguais no mesmo dia)
    df["id_transacao"] = [
        hashlib.sha1(f"{a}|{i}|{d}|{v}".encode()).hexdigest()[:16]
        for i, (a, d, v) in enumerate(zip(df["arquivo_origem"], df["data_compra"], df["valor_brl"]))
    ]
    df["carregado_em"] = datetime.now(timezone.utc)

    colunas = ["id_transacao", "mes_fatura", "data_compra", "descricao_original",
               "estabelecimento", "categoria", "tipo", "valor_brl", "parcela_atual",
               "total_parcelas", "internacional", "cartao_final", "arquivo_origem",
               "carregado_em"]
    return df[colunas]
