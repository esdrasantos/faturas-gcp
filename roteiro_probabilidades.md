# Roteiro: caderno de probabilidades das faturas

Marque cada item trocando `[ ]` por `[x]`. No VS Code, abra a pré-visualização com `Ctrl+Shift+V` para ver as caixinhas.

A ideia do caderno: para cada pergunta, calcular a **probabilidade empírica** (frequência nos dados) e, quando fizer sentido, comparar com a de um **modelo teórico** (Binomial, Poisson, log-normal...). Se as duas concordam, o modelo serve para prever; se divergem, vale investigar por quê.

Como o repositório é público, os limites usados nas perguntas (ex.: "compra acima de X") saem dos próprios dados, por quantis, em vez de valores fixos no texto.

Variáveis usadas no caderno: `compras_fin` (do caderno anterior), `compras_unicas` (uma linha por compra), `compras_diarias` (uma linha por dia), `semanas` (uma linha por semana completa).

---

## 1. Preparação

- [x] Carregar as transações da camada ouro e montar `compras_fin` como no caderno descritivo (`tipo` em `compra` e `financiamento`, `valor_brl` em float)
- [x] Criar `compras_unicas`: só a 1ª parcela de cada compra parcelada, com o valor cheio da compra
  - Motivo: cada parcela vem com a data do lançamento e contaria como uma compra nova, inflando as contagens por dia e por categoria
  - `compras_unicas = compras_fin[compras_fin["parcela_atual"].fillna(1).eq(1)].copy()`
  - `compras_unicas["valor_compra"] = compras_unicas["valor_brl"] * compras_unicas["total_parcelas"].fillna(1).astype(float)`
- [x] Coluna `fim_de_semana` em `compras_unicas` (a ouro já traz; senão `data_compra.dt.dayofweek >= 5`, porque no pandas sábado = 5 e domingo = 6)
- [x] Recriar `compras_diarias` a partir de `compras_unicas`, com os dias sem compra como zero, e a coluna `teve_compra = n_compras > 0`
- [x] Criar `semanas`: dias com compra em cada semana, **só semanas completas**
  - `semanas = compras_diarias.resample("W-SUN").agg(dias=("n_compras", "size"), dias_com_compra=("teve_compra", "sum"))`
  - `semanas = semanas[semanas["dias"] == 7]`
  - O `resample` já separa as semanas por ano, sem o problema do `isocalendar().week` misturar semanas de anos diferentes
- [x] Uma função de apoio para imprimir probabilidades em %: `def pct(p): return f"{p:.2%}"` (o `:.2%` já multiplica por 100)

## 2. Probabilidade empírica (frequência relativa)

- [x] P(categoria) de cada categoria: `compras_unicas["categoria"].value_counts(normalize=True)`
- [x] P(compra no fim de semana): `compras_unicas["fim_de_semana"].mean()` (a média de uma coluna True/False é a proporção de True)
- [x] P(valor > limite), com o limite no percentil 90: `limite = compras_unicas["valor_compra"].quantile(0.9)` e `(compras_unicas["valor_compra"] > limite).mean()`
- [x] Complemento: P(não A) = 1 − P(A), aplicado aos dois itens de cima: P(dia útil) = 1 − P(fim de semana) e P(valor ≤ limite) = 1 − P(valor > limite). Conferir com a contagem direta (`(~compras_unicas["fim_de_semana"]).mean()` e `(compras_unicas["valor_compra"] <= limite).mean()`)
- [x] P(um dia qualquer ter compra): `compras_diarias["teve_compra"].mean()`

## 3. Probabilidade conjunta, união e condicional

- [ ] Tabela conjunta categoria × fim de semana: `pd.crosstab(compras_unicas["categoria"], compras_unicas["fim_de_semana"], normalize="all", margins=True)`
  - As margens (`All`) são as probabilidades de cada evento sozinho
