-- Tabela externa: o BigQuery lê os Parquet direto do bucket, sem copiar.
-- {projeto} e {bucket} são trocados pelo atualizar_ouro.py (ou troque à mão no console).
CREATE OR REPLACE EXTERNAL TABLE `{projeto}.faturas_prata.transacoes`
OPTIONS (
  format = 'PARQUET',
  uris = ['gs://{bucket}/prata/transacoes/*.parquet']
);
