-- SQL Dataframes: indicador descritivo, não estimativa de ganho futuro.
-- Um recorte por vez: nunca somar categorias, canais e mercados entre si.
SELECT item AS segmento, delta_lucro_bruto AS variacao_lucro_usd,
       delta_receita AS variacao_receita_usd, delta_margem_pb AS variacao_margem_pb,
       CASE WHEN delta_lucro_bruto < 0 THEN 'Perda'
            WHEN delta_lucro_bruto > 0 THEN 'Ganho'
            ELSE 'Estável' END AS leitura
FROM contribuicoes
WHERE dimensao = {{ lente_prioridade }} AND delta_lucro_bruto IS NOT NULL
ORDER BY abs(delta_lucro_bruto) DESC, item ASC
LIMIT 8
