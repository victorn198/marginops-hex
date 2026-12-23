# MarginOps: como conferir cada número

Escolha a pergunta da reunião. Os IDs são os mesmos da tabela de regras do notebook. As definições são estáveis; números dependem do recorte. [Ver quatro conferências com dados da fonte](conferencias-de-negocio.md).

**Resultados:** [Receita bruta](#regra-fin01) · [Receita líquida](#regra-fin02) · [Desconto comercial](#regra-fin03) · [Custo dos produtos vendidos (CPV)](#regra-fin04) · [Lucro bruto](#regra-fin05) · [Margem bruta ponderada](#regra-fin06) · [Pedidos](#regra-fin07) · [Ticket médio do recorte](#regra-fin08) · [Unidades vendidas](#regra-fin09) · [Variação em valor / relativa ao ano anterior](#regra-fin10) · [Variação da margem](#regra-fin11) · [Contribuição de categoria, mercado, canal ou produto](#regra-fin12)

**Motores da receita:** [Efeito volume](#regra-drv01) · [Efeito mix](#regra-drv02) · [Efeito preço](#regra-drv03)

**Clientes:** [Clientes iniciais da coorte](#regra-coo01) · [Atividade por idade da coorte](#regra-coo02) · [Recompra em 365 dias](#regra-coo03) · [Recompra até o corte](#regra-coo04)

**Previsão:** [Receita semanal](#regra-pre01) · [WAPE](#regra-pre02) · [Erro absoluto médio (MAE)](#regra-pre03) · [Projeção de quatro semanas](#regra-pre04)

**Promoção:** [Receita simulada](#regra-sim01) · [CPV simulado](#regra-sim02) · [Lucro bruto simulado e variação](#regra-sim03) · [Margem simulada](#regra-sim04) · [Aumento de volume de equilíbrio](#regra-sim05) · [Folga de volume da hipótese](#regra-sim06)

**Base e filtros:** [Canal e mercado](#regra-dim01) · [Dias de entrega observados](#regra-dim02) · [Integridade, moeda e cobertura](#regra-dim03)


## Resultados

<a id="regra-fin01"></a>
### FIN01: Receita bruta

**Σ(Quantity × UnitPrice)** (USD).

- **Numerador:** Valor a preço de tabela.
- **Denominador:** Não há divisão.
- **Grão:** Item = sales.OrderKey + LineNumber; subtotal no recorte.
- **Filtros:** Ano civil do pedido, país do cliente e categoria do produto. Mesma seleção no ano anterior.
- **Zero, nulos e exclusões:** Soma sem observações = 0 no recibo; valor monetário faltante numa linha invalida o recibo. USD nominal, sem segunda conversão.
- **Origem:** sales; customer.CountryFull; product.CategoryName

<a id="regra-fin02"></a>
### FIN02: Receita líquida

**Σ(Quantity × NetPrice)** (USD).

- **Numerador:** Valor após desconto comercial.
- **Denominador:** Não há divisão.
- **Grão:** Item = sales.OrderKey + LineNumber; subtotal no recorte.
- **Filtros:** Ano civil do pedido, país do cliente e categoria do produto. Mesma seleção no ano anterior.
- **Zero, nulos e exclusões:** Soma sem observações = 0 no recibo; valor monetário faltante numa linha invalida o recibo. USD nominal, sem segunda conversão. Não é receita após tributos ou devoluções estimadas.
- **Origem:** sales; customer.CountryFull; product.CategoryName

<a id="regra-fin03"></a>
### FIN03: Desconto comercial

**Receita bruta − receita líquida** (USD).

- **Numerador:** Abatimento de preço da transação.
- **Denominador:** Não há divisão.
- **Grão:** Item = sales.OrderKey + LineNumber; subtotal no recorte.
- **Filtros:** Ano civil do pedido, país do cliente e categoria do produto. Mesma seleção no ano anterior.
- **Zero, nulos e exclusões:** Soma sem observações = 0 no recibo; valor monetário faltante numa linha invalida o recibo. USD nominal, sem segunda conversão. Não confundir com desconto adicional simulado.
- **Origem:** sales; customer.CountryFull; product.CategoryName

<a id="regra-fin04"></a>
### FIN04: Custo dos produtos vendidos (CPV)

**Σ(Quantity × UnitCost)** (USD).

- **Numerador:** Custo unitário registrado na venda × unidades.
- **Denominador:** Não há divisão.
- **Grão:** Item = sales.OrderKey + LineNumber; subtotal no recorte.
- **Filtros:** Ano civil do pedido, país do cliente e categoria do produto. Mesma seleção no ano anterior.
- **Zero, nulos e exclusões:** Soma sem observações = 0 no recibo; valor monetário faltante numa linha invalida o recibo. USD nominal, sem segunda conversão. Nunca substituir pelo custo atual do cadastro.
- **Origem:** sales; customer.CountryFull; product.CategoryName

<a id="regra-fin05"></a>
### FIN05: Lucro bruto

**Receita líquida − CPV** (USD).

- **Numerador:** Resultado antes de despesas operacionais.
- **Denominador:** Não há divisão.
- **Grão:** Item = sales.OrderKey + LineNumber; subtotal no recorte.
- **Filtros:** Ano civil do pedido, país do cliente e categoria do produto. Mesma seleção no ano anterior.
- **Zero, nulos e exclusões:** Soma sem observações = 0 no recibo; valor monetário faltante numa linha invalida o recibo. USD nominal, sem segunda conversão. Não é lucro líquido, caixa ou EBITDA.
- **Origem:** sales; customer.CountryFull; product.CategoryName

<a id="regra-fin06"></a>
### FIN06: Margem bruta ponderada

**100 × lucro bruto / receita líquida** (%).

- **Numerador:** Lucro bruto total.
- **Denominador:** Receita líquida total.
- **Grão:** Item = sales.OrderKey + LineNumber; subtotal no recorte.
- **Filtros:** Ano civil do pedido, país do cliente e categoria do produto. Mesma seleção no ano anterior.
- **Zero, nulos e exclusões:** Receita zero → indisponível. Nunca fazer média das margens das linhas.
- **Origem:** sales; customer.CountryFull; product.CategoryName

<a id="regra-fin07"></a>
### FIN07: Pedidos

**COUNT(DISTINCT OrderKey)** (pedidos).

- **Numerador:** Chaves únicas no recorte.
- **Denominador:** Não há divisão.
- **Grão:** Item = sales.OrderKey + LineNumber; subtotal no recorte.
- **Filtros:** Ano civil do pedido, país do cliente e categoria do produto. Mesma seleção no ano anterior.
- **Zero, nulos e exclusões:** Sem itens no recorte = 0. Um pedido multicategoria não se soma entre subtotais.
- **Origem:** sales; customer.CountryFull; product.CategoryName

<a id="regra-fin08"></a>
### FIN08: Ticket médio do recorte

**Receita líquida / pedidos distintos** (USD/pedido).

- **Numerador:** Receita dos itens visíveis.
- **Denominador:** Pedidos com ao menos um desses itens.
- **Grão:** Item = sales.OrderKey + LineNumber; subtotal no recorte.
- **Filtros:** Ano civil do pedido, país do cliente e categoria do produto. Mesma seleção no ano anterior.
- **Zero, nulos e exclusões:** Zero pedidos → indisponível. Uma categoria não representa o carrinho inteiro.
- **Origem:** sales; customer.CountryFull; product.CategoryName

<a id="regra-fin09"></a>
### FIN09: Unidades vendidas

**Σ(Quantity)** (unidades).

- **Numerador:** Quantidade transacionada.
- **Denominador:** Não há divisão.
- **Grão:** Item = sales.OrderKey + LineNumber; subtotal no recorte.
- **Filtros:** Ano civil do pedido, país do cliente e categoria do produto. Mesma seleção no ano anterior.
- **Zero, nulos e exclusões:** Recorte vazio = 0; dado obrigatório ausente não representa zero.
- **Origem:** sales; customer.CountryFull; product.CategoryName

<a id="regra-fin10"></a>
### FIN10: Variação em valor / relativa ao ano anterior

**Δ = atual − anterior; Δ% = 100 × Δ / anterior** (USD, unidades ou %).

- **Numerador:** Diferença absoluta, com sinal.
- **Denominador:** Para Δ%, valor anterior.
- **Grão:** Item = sales.OrderKey + LineNumber; subtotal no recorte.
- **Filtros:** Ano civil do pedido, país do cliente e categoria do produto. Mesma seleção no ano anterior.
- **Zero, nulos e exclusões:** Anterior zero → mudança relativa indisponível. Δ absoluto pode existir.
- **Origem:** sales; customer.CountryFull; product.CategoryName

<a id="regra-fin11"></a>
### FIN11: Variação da margem

**(margem_atual − margem_anterior) × 100 p.p. ou × 10.000 p.b.** (p.p. ou p.b.).

- **Numerador:** Diferença entre duas razões de somas.
- **Denominador:** Cada margem tem sua receita como denominador.
- **Grão:** Item = sales.OrderKey + LineNumber; subtotal no recorte.
- **Filtros:** Ano civil do pedido, país do cliente e categoria do produto. Mesma seleção no ano anterior.
- **Zero, nulos e exclusões:** Sem receita de um período → indisponível. Não é a variação relativa em %.
- **Origem:** sales; customer.CountryFull; product.CategoryName

<a id="regra-fin12"></a>
### FIN12: Contribuição de categoria, mercado, canal ou produto

**Lucro bruto atual do grupo − lucro bruto anterior do mesmo grupo** (USD).

- **Numerador:** Mudança absoluta do grupo.
- **Denominador:** Não há divisão.
- **Grão:** Item = sales.OrderKey + LineNumber; subtotal no recorte.
- **Filtros:** Ano civil do pedido, país do cliente e categoria do produto. Mesma seleção no ano anterior.
- **Zero, nulos e exclusões:** Somar apenas grupos da mesma dimensão. Somar mercado e categoria conta a mesma variação duas vezes.
- **Origem:** sales; customer.CountryFull; product.CategoryName

## Motores da receita

<a id="regra-drv01"></a>
### DRV01: Efeito volume

**Média da contribuição marginal de Q nas 6 permutações de R(Q,s,p) = Q × Σ(sᵢpᵢ)** (USD).

- **Numerador:** Q = total de unidades; sᵢ = participação das unidades; pᵢ = preço líquido do SKU.
- **Denominador:** 6 ordens equiprováveis.
- **Grão:** SKU × ano; resultado agregado no recorte.
- **Filtros:** Mesmos dois anos completos, mercado e categoria; união dos produtos dos dois anos.
- **Zero, nulos e exclusões:** Se um produto só existe de um lado, usar seu preço observado do outro lado. Sem unidades em um ano não há ponte. É atribuição aritmética, não causa.
- **Origem:** sales.ProductKey, Quantity, NetPrice; verify_decisions.decompose

<a id="regra-drv02"></a>
### DRV02: Efeito mix

**Média da contribuição marginal da troca do vetor s nas 6 permutações** (USD).

- **Numerador:** sᵢ = unidades do SKU i.
- **Denominador:** Unidades de todos os SKUs do ano para sᵢ; 6 ordens para o efeito.
- **Grão:** SKU × ano; resultado agregado no recorte.
- **Filtros:** Mesmos dois anos completos, mercado e categoria; união dos produtos dos dois anos.
- **Zero, nulos e exclusões:** Se um produto só existe de um lado, usar seu preço observado do outro lado. Sem unidades em um ano não há ponte. É atribuição aritmética, não causa.
- **Origem:** sales.ProductKey, Quantity, NetPrice; verify_decisions.decompose

<a id="regra-drv03"></a>
### DRV03: Efeito preço

**Média da contribuição marginal da troca do vetor p nas 6 permutações** (USD).

- **Numerador:** pᵢ: receita líquida do SKU i.
- **Denominador:** Unidades do SKU i para pᵢ; 6 ordens para o efeito.
- **Grão:** SKU × ano; resultado agregado no recorte.
- **Filtros:** Mesmos dois anos completos, mercado e categoria; união dos produtos dos dois anos.
- **Zero, nulos e exclusões:** Se um produto só existe de um lado, usar seu preço observado do outro lado. Sem unidades em um ano não há ponte. É atribuição aritmética, não causa. A soma dos três efeitos precisa recuperar Δreceita, antes do arredondamento.
- **Origem:** sales.ProductKey, Quantity, NetPrice; verify_decisions.decompose

## Clientes

<a id="regra-coo01"></a>
### COO01: Clientes iniciais da coorte

**Contar CustomerKey por ano da primeira data de compra observada** (registros).

- **Numerador:** Registros com primeira compra no ano.
- **Denominador:** Não há divisão.
- **Grão:** Registro CustomerKey da coorte da primeira compra observada; pedido distinto.
- **Filtros:** Histórico disponível até 31/12 do ano escolhido e país do cliente. Categoria NÃO se aplica.
- **Zero, nulos e exclusões:** Não é pessoa deduplicada entre versões. A coorte 2016 é censurada à esquerda.
- **Origem:** orders.CustomerKey, OrderKey, DT; verify_decisions.cohorts

<a id="regra-coo02"></a>
### COO02: Atividade por idade da coorte

**100 × clientes da coorte com ≥1 pedido no ano da idade k / clientes iniciais** (%).

- **Numerador:** Chaves distintas com pedido naquele ano de idade.
- **Denominador:** Clientes iniciais da mesma coorte.
- **Grão:** Registro CustomerKey da coorte da primeira compra observada; pedido distinto.
- **Filtros:** Histórico disponível até 31/12 do ano escolhido e país do cliente. Categoria NÃO se aplica.
- **Zero, nulos e exclusões:** Idade futura/imatura → indisponível; idade observável sem pedidos → zero. Não é retenção contínua.
- **Origem:** orders.CustomerKey, OrderKey, DT; verify_decisions.cohorts

<a id="regra-coo03"></a>
### COO03: Recompra em 365 dias

**100 × clientes cujo 2º pedido distinto ocorreu até 365 dias depois do 1º / clientes iniciais** (%).

- **Numerador:** Registros com recompra na janela inclusiva.
- **Denominador:** Todos os clientes iniciais da coorte madura.
- **Grão:** Registro CustomerKey da coorte da primeira compra observada; pedido distinto.
- **Filtros:** Histórico disponível até 31/12 do ano escolhido e país do cliente. Categoria NÃO se aplica.
- **Zero, nulos e exclusões:** Só exibir quando o último entrante completou 365 dias. Dois pedidos no mesmo dia contam; duas linhas do mesmo pedido não.
- **Origem:** orders.CustomerKey, OrderKey, DT; verify_decisions.cohorts

<a id="regra-coo04"></a>
### COO04: Recompra até o corte

**100 × clientes com ≥2 pedidos distintos até o corte / clientes iniciais** (%).

- **Numerador:** Registros que já repetiram.
- **Denominador:** Todos os clientes iniciais.
- **Grão:** Registro CustomerKey da coorte da primeira compra observada; pedido distinto.
- **Filtros:** Histórico disponível até 31/12 do ano escolhido e país do cliente. Categoria NÃO se aplica.
- **Zero, nulos e exclusões:** Inclui coortes imaturas; não equivale à taxa de 365 dias. Sem clientes → indisponível.
- **Origem:** orders.CustomerKey, OrderKey, DT; verify_decisions.cohorts

## Previsão

<a id="regra-pre01"></a>
### PRE01: Receita semanal

**Σ(Quantity × NetPrice) por segunda-feira inicial da semana** (USD/semana).

- **Numerador:** Receita dos itens da semana.
- **Denominador:** Não há divisão.
- **Grão:** Semana (segunda a domingo) do recorte; valores em USD.
- **Filtros:** Histórico até o ano de corte, mercado e categoria. Partes de semana nas bordas não entram.
- **Zero, nulos e exclusões:** Descartar semanas parciais nas bordas. Semana interna sem vendas é 0, não ausência de carga comprovada.
- **Origem:** sales.OrderDate, Quantity, NetPrice; verify_decisions.forecast

<a id="regra-pre02"></a>
### PRE02: WAPE

**100 × Σ|real − previsto| / Σreal** (%).

- **Numerador:** Soma dos erros absolutos fora do treino.
- **Denominador:** Receita real total das 24 semanas (6 origens × 4).
- **Grão:** Semana (segunda a domingo) do recorte; valores em USD.
- **Filtros:** Histórico até o ano de corte, mercado e categoria. Partes de semana nas bordas não entram.
- **Zero, nulos e exclusões:** Receita real total zero → indefinido. Não calcular média dos percentuais semanais.
- **Origem:** sales.OrderDate, Quantity, NetPrice; verify_decisions.forecast

<a id="regra-pre03"></a>
### PRE03: Erro absoluto médio (MAE)

**Σ|real − previsto| / n** (USD/semana).

- **Numerador:** Erro absoluto acumulado no mesmo período do WAPE.
- **Denominador:** Número de semanas testadas (24 no bloco completo).
- **Grão:** Semana (segunda a domingo) do recorte; valores em USD.
- **Filtros:** Histórico até o ano de corte, mercado e categoria. Partes de semana nas bordas não entram.
- **Zero, nulos e exclusões:** Sem bloco completo → sem nota comparável. Não é erro percentual.
- **Origem:** sales.OrderDate, Quantity, NetPrice; verify_decisions.forecast

<a id="regra-pre04"></a>
### PRE04: Projeção de quatro semanas

**Escolher menor WAPE do último bloco; prever quatro passos por ridge recursiva ou referência sazonal de 52 semanas** (USD/semana).

- **Numerador:** Projeção não negativa da ridge (α=10) ou receita da semana equivalente anterior.
- **Denominador:** Não há divisão.
- **Grão:** Semana (segunda a domingo) do recorte; valores em USD.
- **Filtros:** Histórico até o ano de corte, mercado e categoria. Partes de semana nas bordas não entram.
- **Zero, nulos e exclusões:** Sem histórico adequado não extrapolar. Seleção e comparação usam o mesmo bloco; não há garantia ou intervalo formal.
- **Origem:** sales.OrderDate, Quantity, NetPrice; verify_decisions.forecast

## Promoção

<a id="regra-sim01"></a>
### SIM01: Receita simulada

**R′ = R × (1−d) × (1+u)** (USD).

- **Numerador:** R = receita líquida histórica.
- **Denominador:** Não há divisão.
- **Grão:** Cenário hipotético agregado no recorte, sem efeito comportamental estimado.
- **Filtros:** Mesmos filtros do histórico; desconto adicional d, inflação i e aumento de unidades u são frações. Mix constante.
- **Zero, nulos e exclusões:** Com zero de vendas, não inferir oportunidade comercial. d é desconto sobre o líquido, não o desconto histórico.
- **Origem:** sales.Quantity, NetPrice, UnitCost; verify_decisions.scenario

<a id="regra-sim02"></a>
### SIM02: CPV simulado

**C′ = C × (1+i) × (1+u)** (USD).

- **Numerador:** C = custo histórico da transação agregado.
- **Denominador:** Não há divisão.
- **Grão:** Cenário hipotético agregado no recorte, sem efeito comportamental estimado.
- **Filtros:** Mesmos filtros do histórico; desconto adicional d, inflação i e aumento de unidades u são frações. Mix constante.
- **Zero, nulos e exclusões:** Sem custo de venda não estimar lucro. Não inclui OPEX.
- **Origem:** sales.Quantity, NetPrice, UnitCost; verify_decisions.scenario

<a id="regra-sim03"></a>
### SIM03: Lucro bruto simulado e variação

**L′ = R′−C′; ΔL = L′−(R−C)** (USD).

- **Numerador:** Lucro bruto da hipótese, comparado à base real.
- **Denominador:** Não há divisão.
- **Grão:** Cenário hipotético agregado no recorte, sem efeito comportamental estimado.
- **Filtros:** Mesmos filtros do histórico; desconto adicional d, inflação i e aumento de unidades u são frações. Mix constante.
- **Zero, nulos e exclusões:** ΔL=0 significa mesmo lucro bruto, não necessariamente mesma margem. A hipótese neutra deve reproduzir a base.
- **Origem:** sales.Quantity, NetPrice, UnitCost; verify_decisions.scenario

<a id="regra-sim04"></a>
### SIM04: Margem simulada

**100 × L′ / R′** (%).

- **Numerador:** Lucro bruto simulado.
- **Denominador:** Receita líquida simulada.
- **Grão:** Cenário hipotético agregado no recorte, sem efeito comportamental estimado.
- **Filtros:** Mesmos filtros do histórico; desconto adicional d, inflação i e aumento de unidades u são frações. Mix constante.
- **Zero, nulos e exclusões:** Receita simulada zero → indisponível.
- **Origem:** sales.Quantity, NetPrice, UnitCost; verify_decisions.scenario

<a id="regra-sim05"></a>
### SIM05: Aumento de volume de equilíbrio

**100 × [(R−C) / (R×(1−d)−C×(1+i)) − 1]** (%).

- **Numerador:** Lucro bruto da base.
- **Denominador:** Contribuição após novo preço e custo no volume original.
- **Grão:** Cenário hipotético agregado no recorte, sem efeito comportamental estimado.
- **Filtros:** Mesmos filtros do histórico; desconto adicional d, inflação i e aumento de unidades u são frações. Mix constante.
- **Zero, nulos e exclusões:** Contribuição ≤0 com lucro-base positivo → nenhum aumento finito preserva o lucro. Base vazia → não avaliar. Não é elasticidade.
- **Origem:** sales.Quantity, NetPrice, UnitCost; verify_decisions.scenario

<a id="regra-sim06"></a>
### SIM06: Folga de volume da hipótese

**100 × (u − aumento_de_equilíbrio)** (p.p.).

- **Numerador:** Volume assumido menos volume de equilíbrio (frações).
- **Denominador:** Não há divisão.
- **Grão:** Cenário hipotético agregado no recorte, sem efeito comportamental estimado.
- **Filtros:** Mesmos filtros do histórico; desconto adicional d, inflação i e aumento de unidades u são frações. Mix constante.
- **Zero, nulos e exclusões:** Indisponível se o equilíbrio não for definido. Negativo = hipótese abaixo do mínimo quando a contribuição é positiva.
- **Origem:** sales.Quantity, NetPrice, UnitCost; verify_decisions.scenario

## Base e filtros

<a id="regra-dim01"></a>
### DIM01: Canal e mercado

**Online se StoreKey = 999999; demais lojas válidas são físicas. Mercado = customer.CountryFull** (categoria / país).

- **Numerador:** Chaves substitutas verificadas.
- **Denominador:** Não há divisão.
- **Grão:** Chave histórica, sem junção por nome ou identidade presumida.
- **Filtros:** Snapshot Contoso sintético eb9985f; fonte 18/05/2016 a 31/12/2025.
- **Zero, nulos e exclusões:** Não classificar chaves órfãs como lojas físicas. País do cliente não é país da loja.
- **Origem:** manifesto; sales, customer, store, product; verify_source e verify_lineage

<a id="regra-dim02"></a>
### DIM02: Dias de entrega observados

**DeliveryDate − OrderDate, em dias corridos** (dias).

- **Numerador:** Datas observadas do pedido.
- **Denominador:** Não há divisão.
- **Grão:** Chave histórica, sem junção por nome ou identidade presumida.
- **Filtros:** Snapshot Contoso sintético eb9985f; fonte 18/05/2016 a 31/12/2025.
- **Zero, nulos e exclusões:** Data faltante não é zero. Sem SLA prometido não chamar de atraso. A mesma duração pode repetir nas linhas do pedido.
- **Origem:** manifesto; sales, customer, store, product; verify_source e verify_lineage

<a id="regra-dim03"></a>
### DIM03: Integridade, moeda e cobertura

**Conferir hashes, PK e FKs; reconciliar sales ↔ orders + orderrows por pedido e linha** (linhas / testes).

- **Numerador:** Linhas/valores dos dois caminhos.
- **Denominador:** Não há divisão.
- **Grão:** Chave histórica, sem junção por nome ou identidade presumida.
- **Filtros:** Snapshot Contoso sintético eb9985f; fonte 18/05/2016 a 31/12/2025.
- **Zero, nulos e exclusões:** Não concatenar as representações. USD do gerador: não reconverter pelo câmbio. Falha de integridade não deve parecer nota verde.
- **Origem:** manifesto; sales, customer, store, product; verify_source e verify_lineage
