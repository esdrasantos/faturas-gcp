# Faturas de cartão no Google Cloud

Pipeline de dados de ponta a ponta que transforma as faturas em PDF do cartão de crédito (Nubank) em tabelas analíticas no BigQuery, com análise estatística em cadernos Jupyter e um painel no Looker Studio (Data Studio).

O projeto segue a arquitetura **lakehouse em medalhão** (bronze → prata → ouro), usa o **Apache Airflow** para orquestrar o ETL e foi desenhado para custar **zero ou quase zero**: o Airflow roda no seu computador com Docker, e o resto cabe nas cotas gratuitas do Google Cloud.

> Este repositório não contém nenhuma fatura, dado pessoal ou credencial. Todos os exemplos usam nomes fictícios, como `seu-projeto-gcp` e `seu-bucket`.

---

## Sumário

1. [Arquitetura](#arquitetura)
2. [Estrutura de pastas](#estrutura-de-pastas)
3. [Pré-requisitos](#pré-requisitos)
4. [Configuração do Google Cloud](#configuração-do-google-cloud)
5. [Configuração local](#configuração-local)
6. [Rodando os scripts à mão](#rodando-os-scripts-à-mão)
7. [Airflow com Docker](#airflow-com-docker)
8. [Camadas e tabelas](#camadas-e-tabelas)
9. [Regras de categoria](#regras-de-categoria)
10. [Cadernos de análise (Jupyter no VS Code)](#cadernos-de-análise-jupyter-no-vs-code)
11. [Painel no Looker Studio](#painel-no-looker-studio)
12. [Custos](#custos)
13. [Publicando no GitHub com segurança](#publicando-no-github-com-segurança)
14. [Problemas comuns](#problemas-comuns)

---

## Arquitetura

```
 E-mail do banco
       │  (você baixa o PDF)
       ▼
 💻 dados/entrada/Nubank_AAAA-MM-DD.pdf
       │
       │  Airflow (Docker, no seu computador) ─ DAG faturas_pipeline, diária
       │
       ├─ 1. subir_bronze      PDF  ─────────────▶ ☁️ GCS  bronze/faturas/banco=nubank/ano=AAAA/
       │                       (e move o PDF para 💻 dados/processados/)
       │
       ├─ 2. processar_prata   bronze ─ extrai ─ confere ─ limpa ─▶ ☁️ GCS  prata/transacoes/mes_fatura=AAAA-MM/*.parquet
       │
       ├─ 3. tem_fatura_nova   pula o passo 4 se nada novo entrou na prata
       │
       └─ 4. atualizar_ouro    roda sql/*.sql no ☁️ BigQuery
                               faturas_prata.transacoes (tabela externa sobre os Parquet)
                               faturas_ouro.*            (tabelas nativas para BI e análise)
                                      │
                    ┌─────────────────┴─────────────────┐
                    ▼                                   ▼
        📓 Jupyter (VS Code)                   📊 Looker Studio
        estatística descritiva,                painel de 4 páginas
        testes e previsão → faturas_ouro.estat_*
```

**Regra geral:** todo código roda no seu computador (dentro do Airflow) e todo dado guardado fica no GCP. As consultas SQL rodam dentro do BigQuery; o Airflow só as dispara. O bucket é a fonte de verdade: dá para reprocessar tudo a partir do bronze se o código de limpeza mudar.

| # | Etapa | Onde o código roda | Lê de | Grava em |
|---|---|---|---|---|
| 0 | Baixar o PDF do e-mail | Você, à mão | E-mail | 💻 `dados/entrada/` |
| 1 | Enviar ao bronze (`subir_bronze.py`) | 💻 Airflow | 💻 `dados/entrada/` | ☁️ `gs://…/bronze/` |
| 2 | Extrair (`extrair_nubank.py`) | 💻 Airflow | ☁️ bronze | memória |
| 3 | Conferir o total e limpar (`limpar.py`) | 💻 Airflow | memória | memória |
| 4 | Salvar na prata (`processar_prata.py`) | 💻 Airflow | memória | ☁️ `gs://…/prata/` (Parquet) |
| 5 | Atualizar o ouro (`atualizar_ouro.py` + `sql/`) | ☁️ BigQuery | ☁️ prata | ☁️ `faturas_ouro` |
| 6 | Análise estatística | 💻 Jupyter | ☁️ `faturas_ouro` | ☁️ `faturas_ouro.estat_*` |
| 7 | Painel | ☁️ Looker Studio | ☁️ `faturas_ouro` | — |

---

## Estrutura de pastas

```
faturas-gcp/
├── dags/
│   └── faturas_dag.py            # DAG do Airflow (bronze → prata → ouro)
├── src/                          # scripts Python (montado no Airflow em /opt/airflow/src)
│   ├── subir_bronze.py           # dados/entrada/*.pdf → bucket bronze
│   ├── extrair_nubank.py         # PDF → DataFrame + conferência com o resumo da fatura
│   ├── limpar.py                 # estabelecimento, categoria, id_transacao
│   ├── regras_categoria.csv      # trecho da descrição → categoria
│   ├── processar_prata.py        # bronze → Parquet na prata
│   └── atualizar_ouro.py         # cria datasets e roda os SQL do ouro
├── sql/                          # rodados em ordem alfabética
│   ├── 00_prata_externa.sql
│   ├── 10_ouro_gasto_mensal.sql
│   ├── 15_ouro_transacoes.sql
│   ├── 20_ouro_gasto_categoria_mes.sql
│   ├── 25_ouro_gasto_dia_semana.sql
│   └── 30_ouro_parcelas_futuras.sql
├── cadernos/
│   └── estatistica_descritiva.ipynb  # estatística descritiva dos gastos
├── dados/                        # FORA do Git
│   ├── entrada/                  # solte aqui o PDF baixado
│   └── processados/              # o pipeline move o PDF para cá depois do envio
├── logs/ config/ plugins/        # criados pelo Airflow (fora do Git)
├── .env                          # suas configurações (FORA do Git)
├── .env.example                  # modelo do .env (vai para o Git)
├── .gitignore
├── Dockerfile                    # imagem do Airflow + requirements.txt
├── docker-compose.yaml           # Airflow 3.4 enxuto (LocalExecutor + Postgres)
├── requirements.txt
└── README.md
```

---

## Pré-requisitos

| Ferramenta | Para quê |
|---|---|
| Conta Google com um projeto no [Google Cloud](https://console.cloud.google.com/) e faturamento ativado | Cloud Storage e BigQuery (fica dentro das cotas gratuitas) |
| [Google Cloud CLI (`gcloud`)](https://cloud.google.com/sdk/docs/install) | criar o bucket e gerar a credencial local |
| Python 3.11+ | rodar os scripts e os cadernos |
| [Docker Desktop](https://www.docker.com/products/docker-desktop/) | rodar o Airflow (reserve ao menos 4 GB de memória para ele) |
| VS Code com as extensões Python e Jupyter | cadernos de análise |

Os comandos abaixo estão em **PowerShell (Windows)**. No Linux/macOS a diferença é só a barra (`/` em vez de `\`) e a ativação do ambiente (`source .venv/bin/activate`).

---

## Configuração do Google Cloud

Faça uma vez só.

### 1. Descobrir o ID do projeto

O `gcloud` usa o **ID** do projeto, não o nome. O ID é único no mundo e costuma ter um sufixo numérico (ex.: `faturas-123456`).

```powershell
gcloud projects list                # coluna PROJECT_ID
gcloud config set project SEU_PROJECT_ID
```

### 2. Ativar as APIs

```powershell
gcloud services enable storage.googleapis.com bigquery.googleapis.com
```

### 3. Criar o bucket do lakehouse

Privado, em uma região que entra na cota gratuita do Cloud Storage (`us-central1`, `us-east1` ou `us-west1`):

```powershell
gcloud storage buckets create gs://SEU_BUCKET `
  --location=us-central1 `
  --default-storage-class=STANDARD `
  --uniform-bucket-level-access `
  --public-access-prevention
```

- `--uniform-bucket-level-access`: permissões valem para o bucket inteiro, sem exceções por arquivo.
- `--public-access-prevention`: impede que qualquer arquivo seja exposto publicamente por engano.

Os datasets do BigQuery (`faturas_prata` e `faturas_ouro`) **não** precisam ser criados à mão: o `atualizar_ouro.py` os cria na mesma região do bucket (variável `BQ_LOCATION`). O BigQuery só lê uma tabela externa se o dataset estiver na mesma região do bucket.

### 4. Credencial local (Application Default Credentials)

Os scripts, o Airflow e os cadernos **não guardam chave nenhuma**: usam a credencial da sua conta Google gerada pelo `gcloud`.

```powershell
gcloud auth application-default login
gcloud auth application-default set-quota-project SEU_PROJECT_ID
```

No login, o navegador abre: entre com a conta dona do projeto e marque **todas** as caixas de permissão. A credencial fica em `%APPDATA%\gcloud\application_default_credentials.json` (Windows) ou `~/.config/gcloud/` (Linux/macOS), fora do repositório.

> Não use chave JSON de conta de serviço neste projeto. Se um dia usar, ela **nunca** pode ir para o Git.

---

## Configuração local

### 1. Clonar e criar as pastas de dados

```powershell
git clone <url-do-repositorio> faturas-gcp
cd faturas-gcp
mkdir dados\entrada, dados\processados
```

### 2. Criar o `.env`

Copie o modelo e preencha:

```powershell
Copy-Item .env.example .env
```

`.env.example`:

```dotenv
# ID do projeto no Google Cloud (gcloud projects list → PROJECT_ID)
GCP_PROJECT=seu-projeto-gcp
# Nome do bucket do lakehouse, sem gs://
GCS_BUCKET=seu-bucket
# Região dos datasets do BigQuery; igual à do bucket (padrão: us-central1)
BQ_LOCATION=us-central1
# Usuário do Airflow dentro do contêiner (no Windows pode deixar 50000)
AIRFLOW_UID=50000
```

| Variável | Usada por | Obrigatória |
|---|---|---|
| `GCP_PROJECT` | todos os scripts, a DAG e os cadernos | sim |
| `GCS_BUCKET` | `subir_bronze.py`, `processar_prata.py`, `atualizar_ouro.py` | sim |
| `BQ_LOCATION` | `atualizar_ouro.py` | não (padrão `us-central1`) |
| `AIRFLOW_UID` | `docker-compose.yaml` | não (padrão `50000`) |

> Se criar o `.env` pelo PowerShell com `Set-Content`, use `-Encoding ascii`. Sem isso o PowerShell pode gravar um caractere invisível no começo do arquivo, e o Python não encontra `GCP_PROJECT`.

### 3. Ambiente Python

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Se a ativação der erro de "execução de scripts desabilitada", rode uma vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

O `requirements.txt` traz **todas** as dependências do projeto, então esse único `pip install` já prepara os scripts e os cadernos:

| Grupo | Pacotes |
|---|---|
| Leitura dos PDFs | `pdfplumber` |
| Tabelas e Parquet | `pandas`, `pyarrow` |
| Google Cloud | `google-cloud-storage`, `google-cloud-bigquery`, `db-dtypes`, `pandas-gbq` |
| Configuração | `python-dotenv` |
| Cadernos e análise | `ipykernel`, `matplotlib`, `seaborn`, `scipy`, `statsmodels` |
| Exportar caderno em PDF | `nbconvert[webpdf]` |

> Como o `Dockerfile` instala o mesmo `requirements.txt`, mudar esse arquivo pede `docker compose up -d --build` para o Airflow enxergar a mudança.

---

## Rodando os scripts à mão

Útil para testar cada etapa antes de ligar o Airflow. Sempre na raiz do projeto, com o `.venv` ativado.

1. Coloque os PDFs em `dados\entrada\`. O nome **precisa** seguir o padrão `Banco_AAAA-MM-DD.pdf` (ex.: `Nubank_2026-09-11.pdf`), que é o nome do anexo que o Nubank envia. A data é a do vencimento.

2. Enviar ao bronze:
   ```powershell
   python src\subir_bronze.py
   gcloud storage ls -r gs://SEU_BUCKET/bronze/
   ```
   O envio usa `if_generation_match=0`: um arquivo que já existe no bronze **nunca** é sobrescrito.

3. Processar para a prata (só os PDFs que ainda não têm Parquet):
   ```powershell
   python src\processar_prata.py
   python src\processar_prata.py --reprocessar   # refaz todos (ex.: depois de mudar as regras)
   ```

4. Atualizar o ouro:
   ```powershell
   python src\atualizar_ouro.py
   ```

Para testar só a extração de um PDF local, sem nuvem: `python src\extrair_nubank.py caminho\da\fatura.pdf`.

### Como a extração funciona

- A fatura do Nubank não tem grade, então o `extract_table()` do pdfplumber não serve. O `extrair_nubank.py` usa `extract_text()` e uma expressão regular por linha (dia, mês, final do cartão, descrição, sinal e valor).
- **Data completa:** a linha só traz `04 AGO`. O ano vem do cabeçalho `FATURA DD MMM AAAA`; uma compra de DEZ numa fatura de JAN recebe o ano anterior.
- **Tipo do lançamento** pela seção do PDF: `compra`, `estorno`, `iof`, `pagamento` ou `financiamento` (Pix e boletos pagos no crédito). A seção "Pagamentos e Financiamentos" continua valendo nas páginas seguintes, mesmo com o cabeçalho "TRANSAÇÕES DE…" repetido no topo.
- **Parcelas:** `- Parcela 5/12` vira `parcela_atual = 5` e `total_parcelas = 12`.
- **Conferência:** antes de gravar qualquer coisa, o script confere `fatura anterior + todos os lançamentos = total a pagar` com o resumo impresso na fatura. Isso cobre faturas anteriores pagas parcialmente. A tolerância é de R$ 0,10, porque o Nubank arredonda cada Pix parcelado separadamente. Se não bater, o processamento **para com erro**.

---

## Airflow com Docker

O `docker-compose.yaml` é o compose oficial do Airflow 3.4 enxugado: usa o `LocalExecutor` (sem Redis nem worker separado) e um Postgres para os metadados. O `Dockerfile` instala o `requirements.txt` dentro da imagem do Airflow.

O que o compose monta no contêiner:

| No seu computador | No contêiner |
|---|---|
| `dags\` | `/opt/airflow/dags` |
| `src\` | `/opt/airflow/src` (está no `PYTHONPATH`) |
| `sql\` | `/opt/airflow/sql` |
| `dados\` | `/opt/airflow/dados` |
| `%APPDATA%\gcloud\application_default_credentials.json` | `/opt/airflow/gcp/adc.json` (só leitura) |

O `.env` é lido pelo compose (`env_file`), então o contêiner recebe `GCP_PROJECT` e `GCS_BUCKET` sem nada extra.

> **Linux/macOS:** troque a linha do volume da credencial por `~/.config/gcloud/application_default_credentials.json:/opt/airflow/gcp/adc.json:ro`.
>
> Troque também `AIRFLOW__API_AUTH__JWT_SECRET` por um texto aleatório seu.

### Subir

Com o Docker Desktop aberto, na raiz do projeto:

```powershell
docker compose up airflow-init        # só na primeira vez: cria o banco e o usuário airflow/airflow
docker compose up -d --build          # sobe tudo em segundo plano
docker compose ps                     # espere o apiserver ficar (healthy), leva 1 a 2 minutos
```

Interface: <http://localhost:8080>, usuário `airflow`, senha `airflow`.

```powershell
docker compose down                   # parar
docker compose logs airflow-apiserver --tail 40   # ver erros
```

### Quando precisa reconstruir a imagem

| Você mudou… | O que fazer |
|---|---|
| `requirements.txt` ou `Dockerfile` | `docker compose up -d --build` |
| um `.py` em `src\` ou `dags\`, um `.sql` ou o `regras_categoria.csv` | nada: as pastas são montadas, o Airflow vê a mudança na próxima execução (a DAG aparece em até ~1 min) |
| `.env` ou `docker-compose.yaml` | `docker compose up -d` (recria os contêineres) |

### A DAG `faturas_pipeline`

- Roda **uma vez por dia** (`@daily`, fuso `America/Sao_Paulo`), sem `catchup`. Começa **pausada**: ative o botão ao lado do nome.
- Tarefas: `subir_bronze` → `processar_prata` → `tem_fatura_nova` → `atualizar_ouro`.
- Se nenhuma fatura nova entrou na prata, `tem_fatura_nova` pula o `atualizar_ouro` (aparece **rosa / skipped**). Isso é o comportamento esperado em dias sem PDF novo.
- Duas novas tentativas automáticas por tarefa, com 2 minutos de intervalo.

**Disparar à mão e forçar o ouro:** em **Dags → faturas_pipeline → Trigger (▶)**, marque **"Recriar o ouro mesmo sem fatura nova"** (`forcar_ouro`). Use depois de mudar um `.sql` ou as regras de categoria.

---

## Camadas e tabelas

### Bronze — Cloud Storage

`gs://SEU_BUCKET/bronze/faturas/banco=nubank/ano=AAAA/Nubank_AAAA-MM-DD.pdf`

O PDF original, imutável.

### Prata — Cloud Storage (Parquet) + tabela externa no BigQuery

`gs://SEU_BUCKET/prata/transacoes/mes_fatura=AAAA-MM/Nubank_AAAA-MM-DD.parquet`

Um Parquet por fatura, com esquema fixo. A tabela `faturas_prata.transacoes` é **externa**: o BigQuery lê os Parquet direto do bucket, sem copiar.

| Coluna | Tipo | Descrição |
|---|---|---|
| `id_transacao` | STRING | hash estável (arquivo + ordem + data + valor); reprocessar gera os mesmos ids |
| `mes_fatura` | DATE | mês da fatura, sempre no dia 1 |
| `data_compra` | DATE | data real do lançamento |
| `descricao_original` | STRING | texto da fatura, sem o "- Parcela X/Y" |
| `estabelecimento` | STRING | descrição normalizada (sem prefixos como `IFD*`, `PG *`); Pix/boleto no crédito = `PIX NO CREDITO` |
| `categoria` | STRING | pelas [regras de categoria](#regras-de-categoria) |
| `tipo` | STRING | `compra`, `estorno`, `iof`, `pagamento`, `financiamento` |
| `valor_brl` | NUMERIC(12,2) | negativo para estornos e pagamentos |
| `parcela_atual`, `total_parcelas` | INT64 | vazios se à vista |
| `internacional` | BOOL | descrição contém IOF, USD ou EUR |
| `cartao_final` | STRING | 4 últimos dígitos (vazio quando não há cartão) |
| `arquivo_origem` | STRING | nome do PDF |
| `carregado_em` | TIMESTAMP | quando foi processado |

### Ouro — BigQuery (`faturas_ouro`)

Recriadas do zero (`CREATE OR REPLACE`) a cada execução do `atualizar_ouro`. Os `.sql` usam `{projeto}` e `{bucket}`, que o script troca pelos valores do `.env`.

| Tabela | Arquivo | Conteúdo |
|---|---|---|
| `gasto_mensal` | `10_…` | total gasto, compras, Pix/boleto no crédito, nº de compras, ticket médio e variação contra a fatura anterior (`LAG`) |
| `transacoes` | `15_…` | cópia nativa da prata + `dia_semana`, `dia_semana_ordem`, `fim_de_semana`, `mes_compra` (base do painel e dos cadernos) |
| `gasto_categoria_mes` | `20_…` | total e participação de cada categoria por fatura |
| `gasto_dia_semana` | `25_…` | gasto médio por dia da semana (contando dias sem compra) contra a média da fatura |
| `parcelas_futuras` | `30_…` | valor já comprometido nos próximos meses, a partir da fatura mais recente |

"Gasto" é tudo menos o pagamento da fatura (`tipo != 'pagamento'`). Para criar uma nova tabela ouro, basta acrescentar um arquivo em `sql\` com o prefixo numérico na ordem desejada.

---

## Regras de categoria

`src/regras_categoria.csv` tem duas colunas, `padrao` e `categoria`:

```csv
padrao,categoria
UBER,Transporte
IFOOD,Delivery
FARMACIA,Saúde
```

- A busca é por **trecho** da descrição, sem diferenciar maiúsculas.
- **A primeira regra que bate vence.** Coloque as regras mais específicas antes das genéricas (ex.: `AMAZON DIGITAL` → Assinaturas antes de `AMAZON` → Compras online).
- O que não bater em nenhuma regra vira `Outros`.
- Independentemente das regras: `pagamento` e `financiamento` viram `Financeiro`, e `iof` vira `Taxas e IOF`.

**Depois de mudar as regras**, a prata precisa ser refeita, porque a categoria é gravada no Parquet:

```powershell
python src\processar_prata.py --reprocessar
```

E em seguida o ouro: rode `python src\atualizar_ouro.py` ou dispare a DAG com **forcar_ouro** marcado.

---

## Cadernos de análise (Jupyter no VS Code)

Os cadernos em `cadernos/` leem a camada ouro, principalmente `faturas_ouro.transacoes`, e fazem a análise estatística dos gastos.

### `estatistica_descritiva.ipynb`

Analisa as compras e financiamentos (sem pagamentos e estornos), por compra e por dia, nesta ordem:

1. **Preparação:** carga da camada ouro, conferência de tipos, nulos e duplicados, e a tabela diária (`n_compras`, `total_gasto`) com os dias sem compra como zero (`reindex` com `pd.date_range`).
2. **Tendência central e dispersão:** média, mediana, moda, desvio-padrão, variância, amplitude, coeficiente de variação, quartis e IQR.
3. **Forma da distribuição:** assimetria e curtose (também em escala log), histograma com KDE e ECDF.
4. **Outliers:** boxplot, regra do IQR e comparação das estatísticas com e sem outliers.
5. **Por categoria:** tabela de estatísticas, total em barras, violinos e Pareto das categorias.
6. **Por estabelecimento:** top 10 por total e por frequência e concentração do gasto (Pareto).
7. **No tempo:** gasto mensal, médias e medianas móveis de 7 dias, gasto diário por dia da semana e heatmap mês × dia da semana.
8. **Relação entre variáveis:** correlação de Spearman entre nº de compras e gasto do dia e dispersão com linha de regressão.

Cada medida vem com um texto de interpretação impresso junto do resultado, com as regras de leitura e uma conclusão calculada a partir dos dados de quem roda o caderno. Por isso o caderno não traz conclusões fixas: ele serve para qualquer pessoa analisar as próprias faturas. Próximos passos: probabilidades úteis (empíricas e por modelo, como a log-normal) e regressão com análise de resíduos.

### Configurar

1. As bibliotecas de análise já vêm no `requirements.txt` ([Ambiente Python](#3-ambiente-python)); não há nada extra para instalar.
2. No VS Code, abra o `.ipynb` e escolha o `.venv` como kernel (canto superior direito).
3. A autenticação é a mesma do pipeline: `gcloud auth application-default login`, feito uma vez no terminal. O caderno **não faz login** e não guarda nenhuma credencial.

### Ler os dados

O ID do projeto vem do `.env` (uma pasta acima de `cadernos/`):

```python
import os
import pandas as pd
from dotenv import load_dotenv
from google.cloud import bigquery

load_dotenv("../.env")
PROJETO = os.getenv("GCP_PROJECT")

client = bigquery.Client(project=PROJETO)
df = client.query(f"SELECT * FROM `{PROJETO}.faturas_ouro.transacoes`").to_dataframe(
    create_bqstorage_client=False   # tabelas pequenas: dispensa a BigQuery Storage API
)

df["data_compra"] = pd.to_datetime(df["data_compra"])
df["valor_brl"] = df["valor_brl"].astype(float)   # NUMERIC chega como Decimal (object)
```

Dicas:

- Converta `valor_brl` para `float` logo depois da consulta; com `Decimal`, gráficos como o boxplot saem vazios.
- Para filtrar vários tipos use `isin`, não `or`: `df[df["tipo"].isin(["compra", "financiamento"])]`.
- Traga os dados uma vez e trabalhe no pandas, em vez de repetir a consulta a cada célula.

### Gravar resultados para o painel

Análises estáveis podem virar tabelas `faturas_ouro.estat_*`, que o Looker Studio lê como as demais:

```python
import pandas_gbq
pandas_gbq.to_gbq(resultado, "faturas_ouro.estat_exemplo", project_id=PROJETO,
                  location="us-central1", if_exists="replace")
```

Essas tabelas só se atualizam quando o caderno é executado. Quando uma análise estiver estável, o caminho é levar o código para um script em `src\` e chamá-lo numa tarefa nova da DAG, depois de `atualizar_ouro`.

### Exportar os resultados em PDF

O `nbconvert` com `webpdf` gera o PDF por um navegador embutido (Chromium), sem precisar do TeX/xelatex. Rode o caderno inteiro e salve-o antes de exportar.

Uma vez só, com o `.venv` ativado, baixe o navegador usado na conversão (ele não é um pacote Python, por isso não está no `requirements.txt`):

```powershell
playwright install chromium
```

Depois, na raiz do projeto:

```powershell
jupyter nbconvert --to webpdf cadernos/estatistica_descritiva.ipynb --no-input
```

- O PDF é salvo ao lado do caderno, em `cadernos/estatistica_descritiva.pdf`.
- `--no-input` esconde as células de código e mantém só os textos, as tabelas e os gráficos. Tire essa opção para incluir o código.
- O PDF leva as **saídas** das células, ou seja, valores e estabelecimentos reais. Ele fica fora do Git pelo `*.pdf` do `.gitignore`; não o publique sem anonimizar.

---

## Painel no Looker Studio

O Looker Studio voltou a se chamar **Data Studio** em 2026; é a mesma ferramenta, gratuita, em <https://datastudio.google.com/> (fora do console do GCP).

1. **Criar → Fonte de dados → BigQuery** → seu projeto → `faturas_ouro` → a tabela → **Conectar**. Confira `mes_fatura` como **Data** e os valores como **Moeda (BRL)**.
2. Cada fonte liga uma tabela; no relatório, use **Adicionar dados** para as outras (`gasto_mensal`, `transacoes`, `gasto_categoria_mes`, `gasto_dia_semana`, `parcelas_futuras`, `estat_*`).
3. Ligue o painel ao **ouro**, não à prata: a prata é externa e relê os Parquet a cada clique.
4. Para um filtro de mês valer para todas as tabelas, use um controle sobre `mes_fatura` (presente em todas) ou uma **combinação de dados (blend)** pela mesma chave.
5. Na fonte `transacoes`, um filtro `tipo ≠ pagamento` no nível do relatório evita contar o pagamento da fatura como gasto.

Layout sugerido, em 4 páginas:

| Página | Pergunta | Conteúdo |
|---|---|---|
| Visão geral | Quanto gastei e como foi contra o mês passado? | cartões com variação (`variacao_pct`, `var_n_compras`, `var_ticket_medio`, `pix_vezes_anterior`), gasto por mês, gasto por categoria |
| Categorias | Para onde vai o dinheiro? | top 10 estabelecimentos, composição % por mês, treemap |
| Hábitos | Quando e como eu gasto? | dia da semana, fim de semana × dia útil, mapa de calor, faixas de valor |
| Compromissos | O que já está contratado? | parcelas futuras, Pix no crédito, maiores lançamentos |

---

## Custos

| Serviço | Uso típico deste projeto | Cota gratuita |
|---|---|---|
| Cloud Storage | poucos MB de PDF e Parquet | 5 GB/mês em `us-central1`, `us-east1` ou `us-west1` |
| BigQuery (armazenamento) | poucos MB | 10 GB/mês |
| BigQuery (consultas) | poucos MB por execução | 1 TiB/mês |
| Airflow | roda no seu computador | — |
| Looker Studio | conector BigQuery | gratuito |

O Cloud Composer (Airflow gerenciado do Google) **não** tem cota gratuita, por isso o Airflow roda local. Se usar o Colab, use o comum (gratuito), não o Colab Enterprise. Vale criar um **alerta de orçamento** baixo (ex.: R$ 5) em *Faturamento → Orçamentos e alertas*.

---

## Publicando no GitHub com segurança

Faturas são dados financeiros pessoais. Antes do primeiro commit:

### `.gitignore` recomendado

```gitignore
# Configuração e credenciais
.env
*.json
!.vscode/*.json

# Dados pessoais
dados/
*.pdf
*.parquet
*.csv
!src/regras_categoria.csv

# Python
.venv/
__pycache__/
*.pyc
.ipynb_checkpoints/

# Airflow
logs/
config/
plugins/

# Sistema
.DS_Store
Thumbs.db
```

### Limpar as saídas dos cadernos

As saídas das células (tabelas, gráficos, `df.head()`) mostram dados reais das faturas. Limpe antes de cada commit:

- No VS Code: **Clear All Outputs** (`…` na barra do caderno) e salve; ou
- Automaticamente, com o [nbstripout](https://github.com/kynan/nbstripout):
  ```powershell
  pip install nbstripout
  nbstripout --install       # dentro do repositório: limpa as saídas em todo commit
  ```

### Checklist

- [ ] `.env` fora do Git; só o `.env.example` com valores fictícios vai para o repositório.
- [ ] Nenhum ID de projeto ou nome de bucket real no código, nos SQL ou no README (eles vêm do `.env`).
- [ ] Nenhum PDF, Parquet ou CSV de dados reais.
- [ ] Cadernos sem saídas.
- [ ] `regras_categoria.csv` sem nomes de pessoas ou lugares que você não queira expor (se precisar, publique um exemplo genérico).
- [ ] Antes de enviar, confira com `git status` e `git diff --cached` o que vai subir.

Se um segredo for enviado por engano, apagar o arquivo num novo commit **não basta**: ele continua no histórico. Revogue a credencial (`gcloud auth application-default revoke`) e gere outra.

---

## Problemas comuns

| Sintoma | Causa e solução |
|---|---|
| `Caller does not have required permission to use project …` no `gcloud` | Foi usado o **nome** do projeto em vez do **ID**. Veja `gcloud projects list` e rode `gcloud auth application-default set-quota-project SEU_PROJECT_ID`. |
| Erro de credencial (`RefreshError`, `invalid_grant`) ao enviar ao bucket | Credencial expirada: `gcloud auth application-default revoke`, depois `login` e `set-quota-project`. Reinicie o Airflow para ele ler a nova. |
| `KeyError: 'GCP_PROJECT'` | `.env` ausente, fora da raiz, ou salvo com BOM pelo PowerShell (use `-Encoding ascii`). |
| `Nome fora do padrão Banco_AAAA-MM-DD.pdf` | Renomeie o PDF para o padrão do anexo original. |
| `calculado X != impresso Y` | A extração não bateu com o resumo da fatura; provavelmente o layout do PDF mudou. Nada é gravado. Rode `python src\extrair_nubank.py fatura.pdf` para investigar. |
| `gcloud storage ls` reclama de `file://…` | Há um espaço depois de `gs://`. Escreva tudo junto. |
| `mkdir` com várias pastas falha no PowerShell | Separe com vírgula: `mkdir a, b, c`. |
| Nada abre em `localhost:8080` | O apiserver ainda está subindo: espere `(healthy)` no `docker compose ps`. Se ficar `Restarting`, aumente a memória do Docker Desktop. |
| `atualizar_ouro` sempre "skipped" | Esperado quando não há fatura nova. Para forçar, dispare com **forcar_ouro**. |
| DAG não aparece | Espere ~1 minuto e veja o aviso de *import errors* no topo da interface. |
| Categoria nova não aparece no painel | Rode `processar_prata.py --reprocessar` e depois o ouro (`forcar_ouro`). |
| Boxplot vazio ou erro de tipo no caderno | Converta `valor_brl` com `.astype(float)`. |
| `UserWarning: BigQuery Storage module not found` no caderno | Só um aviso: os dados vieram pela API REST. Use `.to_dataframe(create_bqstorage_client=False)` para silenciá-lo. |
| Exportar o caderno pelo VS Code falha (`pyzmq`, `xelatex`) | Recuse a instalação que o VS Code sugere e exporte pelo terminal com `jupyter nbconvert --to webpdf …` ([Exportar os resultados em PDF](#exportar-os-resultados-em-pdf)). |
| `webpdf` reclama que não encontrou o Chromium | Rode uma vez `playwright install chromium` com o `.venv` ativado. |
| Tabela externa da prata dá erro de região | Dataset e bucket precisam estar na mesma região (`BQ_LOCATION`). |
