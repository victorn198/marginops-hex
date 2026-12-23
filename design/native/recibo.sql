-- SQL / Dataframes. Os três caminhos abaixo vêm da aquisição já validada no notebook.
-- Tudo é parâmetro de valor; nenhum nome de tabela ou coluna é montado pelo usuário.
WITH selecionado AS (
  SELECT s.OrderKey,s.Quantity,s.UnitPrice,s.NetPrice,s.UnitCost
  FROM read_parquet({{ caminho_vendas_conf }}) AS s
  JOIN read_parquet({{ caminho_clientes_conf }}) AS c USING (CustomerKey)
  JOIN read_parquet({{ caminho_produtos_conf }}) AS p USING (ProductKey)
  WHERE year(s.OrderDate) = {{ ano }}
    AND ({{ mercado }} = 'Todos' OR c.CountryFull = {{ mercado }})
    AND ({{ categoria }} = 'Todas' OR p.CategoryName = {{ categoria }})
), fatos AS (
  SELECT count(*) AS linhas, count(DISTINCT OrderKey) AS pedidos,
    count(*) FILTER (WHERE Quantity IS NULL OR OrderKey IS NULL OR UnitPrice IS NULL
                             OR NetPrice IS NULL OR UnitCost IS NULL OR Quantity <= 0
                             OR UnitPrice < 0 OR NetPrice < 0 OR UnitCost < 0 OR NetPrice > UnitPrice) AS linhas_invalidas,
    coalesce(sum(Quantity), 0) AS unidades,
    coalesce(sum(Quantity * UnitPrice), 0) AS receita_bruta,
    coalesce(sum(Quantity * NetPrice), 0) AS receita_liquida,
    coalesce(sum(Quantity * UnitCost), 0) AS cpv
  FROM selecionado
)
SELECT {{ ano }} AS ano, {{ mercado }} AS mercado, {{ categoria }} AS categoria, linhas, pedidos,
  CASE WHEN linhas_invalidas > 0 THEN error('Valores de item inválidos: quantidade, chave, preço, desconto ou custo') ELSE unidades END AS unidades,
  receita_bruta, receita_bruta - receita_liquida AS descontos, receita_liquida, cpv,
  receita_liquida - cpv AS lucro_bruto,
  (receita_liquida - cpv) / nullif(receita_liquida, 0) AS margem_bruta,
  receita_liquida / nullif(pedidos, 0) AS ticket_medio
FROM fatos
