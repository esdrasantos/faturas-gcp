# Roteiro: caderno de estatística descritiva das faturas

Marque cada item trocando `[ ]` por `[x]`. No VS Code, abra a pré-visualização com `Ctrl+Shift+V` para ver as caixinhas.

Variáveis usadas no caderno: `df` (transações da camada ouro), `compras_fin` (só compras e financiamentos), `compras_diarias` (uma linha por dia).

---

## 1. Preparação

- [x] Carregar as transações da camada ouro e conferir tipos, nulos e duplicados: `df.info()`, `df.isna().sum()`, `df.duplicated().sum()`
  - Lembrete: converter `valor_brl` com `.astype(float)` logo depois da consulta.
- [x] Separar estornos e pagamentos das compras: `compras_fin = df[df["tipo"].isin(["compra", "financiamento"])]`
- [x] Criar a tabela diária (`n_compras`, `total_gasto`), incluindo os dias sem compra como zero
  - `pd.to_datetime(...).dt.normalize()` para zerar o horário
  - `groupby("data_compra").agg(n_compras=("valor_brl", "count"), total_gasto=("valor_brl", "sum"))`
  - `reindex(pd.date_range(inicio, fim, freq="D"), fill_value=0)` para incluir os dias vazios
  - Atalho: `compras_fin.set_index("data_compra").resample("D")["valor_brl"].agg(["count", "sum"])`

## 2. Tendência central e dispersão (valor por compra)

- [x] Média, mediana e moda: `compras_fin["valor_brl"].describe()`, `.median()`, `.mode()`
- [x] Desvio-padrão, variância, amplitude e coeficiente de variação (`std / mean`)
- [x] Quartis e IQR: `.quantile([.25, .5, .75])`
- [x] Comparar média com mediana. Se a média for bem maior, há cauda à direita

## 3. Forma da distribuição

- [x] Assimetria e curtose: `.skew()`, `.kurt()`
- [x] Gráfico: histograma com KDE (`sns.histplot(compras_fin, x="valor_brl", kde=True)`)
- [x] Mesmo gráfico em escala log (`log_scale=True`, ou `np.logspace` + `plt.xscale("log")`), que costuma deixar o gasto quase simétrico
- [x] Gráfico: ECDF (`sns.ecdfplot`), para ler direto "X% das compras custam até R$ Y"

## 4. Outliers

- [x] Gráfico: boxplot (`compras_fin.boxplot(column="valor_brl", vert=False)` ou `sns.boxplot`)
- [x] Regra do IQR: abaixo de Q1 − 1,5·IQR ou acima de Q3 + 1,5·IQR
- [x] Listar os outliers e ver se são compras reais (parceladas, viagens, matrícula) ou erros
- [x] Recalcular média e desvio sem eles e comparar

## 5. Por categoria

- [x] Tabela: `compras_fin.groupby("categoria")["valor_brl"].agg(["count", "sum", "mean", "median", "std"])`
- [x] Gráfico: barras horizontais do total por categoria, ordenadas
- [x] Gráfico: boxplot ou violino do valor por categoria (`by="categoria"`, `sns.catplot(kind="violin", col="categoria", sharey=False)`)
- [x] Participação % de cada categoria no **valor total** (o `value_counts(normalize=True)` mede a % da quantidade, não do valor). Pode virar um Pareto: poucas categorias somam 80%?

## 6. Por estabelecimento

- [x] Top 10 por total e top 10 por frequência (`value_counts().head(10)`)
- [x] Concentração: quanto % do gasto vem dos 10 maiores

## 7. No tempo

- [x] Gasto mensal: total, média e mediana por mês. Gráfico: linha
- [x] Média móvel de 7 dias no gasto diário (`compras_diarias["total_gasto"].rolling(7).mean()`)
- [x] Gasto diário geral: média e mediana do `total_gasto` (com os dias zerados) e boxplot com as duas linhas (`ax.axhline`), como referência para o dia da semana
- [x] Dia da semana: boxplot do gasto diário por dia
- [x] Gráfico: heatmap mês × dia da semana (`pivot_table` + `sns.heatmap`)

## 8. Relação entre variáveis

- [x] Correlação entre `n_compras` e `total_gasto` (Pearson e Spearman, já que os dados são assimétricos): `compras_diarias[["n_compras", "total_gasto"]].corr(method="spearman")`
- [x] Gráfico: dispersão com linha de regressão (`sns.scatterplot` + `sns.regplot(scatter=False)`), só nos dias com `n_compras > 0`