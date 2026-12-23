# MarginOps | Inteligência comercial e rentabilidade no Hex

**Vale reduzir o preço líquido em 5% para vender 15% mais unidades?** Na Contoso, empresa fictícia da SQLBI, **não, se o objetivo for preservar o lucro bruto e o custo unitário subir 10%**. Sobre a base de 2025, o volume teria de crescer **20,15%**. Com os 15% assumidos, a receita sobe, mas o lucro bruto cai **US$ 7,20 milhões**. É uma simulação, não uma promoção realizada nem uma previsão de demanda.

Projeto de Victor Nogueira em SQL, Python e Hex. **[Explorar o aplicativo no Hex](https://app.hex.tech/019fb7c2-0139-75db-a781-a6d19adf4a2e/app/034qivrUc5i5OGHBvR7b6o/latest)** · **[Ver a decisão e a conta, sem abrir o Hex](docs/business-case-study.md#teste-de-uma-proposta-de-promoção)**

**Para conferir um indicador:** [32 regras de negócio, por pergunta](docs/regras-de-negocio.md) · [Quatro conferências com números da fonte](docs/conferencias-de-negocio.md).

![Simulação sobre 2025: 5% de desconto adicional, 10% de aumento do custo e 15% de aumento do volume. O painel mostra lucro bruto de US$ 160,9 milhões e perda de US$ 7,2 milhões em relação à base.](outputs/screens/published-scenario.png)

*Captura de uma publicação anterior do simulador, com todos os mercados e categorias. O painel arredonda o volume de equilíbrio para 20,1%; o cálculo independente é 20,1455%.*

## Em um minuto

- **Leia a decisão.** Compare a [base de 2025 com a promoção](docs/business-case-study.md#teste-de-uma-proposta-de-promoção): o lucro bruto passa de US$ 168,08 milhões para US$ 160,88 milhões. A premissa que falta testar antes de decidir é a resposta do volume ao desconto.
- **Explore outra hipótese.** No Hex, selecione 2025, todos os mercados e todas as categorias. Na aba **Simulador de margem**, ajuste desconto, custo e volume e clique em **Run**. Aguarde a conclusão antes de comparar os indicadores.
- **Confira o trabalho analítico.** Por que a receita caiu de 2024 para 2025 mesmo com um pequeno efeito de preço positivo? A [decomposição de volume, mix e preço](docs/business-case-study.md#o-que-a-apuração-independente-encontrou) e o [relatório de referência](outputs/verification/decision-checks.json) mostram a contribuição de cada fator. Elas reconciliam a variação, não provam causalidade.

## Dados e limites

O [snapshot publicado](data/published/manifest.json) traz oito tabelas relacionadas, **980.666 pedidos** e **2.349.091 linhas de itens de pedido**, entre 18/05/2016 e 31/12/2025. As tabelas de vendas e de pedidos/itens representam os mesmos eventos e são reconciliadas, não somadas. A margem é ponderada: lucro bruto total dividido pela receita total, não a média das margens de cada linha. Não há despesas operacionais, posição de estoque nem contas a receber ou a pagar; não se infere lucro líquido ou fluxo de caixa.

## Reproduzir os cálculos sem uma conta no Hex

Com o repositório clonado, execute na raiz, em um ambiente virtual com Python 3.12:

```bash
python -m pip install -r requirements-verify.txt
python tools/verify.py
```

A verificação usa os arquivos Parquet já versionados, sem baixar novamente a base. Os relatórios da execução local ficam em `outputs/local/verification/`, separados dos registros históricos de [reconciliação](outputs/verification/source-checks.json) e [teste das decisões](outputs/verification/decision-checks.json). O [guia dos verificadores](tools/CONTEXT.md) descreve quais entradas e regras são conferidas.

O notebook, os filtros e as seis abas nativas vivem no Hex. O Git contém os dados, verificadores independentes, [células de apresentação](design/CONTEXT.md) e [registros de revisão do app](outputs/design-compact/verification.json), **não** um export integral do notebook. Validar o snapshot localmente não reconstrói nem republica o aplicativo.

## Fontes

[Contoso Data Generator (SQLBI)](https://docs.sqlbi.com/contoso-data-generator/) · [Dataset original](https://github.com/sql-bi/Contoso-Data-Generator-V2-Data/releases/tag/ready-to-use-data) · [Regras de preços e custos no gerador](https://github.com/sql-bi/Contoso-Data-Generator-V2/blob/main/DatabaseGenerator/Engine.cs) · [Licença dos dados](DATA_LICENSE) · [Importação e exportação nativas do Hex](https://learn.hex.tech/docs/explore-data/projects/import-export)

**Confiabilidade:** [o que confere, o que divergiu no Hex histórico e o gate independente antes de publicar](docs/auditoria-numerica.md).
