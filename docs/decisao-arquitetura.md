# Decisão: manter o Hex como produto e verificar o snapshot fora dele

A entrega é um simulador de margem para decidir se o ganho de volume compensa o desconto e o aumento do custo unitário. O público precisa explorar as hipóteses; quem revisa os números precisa conseguir conferir a mesma decisão sem conta no Hex. São dois usos, não duas implementações da interface.

## Divisão de responsabilidades

- **Hex** continua responsável pelas seis abas, pelos filtros e pela execução interativa. Os trechos de apresentação no Git não são um backup importável do notebook. A [leitura da decisão](business-case-study.md) oferece a alternativa imediata se o Hex estiver lento ou indisponível.
- **Parquet + DuckDB SQL** formam a verificação local do snapshot de oito tabelas, 58.217.440 bytes de Parquet e 2.349.091 itens de pedido. Valide a identidade das linhas antes de somar. A primeira versão conferia os totais anuais e uma amostra; trocar os clientes de duas linhas pode manter ambos os totais e ainda distorcer as coortes. O [verificador de linhagem](../tools/verify_lineage.py) compara a tabela de vendas com cabeçalho e itens em toda a série.
- **pandas + NumPy** permanecem para o vetor semanal e a regressão de referência. Não há razão para materializar todas as linhas de venda em Python para calcular dois totais anuais. Os [critérios de decisão](decision-verification.md) registram a janela de seleção e onde o modelo vencedor muda.

## O que medimos

Em uma execução local no snapshot versionado, com DuckDB 2.0.1, um thread, uma rodada de aquecimento e sete rodadas cronometradas, duas abordagens calcularam receita e custo de 2024 e 2025. Filtro: `OrderDate >= '2024-01-01' AND OrderDate < '2026-01-01'`; receita = soma de `Quantity × NetPrice`, custo = soma de `Quantity × UnitCost`. Em SQL, agrupar por ano e transferir duas linhas levou **88,5 ms** (mediana). Transferir as 781.701 linhas filtradas e fazer o agrupamento em pandas levou **119,1 ms** e o dataframe projetado ocupou **18,8 MB**, sem contar temporários. Os resultados coincidiram ao centavo. Este recorte não mede a latência do Hex nem prevê desempenho de outros conjuntos.

A regeneração do candidato com o escritor Parquet 2.0.1 não gera os mesmos bytes que os arquivos publicados. As oito tabelas tiveram zero diferenças de conteúdo na comparação multiconjunto (`EXCEPT ALL` nos dois sentidos), com os mesmos tipos e contagens: aceite semântico do candidato, não permissão para substituir o snapshot usado pelo app.

## Alternativas e gatilhos para rever

| Alternativa | Decisão agora | Evidência que mudaria a escolha |
|---|---|---|
| Recriar a interface em Streamlit ou React | Não duplicar filtros, tradução de métricas e publicação; o Git não contém o notebook completo. | Necessidade demonstrada de operar fora do Hex. Antes de substituí-lo, reproduzir em protótipo os filtros e o mesmo resultado de decisão, e comparar tempo de uso e manutenção. |
| Mover as consultas para PostgreSQL ou um warehouse remoto | Não há carga compartilhada, estado transacional nem necessidade de serviço online para conferir este snapshot. | Múltiplos consumidores concorrentes, atualização incremental ou volume que exceda o orçamento local medido. Medir antes, com a mesma precisão monetária. |
| Migrar todos os cálculos para pandas, Polars ou R | Não trocar de linguagem para uma projeção e dois agregados que já retornam duas linhas. | Uma nova operação que o SQL não expresse bem, ou ganho material medido no caminho inteiro, sem divergência nas coortes, nas previsões e nos cenários. |

Se o objetivo passar a ser **restaurar o aplicativo**, o próximo teste é outro: obter uma exportação nativa do proprietário, revisar conexões e saídas e importá-la num projeto Hex separado. Só o round-trip exercitado com filtros e **Run** permite dizer que existe um backup restaurável.
