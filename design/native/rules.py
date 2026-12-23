"""Célula Python do Hex. Uma única fonte para a consulta no app e o guia do Git."""
import pandas as pd

# Campos comuns são materializados em cada regra para que a linha seja autônoma.
_familias = {
    'FIN': ('Resultados', 'Ano civil do pedido, país do cliente e categoria do produto. Mesma seleção no ano anterior.', 'Item = sales.OrderKey + LineNumber; subtotal no recorte.', 'sales; customer.CountryFull; product.CategoryName'),
    'DRV': ('Motores da receita', 'Mesmos dois anos completos, mercado e categoria; união dos produtos dos dois anos.', 'SKU × ano; resultado agregado no recorte.', 'sales.ProductKey, Quantity, NetPrice; verify_decisions.decompose'),
    'COO': ('Clientes', 'Histórico disponível até 31/12 do ano escolhido e país do cliente. Categoria NÃO se aplica.', 'Registro CustomerKey da coorte da primeira compra observada; pedido distinto.', 'orders.CustomerKey, OrderKey, DT; verify_decisions.cohorts'),
    'PRE': ('Previsão', 'Histórico até o ano de corte, mercado e categoria. Partes de semana nas bordas não entram.', 'Semana (segunda a domingo) do recorte; valores em USD.', 'sales.OrderDate, Quantity, NetPrice; verify_decisions.forecast'),
    'SIM': ('Promoção', 'Mesmos filtros do histórico; desconto adicional d, inflação i e aumento de unidades u são frações. Mix constante.', 'Cenário hipotético agregado no recorte, sem efeito comportamental estimado.', 'sales.Quantity, NetPrice, UnitCost; verify_decisions.scenario'),
    'DIM': ('Base e filtros', 'Snapshot Contoso sintético eb9985f; fonte 18/05/2016 a 31/12/2025.', 'Chave histórica, sem junção por nome ou identidade presumida.', 'manifesto; sales, customer, store, product; verify_source e verify_lineage'),
}
_itens = []
def _regra(id_, nome, unidade, formula, numerador, denominador, limite):
    grupo, filtro, grao, origem = _familias[id_[:3]]
    _itens.append(dict(ID=id_, Grupo=grupo, Indicador=nome, Unidade=unidade,
                       Fórmula=formula, Numerador=numerador, Denominador=denominador,
                       Grão=grao, Filtros=filtro, **{'Zero, nulos e exclusões':limite}, Origem=origem))

