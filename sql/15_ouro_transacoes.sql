-- Cópia nativa das transações da prata, para o painel e o notebook.
-- Mais rápida que a tabela externa e com colunas prontas para filtros.
CREATE OR REPLACE TABLE `{projeto}.faturas_ouro.transacoes` AS
SELECT
  *,
  ['Domingo', 'Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado']
    [OFFSET(EXTRACT(DAYOFWEEK FROM data_compra) - 1)]  AS dia_semana,
  EXTRACT(DAYOFWEEK FROM data_compra)                  AS dia_semana_ordem,  -- 1 = Domingo ... 7 = Sábado
  EXTRACT(DAYOFWEEK FROM data_compra) IN (1, 7)        AS fim_de_semana,
  DATE_TRUNC(data_compra, MONTH)                       AS mes_compra
FROM `{projeto}.faturas_prata.transacoes`;
