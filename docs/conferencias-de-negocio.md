# Quatro conferências para uma reunião comercial

[Consultar regras por indicador](regras-de-negocio.md) · [Fonte e hashes do snapshot](../data/published/manifest.json). Os valores são nominais em USD e vêm de vendas sintéticas da Contoso. Os filtros abaixo são parte do cálculo, não notas de rodapé.

### 1. A margem melhorou. O lucro também?

**Não no conjunto completo de 2025.** O lucro bruto caiu US$ 13.604.155,56 ante 2024, enquanto a margem subiu cerca de 0,14 ponto percentual. Não confunda melhora percentual com crescimento do lucro. Veja [lucro bruto](regras-de-negocio.md#regra-fin05) e [variação da margem](regras-de-negocio.md#regra-fin11).

| Conta | Ano 2025 · todos | 2024 · Alemanha · Computers |
|---|---:|---:|
| Receita líquida (após descontos) | 299.946.187,10 | 14.846.354,66 |
| CPV histórico | 131.862.649,08 | 6.526.458,35 |
| Receita − CPV = lucro bruto | 168.083.538,02 | 8.319.896,31 |
| Lucro bruto / receita | 56,0379% | 56,0400% |
| Pedidos com itens no recorte | 161.802 | 9.291 |
| Receita do recorte / pedidos | 1.853,79 | 1.597,93 |

As colunas são **duas conferências independentes**, não uma comparação anual entre mercados iguais. O recibo SQL trabalha antes do arredondamento de tela. Se nenhum item satisfizer a seleção, retorna 0 pedidos e nenhuma margem ou ticket. [Consulta executável](../design/native/recibo.sql) · [teste sobre os arquivos](../tests/test_stakeholder_rules.py).

### 2. Qual frente merece investigação?

Em 2025 contra 2024, todos os mercados/categorias, **TV and Video** apresentou queda de **US$ 8.486.811,93 no lucro bruto**; Home Appliances, de US$ 5.112.176,94; Computers, de US$ 4.771.593,00. São valores de **lucro**, não os efeitos na receita. A consulta de prioridades ordena até oito segmentos por magnitude; ganhos têm sinal positivo, perdas negativo. Alterne categoria, mercado ou canal para investigar sem somar dimensões sobrepostas. [Regra FIN12](regras-de-negocio.md#regra-fin12) · [consulta nativa](../design/native/prioridades.sql).

A conta separada de **receita** fecha em −US$ 25.091.298,10 antes do arredondamento: volume −US$ 3,43 mi, mix −US$ 21,78 mi e preço +US$ 0,12 mi. Isso localiza a diferença; não prova que um desconto mudaria a demanda. [Método da ponte](regras-de-negocio.md#regra-drv01).

### 3. Um desconto adicional de 5% sustenta o lucro de 2025?

Com inflação do custo unitário de 10% e crescimento **assumido** do volume de 15%, **não**: o lucro é US$ 160.884.958,32, ou US$ 7.198.579,70 abaixo da base. O mínimo matemático é **20,1455%**, cerca de **5,15 pontos percentuais acima** da hipótese. Não aprovar a premissa de 15% como se fosse evidência de demanda. Em cenário neutro, receita e lucro precisam reproduzir a base e o volume adicional necessário é zero. [Cálculo de equilíbrio](regras-de-negocio.md#regra-sim05) · [cenários sem arredondamento](../outputs/verification/decision-checks.json).

### 4. Quais percentuais ainda não permitem uma decisão?

- **Coortes até 31/12/2025:** dos 731 registros adquiridos em 2025, 127 compraram novamente até o corte (17,37%). A taxa de recompra em 365 dias ainda é **indisponível**, não 17,37% nem zero. Na coorte 2024 já madura foram 360 de 1.102, ou 32,67%. A categoria não filtra essa análise. [Regras e denominadores](regras-de-negocio.md#regra-coo03).
- **Previsão 2025, todos:** a reprodução independente dos seis cortes de quatro semanas do último bloco deu WAPE sazonal de **4,4446%**, contra **8,6830%** da ridge. MAE correspondente: US$ 264.526,51 e US$ 516.785,45 por semana. Para esse horizonte, a referência simples errou menos; o mesmo bloco foi usado para escolher o método, não é um segundo teste independente. [Como conferir o WAPE](regras-de-negocio.md#regra-pre02).

**Qual número aparece no Hex?** A tabela histórica da ridge diverge nos dois anos. Consulte as [diferenças comprovadas e o bloqueio de publicação](auditoria-numerica.md). Os valores de previsão acima descrevem o método reproduzido, não certificam por si a demo atualmente hospedada.

**Reprodução:** a partir da raiz, rode `python -m unittest discover -s tests -v` e `python tools/verify.py`. O recibo independente lê os Parquets; o segundo comando também reconcilia as linhas com pedidos + itens, coortes, ponte, previsões e cenários. A aplicação hospedada só recebe mudanças depois de revisão e publicação no projeto Hex existente.
