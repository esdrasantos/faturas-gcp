-- Um resumo por mês de fatura. "Gasto" = tudo menos o pagamento da fatura
-- (compras, estornos, IOF e Pix/boletos pagos no crédito).
-- As colunas var_* comparam com a fatura anterior (LAG) e alimentam o
-- texto pequeno embaixo de cada cartão no painel.
CREATE OR REPLACE TABLE `{projeto}.faturas_ouro.gasto_mensal` AS
WITH por_mes AS (
  SELECT
    mes_fatura,
    SUM(IF(tipo != 'pagamento', valor_brl, 0))    AS total_gasto,
    SUM(IF(tipo = 'compra', valor_brl, 0))        AS total_compras_cartao,
    SUM(IF(tipo = 'financiamento', valor_brl, 0)) AS total_pix_boleto_credito,
    COUNTIF(tipo = 'compra')                      AS n_compras,
    AVG(IF(tipo = 'compra', valor_brl, NULL))     AS ticket_medio
  FROM `{projeto}.faturas_prata.transacoes`
  GROUP BY mes_fatura
)
SELECT
  *,
  -- diferença em reais e em % contra a fatura anterior
  total_gasto - LAG(total_gasto) OVER w                                     AS variacao_mes_anterior,
  SAFE_DIVIDE(total_gasto, LAG(total_gasto) OVER w) - 1                     AS variacao_pct,
  n_compras - LAG(n_compras) OVER w                                         AS var_n_compras,
  ticket_medio - LAG(ticket_medio) OVER w                                   AS var_ticket_medio,
  SAFE_DIVIDE(total_pix_boleto_credito, LAG(total_pix_boleto_credito) OVER w) AS pix_vezes_anterior
FROM por_mes
WINDOW w AS (ORDER BY mes_fatura);