_soma='Soma sem observações = 0 no recibo; valor monetário faltante numa linha invalida o recibo. USD nominal, sem segunda conversão.'
_sem='Não há divisão.'
_regra('FIN01','Receita bruta','USD','Σ(Quantity × UnitPrice)','Valor a preço de tabela.',_sem,_soma)
_regra('FIN02','Receita líquida','USD','Σ(Quantity × NetPrice)','Valor após desconto comercial.',_sem,_soma+' Não é receita após tributos ou devoluções estimadas.')
_regra('FIN03','Desconto comercial','USD','Receita bruta − receita líquida','Abatimento de preço da transação.',_sem,_soma+' Não confundir com desconto adicional simulado.')
_regra('FIN04','Custo dos produtos vendidos (CPV)','USD','Σ(Quantity × UnitCost)','Custo unitário registrado na venda × unidades.',_sem,_soma+' Nunca substituir pelo custo atual do cadastro.')
_regra('FIN05','Lucro bruto','USD','Receita líquida − CPV','Resultado antes de despesas operacionais.',_sem,_soma+' Não é lucro líquido, caixa ou EBITDA.')
_regra('FIN06','Margem bruta ponderada','%','100 × lucro bruto / receita líquida','Lucro bruto total.','Receita líquida total.','Receita zero → indisponível. Nunca fazer média das margens das linhas.')
_regra('FIN07','Pedidos','pedidos','COUNT(DISTINCT OrderKey)','Chaves únicas no recorte.',_sem,'Sem itens no recorte = 0. Um pedido multicategoria não se soma entre subtotais.')
_regra('FIN08','Ticket médio do recorte','USD/pedido','Receita líquida / pedidos distintos','Receita dos itens visíveis.','Pedidos com ao menos um desses itens.','Zero pedidos → indisponível. Uma categoria não representa o carrinho inteiro.')
_regra('FIN09','Unidades vendidas','unidades','Σ(Quantity)','Quantidade transacionada.',_sem,'Recorte vazio = 0; dado obrigatório ausente não representa zero.')
_regra('FIN10','Variação em valor / relativa ao ano anterior','USD, unidades ou %','Δ = atual − anterior; Δ% = 100 × Δ / anterior','Diferença absoluta, com sinal.','Para Δ%, valor anterior.','Anterior zero → mudança relativa indisponível. Δ absoluto pode existir.')
_regra('FIN11','Variação da margem','p.p. ou p.b.','(margem_atual − margem_anterior) × 100 p.p. ou × 10.000 p.b.','Diferença entre duas razões de somas.','Cada margem tem sua receita como denominador.','Sem receita de um período → indisponível. Não é a variação relativa em %.')
_regra('FIN12','Contribuição de categoria, mercado, canal ou produto','USD','Lucro bruto atual do grupo − lucro bruto anterior do mesmo grupo','Mudança absoluta do grupo.',_sem,'Somar apenas grupos da mesma dimensão. Somar mercado e categoria conta a mesma variação duas vezes.')
_shap='Se um produto só existe de um lado, usar seu preço observado do outro lado. Sem unidades em um ano não há ponte. É atribuição aritmética, não causa.'
_regra('DRV01','Efeito volume','USD','Média da contribuição marginal de Q nas 6 permutações de R(Q,s,p) = Q × Σ(sᵢpᵢ)','Q = total de unidades; sᵢ = participação das unidades; pᵢ = preço líquido do SKU.','6 ordens equiprováveis.',_shap)
_regra('DRV02','Efeito mix','USD','Média da contribuição marginal da troca do vetor s nas 6 permutações','sᵢ = unidades do SKU i.','Unidades de todos os SKUs do ano para sᵢ; 6 ordens para o efeito.',_shap)
_regra('DRV03','Efeito preço','USD','Média da contribuição marginal da troca do vetor p nas 6 permutações','pᵢ: receita líquida do SKU i.','Unidades do SKU i para pᵢ; 6 ordens para o efeito.',_shap+' A soma dos três efeitos precisa recuperar Δreceita, antes do arredondamento.')
_regra('COO01','Clientes iniciais da coorte','registros','Contar CustomerKey por ano da primeira data de compra observada','Registros com primeira compra no ano.',_sem,'Não é pessoa deduplicada entre versões. A coorte 2016 é censurada à esquerda.')
_regra('COO02','Atividade por idade da coorte','%','100 × clientes da coorte com ≥1 pedido no ano da idade k / clientes iniciais','Chaves distintas com pedido naquele ano de idade.','Clientes iniciais da mesma coorte.','Idade futura/imatura → indisponível; idade observável sem pedidos → zero. Não é retenção contínua.')
_regra('COO03','Recompra em 365 dias','%','100 × clientes cujo 2º pedido distinto ocorreu até 365 dias depois do 1º / clientes iniciais','Registros com recompra na janela inclusiva.','Todos os clientes iniciais da coorte madura.','Só exibir quando o último entrante completou 365 dias. Dois pedidos no mesmo dia contam; duas linhas do mesmo pedido não.')
_regra('COO04','Recompra até o corte','%','100 × clientes com ≥2 pedidos distintos até o corte / clientes iniciais','Registros que já repetiram.','Todos os clientes iniciais.','Inclui coortes imaturas; não equivale à taxa de 365 dias. Sem clientes → indisponível.')
_regra('PRE01','Receita semanal','USD/semana','Σ(Quantity × NetPrice) por segunda-feira inicial da semana','Receita dos itens da semana.',_sem,'Descartar semanas parciais nas bordas. Semana interna sem vendas é 0, não ausência de carga comprovada.')
_regra('PRE02','WAPE','%','100 × Σ|real − previsto| / Σreal','Soma dos erros absolutos fora do treino.','Receita real total das 24 semanas (6 origens × 4).','Receita real total zero → indefinido. Não calcular média dos percentuais semanais.')
_regra('PRE03','Erro absoluto médio (MAE)','USD/semana','Σ|real − previsto| / n','Erro absoluto acumulado no mesmo período do WAPE.','Número de semanas testadas (24 no bloco completo).','Sem bloco completo → sem nota comparável. Não é erro percentual.')
_regra('PRE04','Projeção de quatro semanas','USD/semana','Escolher menor WAPE do último bloco; prever quatro passos por ridge recursiva ou referência sazonal de 52 semanas','Projeção não negativa da ridge (α=10) ou receita da semana equivalente anterior.',_sem,'Sem histórico adequado não extrapolar. Seleção e comparação usam o mesmo bloco; não há garantia ou intervalo formal.')
_regra('SIM01','Receita simulada','USD','R′ = R × (1−d) × (1+u)','R = receita líquida histórica.',_sem,'Com zero de vendas, não inferir oportunidade comercial. d é desconto sobre o líquido, não o desconto histórico.')
_regra('SIM02','CPV simulado','USD','C′ = C × (1+i) × (1+u)','C = custo histórico da transação agregado.',_sem,'Sem custo de venda não estimar lucro. Não inclui OPEX.')
_regra('SIM03','Lucro bruto simulado e variação','USD','L′ = R′−C′; ΔL = L′−(R−C)','Lucro bruto da hipótese, comparado à base real.',_sem,'ΔL=0 significa mesmo lucro bruto, não necessariamente mesma margem. A hipótese neutra deve reproduzir a base.')
_regra('SIM04','Margem simulada','%','100 × L′ / R′','Lucro bruto simulado.','Receita líquida simulada.','Receita simulada zero → indisponível.')
_regra('SIM05','Aumento de volume de equilíbrio','%','100 × [(R−C) / (R×(1−d)−C×(1+i)) − 1]','Lucro bruto da base.','Contribuição após novo preço e custo no volume original.','Contribuição ≤0 com lucro-base positivo → nenhum aumento finito preserva o lucro. Base vazia → não avaliar. Não é elasticidade.')
_regra('SIM06','Folga de volume da hipótese','p.p.','100 × (u − aumento_de_equilíbrio)','Volume assumido menos volume de equilíbrio (frações).',_sem,'Indisponível se o equilíbrio não for definido. Negativo = hipótese abaixo do mínimo quando a contribuição é positiva.')
_regra('DIM01','Canal e mercado','categoria / país','Online se StoreKey = 999999; demais lojas válidas são físicas. Mercado = customer.CountryFull','Chaves substitutas verificadas.',_sem,'Não classificar chaves órfãs como lojas físicas. País do cliente não é país da loja.')
_regra('DIM02','Dias de entrega observados','dias','DeliveryDate − OrderDate, em dias corridos','Datas observadas do pedido.',_sem,'Data faltante não é zero. Sem SLA prometido não chamar de atraso. A mesma duração pode repetir nas linhas do pedido.')
_regra('DIM03','Integridade, moeda e cobertura','linhas / testes','Conferir hashes, PK e FKs; reconciliar sales ↔ orders + orderrows por pedido e linha','Linhas/valores dos dois caminhos.',_sem,'Não concatenar as representações. USD do gerador: não reconverter pelo câmbio. Falha de integridade não deve parecer nota verde.')

regras_marginops = pd.DataFrame(_itens)
grupos_regra = ['Todas'] + list(regras_marginops.Grupo.unique())
