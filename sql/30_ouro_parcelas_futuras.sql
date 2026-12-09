-- Quanto já está comprometido nos próximos meses por compras parceladas.
-- Usa só a fatura mais recente: a mesma compra parcelada aparece em toda fatura,
-- e somar todas contaria a mesma parcela várias vezes.
CREATE OR REPLACE TABLE `{projeto}.faturas_ouro.parcelas_futuras` AS
WITH ultima AS (
  SELECT *
  FROM `{projeto}.faturas_prata.transacoes`
  WHERE mes_fatura = (SELECT MAX(mes_fatura) FROM `{projeto}.faturas_prata.transacoes`)
    AND total_parcelas IS NOT NULL
    AND parcela_atual < total_parcelas
)
SELECT
  DATE_ADD(mes_fatura, INTERVAL k MONTH) AS mes_futuro,
  SUM(valor_brl)                         AS valor_comprometido,
  COUNT(*)                               AS n_compras  -- compras parceladas com parcela neste mês
FROM ultima,
  UNNEST(GENERATE_ARRAY(1, total_parcelas - parcela_atual)) AS k
GROUP BY mes_futuro;
