# Posso confiar neste número?

**Histórico** é o que consta nas linhas de vendas sintéticas. **Cenário** responde “e se?”: o +15% de volume é algo que *você supõe*, não algo observado. **Previsão** estima uma semana ainda não observada; podemos medir seus erros em semanas passadas, não prometê-la. Um resultado certo em uma dessas colunas não comprova as outras.

## O que efetivamente encontramos

As duas capturas históricas do Hex foram preservadas. Compare a tabela numérica, não apenas o texto do gráfico:

| Corte · todos os mercados/categorias | WAPE ridge no Hex histórico | WAPE refeito | MAE Hex histórico | MAE refeito |
|---|---:|---:|---:|---:|
| 2024 | 24,5703% | 19,1808% | US$ 1.449.167,71 | US$ 1.131.291,19 |
| 2025 | 8,6267% | 8,6830% | US$ 513.433,65 | US$ 516.785,45 |

Isso **não é arredondamento**. A origem exata do desvio no código legado não pôde ser identificada sem o notebook integral. A sazonal de 52 semanas fecha em ambos: WAPE de 42,1914% em 2024 e 4,4446% em 2025; continua perdendo em 2024 e vencendo em 2025. Todos os dez cartões executivos dos dois anos e os quatro indicadores do cenário 5/10/15 conferem **na precisão exibida**. [2024](../outputs/verification/published-manual-2024.txt) · [2025](../outputs/verification/published-manual-2025.txt).

## Quem confere quem?

| Evidência | Cálculo sob teste | Controle independente |
|---|---|---|
| Fonte | Oito Parquets da revisão `eb9985f`. | O hash do manifesto é fixado fora dele. Cada arquivo é conferido byte a byte por SHA-256. O [arquivo de origem da SQLBI](https://github.com/sql-bi/Contoso-Data-Generator-V2-Data/releases/tag/ready-to-use-data), `parquet-1m.7z`, asset 295610118, 66.012.150 bytes, tem digest oficial `bd145ebd7048435207cc981991712a2a13d1d4711840d46dda9c3cb44dae81ae`. A aquisição verifica também o conteúdo extraído; o CI usa o snapshot, sem fingir um novo download. |
| Receita, custo, margem e pedidos | Mesma consulta de recibo que entra na célula Hex, lendo **sales**. | SQL escrito separadamente em **orders + orderrows**; filtra pelo intervalo de datas e agrega primeiro por pedido, depois pelo recorte. Recalcula desconto e lucro diretamente na linha. Cinco seleções: 2024 e 2025 globais; Alemanha/Computers, EUA/TV and Video, vazio. Medidas monetárias de soma com DECIMAL devem fechar exatamente antes de arredondar. |
| Cenário | Cartões realmente capturados com desconto **adicional** 5%, custo +10%, unidades +15%. | Reaplicar os três multiplicadores **em cada item** da fonte normalizada e só então somar. Três limites básicos: cenário neutro reproduz a base; perda de margem sozinha não mede perda de lucro; contribuição zero/negativa não admite equilíbrio positivo para recuperar lucro-base positivo. |
| Previsão | Na candidata, a célula lê `sales`; ridge por mínimos quadrados aumentados. A mesma saída alimenta cartões, tabela, guia, gráfico e exportação. | Séries independentes por pedidos/itens, datas/limites verificados. Outra implementação ajusta ridge por equações normais. Compara semanas, erros de cada origem, WAPE, MAE e quatro passos futuros em quatro recortes, inclusive os dois países/categorias. Um teste perturba **os reais dentro** dos quatro alvos da primeira origem: as previsões daquela origem não podem mudar. |
| UI | Arquivos históricos da visão executiva, previsão e cenário; hashes constam no recibo. | Um cartão em milhões com 1 decimal só prova ±US$ 50.000. Ticket em USD inteiro: ±US$ 0,50. Margem com 1 decimal em %: ±0,05 p.p. Contagens são exatas. A tabela da previsão exporta valores não arredondados: tolerâncias US$ 0,01 no MAE/valor previsto e 0,00000001 na fração WAPE (diferenças numéricas do solver). |
| Casos ruins | Testes executam a consulta nativa com mutações reais: contar linhas em lugar de pedidos, trocar líquido por bruto, omitir quantidade no custo; ranking alterado para receita. | Fixture manual com duas linhas de um pedido, virada de ano, desconto e volume explicados: 3 itens, 2 pedidos, 4 unidades, receita US$ 250, CPV US$ 110, lucro US$ 140, ticket US$ 125. Quantidade/preço/custo inválidos falham; recorte vazio não tem margem. |

**Independência tem limite.** As duas representações vêm do mesmo gerador fictício e os dois modelos seguem a mesma especificação. A reconciliação descobre diferenças de implementação; não comprova que a especificação representa a contabilidade de uma empresa real. Um hash atesta a identidade do arquivo, não a interpretação contábil.

## Comandos e decisão de release

1. `python -m unittest discover -s tests -v` e `python tools/verify.py`: verificações históricas, oito tabelas, linhagem de todos os itens, coortes e decisões.
2. `python tools/audit_hex.py`: o mesmo comando roda no CI do PR. `outputs/local/verification/native-audit.json` lista **regra, métrica, recorte, valor, referência, tolerância, resultado e hashes**. São 150 confrontos da candidata e 22 dos arquivos de tela. Exatamente as quatro discrepâncias históricas acima são reconhecidas, apenas para os arquivos imutáveis originais; em outra captura não se aplica exceção. O GitHub guarda o recibo como artefato do workflow.
3. **Antes de publicar no mesmo Hex**, integrar no rascunho as [células nativas](../design/native/README.md) e em **Publish preview** rodar 2024 e 2025 (mercado Todos, categoria Todas) e o cenário 2025/5/10/15. Salvar a árvore de acessibilidade dos cartões com os controles em `executivo-2024.txt`, `executivo-2025.txt`, `cenario-5-10-15.txt`; exportar do Table display os dados que alimentam os cartões de previsão em `previsao-2024.csv` e `previsao-2025.csv` (colunas modelo, WAPE, MAE_usd, ano, mercado, categoria). Sem inputs e valores observados, não substituir a prova por saída de teste.
4. `python tools/audit_hex.py --release --capture-dir /caminho/da/previa --output outputs/local/verification/preview-audit.json`: só prosseguir com saída **0** e `release_numbers_pass: true`. Sem evidência, valor divergente ou reaproveitamento literal de captura histórica, o gate falha. A aprovação numérica **não publica** nem autentica a origem dos arquivos fornecidos: o operador tem de capturar a prévia do projeto certo. O CI não bloqueia sozinho alguém que publique fora desse procedimento. Depois de publicar, repetir a coleta da versão pública; histórico ou teste local **não equivalem à versão no ar**.
