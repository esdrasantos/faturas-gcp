-- Gasto por categoria em cada mês, com a participação da categoria no mês.
CREATE OR REPLACE TABLE `{projeto}.faturas_ouro.gasto_categoria_mes` AS
WITH base AS (
  SELECT
    mes_fatura,
    categoria,
    SUM(valor_brl) AS total,
    COUNT(*)       AS n_lancamentos
  FROM `{projeto}.faturas_prata.transacoes`
  WHERE tipo != 'pagamento'
  GROUP BY mes_fatura, categoria
)
SELECT
  *,
  SAFE_DIVIDE(total, SUM(total) OVER (PARTITION BY mes_fatura)) AS participacao
FROM base;
