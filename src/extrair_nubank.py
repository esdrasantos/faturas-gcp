import re
import sys
from datetime import date
from decimal import Decimal

import pandas as pd
import pdfplumber

MESES = {"JAN": 1, "FEV": 2, "MAR": 3, "ABR": 4, "MAI": 5, "JUN": 6,
         "JUL": 7, "AGO": 8, "SET": 9, "OUT": 10, "NOV": 11, "DEZ": 12}

# "FATURA 11 SET 2026" no cabeçalho de cada página
RE_FATURA = re.compile(r"FATURA (\d{2}) ([A-Z]{3}) (\d{4})")

# "04 AGO •••• 1234 Loja X - Parcela 5/12 R$ 18,32"  ou  "26 AGO Estorno de ... −R$ 22,54"
RE_LINHA = re.compile(
    r"^(?P<dia>\d{2}) (?P<mes>[A-Z]{3}) "
    r"(?:•+ (?P<cartao>\d{4}) )?"
    r"(?P<descricao>.+?) "
    r"(?P<sinal>[−-])?R\$ (?P<valor>[\d.]+,\d{2})$"
)
RE_PARCELA = re.compile(r" - Parcela (\d+)/(\d+)$")


def valor_br(texto: str) -> Decimal:
    """'1.234,56' -> Decimal('1234.56')"""
    return Decimal(texto.replace(".", "").replace(",", "."))


def data_completa(dia: int, mes: int, venc: date) -> date:
    """A linha só traz dia e mês. O ano vem do vencimento da fatura;
    se o mês da compra for depois do mês do vencimento (ex.: DEZ numa
    fatura de JAN), a compra foi no ano anterior."""
    ano = venc.year - 1 if mes > venc.month else venc.year
    return date(ano, mes, dia)


def extrair(fonte, nome_arquivo: str | None = None) -> pd.DataFrame:
    """fonte = caminho do PDF no disco OU um BytesIO com o PDF baixado do bucket."""
    nome_arquivo = nome_arquivo or str(fonte).replace("\\", "/").split("/")[-1]
    linhas = []
    vencimento = None
    secao = None
    if hasattr(fonte, "seek"):
        fonte.seek(0)
    with pdfplumber.open(fonte) as pdf:
        for pagina in pdf.pages:
            texto = pagina.extract_text() or ""
            for linha in texto.splitlines():
                linha = linha.strip()

                if vencimento is None and (m := RE_FATURA.search(linha)):
                    vencimento = date(int(m[3]), MESES[m[2]], int(m[1]))

                # As seções dizem o tipo do lançamento
                # "TRANSAÇÕES DE ..." se repete no topo de TODA página de lançamentos.
                # Só a primeira ocorrência abre a seção de compras; depois de
                # "Pagamentos e Financiamentos", o cabeçalho repetido não pode
                # voltar a seção para "compras".
                if linha.startswith("TRANSAÇÕES DE"):
                    if secao is None:
                        secao = "compras"
                    continue
                if linha.startswith("Pagamentos e Financiamentos"):
                    secao = "pagamentos"
                    continue
                if secao is None:
                    continue  # páginas de resumo e de opções de pagamento

                m = RE_LINHA.match(linha)
                if not m:
                    continue
                if vencimento is None:
                    raise ValueError("Cabeçalho 'FATURA DD MMM AAAA' não encontrado antes das transações")

                descricao = m["descricao"]
                valor = valor_br(m["valor"])
                if m["sinal"]:
                    valor = -valor
                if valor == 0:
                    continue  # linhas informativas, como "Saldo restante ... R$ 0,00"

                parcela_atual = total_parcelas = None
                if p := RE_PARCELA.search(descricao):
                    parcela_atual, total_parcelas = int(p[1]), int(p[2])
                    descricao = descricao[: p.start()]

                if secao == "pagamentos":
                    tipo = "pagamento" if valor < 0 else "financiamento"
                elif descricao.startswith("Estorno"):
                    tipo = "estorno"
                elif descricao.startswith("IOF de"):
                    tipo = "iof"
                else:
                    tipo = "compra"

                linhas.append({
                    "data_compra": data_completa(int(m["dia"]), MESES[m["mes"]], vencimento),
                    "cartao_final": m["cartao"],
                    "descricao_original": descricao,
                    "valor_brl": valor,
                    "parcela_atual": parcela_atual,
                    "total_parcelas": total_parcelas,
                    "tipo": tipo,
                    "mes_fatura": vencimento.replace(day=1),
                    "arquivo_origem": nome_arquivo,
                })
    df = pd.DataFrame(linhas)
    df["parcela_atual"] = df["parcela_atual"].astype("Int64")
    df["total_parcelas"] = df["total_parcelas"].astype("Int64")
    return df


def ler_resumo(fonte) -> dict:
    """Lê do 'RESUMO DA FATURA ATUAL' a fatura anterior e o total a pagar."""
    if hasattr(fonte, "seek"):
        fonte.seek(0)
    resumo = {}
    with pdfplumber.open(fonte) as pdf:
        for pagina in pdf.pages:
            texto = pagina.extract_text() or ""
            if "RESUMO DA FATURA ATUAL" not in texto:
                continue
            for chave, rotulo in [("fatura_anterior", "Fatura anterior"),
                                  ("total_a_pagar", "Total a pagar")]:
                m = re.search(rf"^{rotulo} R\$ ([\d.]+,\d{{2}})$", texto, re.M)
                if m:
                    resumo[chave] = valor_br(m[1])
            break
    if "total_a_pagar" not in resumo:
        raise ValueError("Resumo da fatura não encontrado")
    resumo.setdefault("fatura_anterior", Decimal("0"))
    return resumo


# O Nubank arredonda cada Pix/boleto parcelado no crédito separadamente, então
# a soma das linhas pode diferir do resumo em alguns centavos.
TOLERANCIA = Decimal("0.10")


def conferir(df: pd.DataFrame, fonte, nome: str = "") -> Decimal:
    """Fatura anterior + todos os lançamentos (inclusive pagamentos) = Total a pagar.

    Incluir a fatura anterior e os pagamentos cobre o caso em que a fatura
    passada não foi paga inteira: o saldo que sobrou entra neste total sem
    aparecer como uma linha de lançamento.
    Devolve a diferença (normalmente 0,00 ou poucos centavos)."""
    resumo = ler_resumo(fonte)
    calculado = resumo["fatura_anterior"] + df["valor_brl"].sum()
    diferenca = calculado - resumo["total_a_pagar"]
    if abs(diferenca) > TOLERANCIA:
        raise ValueError(f"{nome}: calculado {calculado} != impresso "
                         f"{resumo['total_a_pagar']} (diferença {diferenca})")
    if diferenca:
        print(f"Aviso {nome}: diferença de arredondamento de R$ {diferenca}")
    return diferenca


if __name__ == "__main__":
    pdf = sys.argv[1]
    df = extrair(pdf)
    print(df.groupby("tipo")["valor_brl"].agg(["count", "sum"]))
    # conferir(df, pdf, pdf)
    # print(f"OK: {len(df)} lançamentos conferidos com o resumo da fatura")