- [ ] P(A e B), por exemplo P(Delivery e fim de semana), lida direto da tabela
- [ ] Regra da soma: P(A ou B) = P(A) + P(B) − P(A e B). Conferir com `((cond_a) | (cond_b)).mean()`
- [ ] Condicional: P(fim de semana | categoria) com `normalize="index"`, e P(categoria | fim de semana) com `normalize="columns"`. Reparar que as duas são diferentes
- [ ] Independência: comparar P(A e B) com P(A) × P(B)
  - Se forem iguais, os eventos são independentes. A razão `P(A e B) / (P(A) × P(B))` (lift) acima de 1 indica que um evento puxa o outro
  - Lembrete da revisão anterior: P(A) × P(B) só serve como fórmula da conjunta quando os eventos são independentes

## 4. Teorema de Bayes

- [ ] Calcular P(fim de semana | Delivery) pela fórmula: P(Delivery | fim de semana) × P(fim de semana) / P(Delivery)
- [ ] Conferir com o valor da tabela condicional da etapa 3 (devem bater)
- [ ] Repetir para outra pergunta, por exemplo P(categoria | compra acima do limite): que categoria é mais provável, sabendo que a compra foi grande?

## 5. Variável aleatória discreta

- [ ] X = número de compras num dia. Distribuição de probabilidade empírica: `compras_diarias["n_compras"].value_counts(normalize=True).sort_index()`
- [ ] Gráfico: barras da distribuição (`plt.bar`)
- [ ] Esperança E[X] = Σ x·P(x) e variância Var[X] = Σ (x − E[X])²·P(x). Conferir com `.mean()` e `.var(ddof=0)`
- [ ] Função de distribuição acumulada: P(X ≤ k) com `.cumsum()`

## 6. Bernoulli e Binomial

- [ ] Bernoulli: "o dia teve compra?" com p = `compras_diarias["teve_compra"].mean()`. Média p e variância p(1 − p)
- [ ] Binomial: Y = dias com compra numa semana. Se os dias fossem independentes, Y ~ Binomial(n=7, p)
- [ ] Tabela comparando a distribuição empírica com a teórica:
  - `k = np.arange(8)`
  - `empirica = semanas["dias_com_compra"].value_counts(normalize=True).reindex(k, fill_value=0)`
  - `teorica = stats.binom.pmf(k, 7, p)`
- [ ] Gráfico: barras lado a lado (empírica × Binomial)
- [ ] Perguntas: P(Y ≥ 5) e P(Y = 7) pelo modelo (`stats.binom.sf(4, 7, p)`, `stats.binom.pmf(7, 7, p)`) e pelos dados
- [ ] Repetir para uma categoria: p = P(dia com compra de Transporte), Y = dias com Transporte na semana
- [ ] Se o modelo errar muito: os dias da semana não têm o mesmo p (etapa 7 do caderno descritivo), e isso quebra a suposição de p constante

## 7. Geométrica

- [ ] Intervalo em dias entre dois dias com compra:
  - `datas = compras_diarias.index[compras_diarias["teve_compra"]]`
  - `intervalos = datas.to_series().diff().dt.days.dropna().astype(int)`
- [ ] Comparar `intervalos.value_counts(normalize=True).sort_index()` com `stats.geom.pmf(k, p)`. No scipy a geométrica começa em 1: intervalo de 1 dia = compra no dia seguinte
- [ ] Pergunta: P(passar 3 dias ou mais sem nenhuma compra) pelos dados e pelo modelo
- [ ] Repetir para uma categoria com compras mais espaçadas (ex.: Saúde e Farmácia)

## 8. Poisson

- [ ] Modelo: N = número de compras por dia ~ Poisson(λ), com `lam = compras_diarias["n_compras"].mean()`
- [ ] Tabela e gráfico: distribuição empírica de N × `stats.poisson.pmf(k, lam)`
- [ ] Índice de dispersão: `var / média`. Na Poisson ele é 1
  - Bem acima de 1 (superdispersão): dias de muitas compras são mais comuns do que a Poisson prevê. Testar a Binomial Negativa: `p_nb = média / var`, `n_nb = média * p_nb / (1 − p_nb)` e `stats.nbinom.pmf(k, n_nb, p_nb)`
