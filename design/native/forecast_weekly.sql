-- Hex / Dataframes: o histórico usa os filtros de mercado e categoria, não apenas vendas dentro do ano.
WITH recorte AS (
 SELECT CAST(s.OrderDate AS DATE) AS dia, s.Quantity, s.NetPrice
 FROM read_parquet({{ caminho_vendas_conf }}) s
 JOIN read_parquet({{ caminho_clientes_conf }}) c USING (CustomerKey)
 JOIN read_parquet({{ caminho_produtos_conf }}) p USING (ProductKey)
 WHERE s.OrderDate < make_date(CAST({{ ano }} AS INTEGER)+1,1,1)
   AND ({{ mercado }}='Todos' OR c.CountryFull={{ mercado }})
   AND ({{ categoria }}='Todas' OR p.CategoryName={{ categoria }})
), extremos AS (SELECT min(dia) AS ini,max(dia) AS fim FROM recorte),
calendario AS (
 SELECT semana::DATE AS semana FROM extremos,
 LATERAL generate_series(date_trunc('week',ini),date_trunc('week',fim),INTERVAL '1 week') t(semana)
 WHERE semana>=ini AND semana+INTERVAL '6 days'<=fim
), semanal AS (
 SELECT date_trunc('week',dia)::DATE AS semana,sum(Quantity*NetPrice) AS receita
 FROM recorte GROUP BY 1
)
SELECT c.semana,coalesce(s.receita,0) AS receita FROM calendario c
LEFT JOIN semanal s USING (semana) ORDER BY c.semana