- [ ] Perguntas: P(N = 0) e P(N ≥ 5) pelos dados e pelo modelo
- [ ] Poisson em outra escala: compras por semana (λ × 7) ou de uma categoria por mês

## 9. Distribuições contínuas: valor da compra

- [ ] Ajustar a log-normal (o caderno descritivo mostrou o log quase simétrico): `s, loc, escala = stats.lognorm.fit(v, floc=0)`, com `v = compras_unicas["valor_compra"]`
  - Parâmetros em linguagem comum: `mu = np.log(escala)` e `sigma = s` são a média e o desvio do log dos valores
- [ ] Gráfico: histograma em escala log com a densidade ajustada por cima
- [ ] Gráfico: QQ-plot do log dos valores contra a Normal: `stats.probplot(np.log(v), dist="norm", plot=ax)`. Pontos na reta = log-normal boa
- [ ] Comparar com a Gamma (`stats.gamma.fit(v, floc=0)`) pelo AIC: `2·k − 2·Σ logpdf`, com k = 2 parâmetros. Menor AIC = melhor ajuste
- [ ] Probabilidade de cauda: P(valor > limite) pelo modelo (`stats.lognorm.sf(limite, s, 0, escala)`) e pelos dados (etapa 2). Fazer para os percentis 90, 95 e 99
- [ ] Probabilidade de faixa: P(a < valor ≤ b) = `cdf(b) − cdf(a)`, para as faixas de valor do caderno anterior
- [ ] Quantil pelo modelo: "90% das compras custam até R$ X" (`stats.lognorm.ppf(0.9, s, 0, escala)`) contra `v.quantile(0.9)`

## 10. Total do mês (Normal)

- [ ] Gasto por mês de compra: `compras_unicas.set_index("data_compra").resample("MS")["valor_compra"].sum()`, descartando o primeiro e o último mês se estiverem incompletos
- [ ] Ajustar a Normal (média e desvio dos totais) e calcular P(mês > limite), com o limite na média + 1 desvio, ou num valor de orçamento que você escolher sem expor no texto
- [ ] Comparar com a frequência: quantos meses passaram do limite
- [ ] Ressalva: com cerca de 14 meses, a Normal é um chute razoável, mas a incerteza é grande. Medir essa incerteza fica para o caderno de intervalos de confiança

## 11. Simulação de Monte Carlo do gasto mensal

- [ ] Juntar os modelos: em cada mês simulado, o número de compras vem da Poisson (λ × 30, ou a Binomial Negativa se houve superdispersão) e o valor de cada compra vem da log-normal
  - `n = rng.poisson(lam * 30, size=10_000)`
  - `totais = np.array([rng.lognormal(np.log(escala), s, size=k).sum() for k in n])`
- [ ] Gráfico: histograma dos `totais` simulados com os totais reais por mês marcados (`ax.axvline` ou `ax.scatter`)
- [ ] Perguntas: P(mês > limite) pela simulação (`(totais > limite).mean()`) e faixa de 90% do gasto de um mês (`np.percentile(totais, [5, 95])`)
- [ ] Comparar com a Normal da etapa 10 e com a frequência real. Se a simulação ficar estreita demais, a suposição de compras independentes não vale (meses de viagem ou de compras grandes)

## 12. Tabela para o BI (opcional)

- [ ] Juntar as perguntas num DataFrame com `pergunta`, `prob_empirica`, `prob_modelo`, `modelo`, `n`
- [ ] Gravar em `faturas_ouro.estat_probabilidades` com `to_gbq(..., if_exists="replace")`, como no caderno anterior

## 13. Fechamento

- [ ] Sem conclusões fixas em texto, como no caderno descritivo. Os prints e as tabelas já mostram os números de quem rodar o caderno

## Para depois (ideias que surgirem no caminho)

---

**Ordem dos cadernos:** descritiva → probabilidades (este) → amostragem e Teorema Central do Limite → intervalos de confiança (Wilson, t, bootstrap) → testes de hipótese → correlação e regressão.
