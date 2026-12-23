# Apresentação: alterar uma célula do aplicativo Hex

**Entradas.** Use as [referências visuais](references.md) e, para o layout compacto, [compact/presentation.py](compact/presentation.py) mais a célula da aba. Por exemplo, [compact/overview.py](compact/overview.py) consome `kpis`, `mensal`, `contribuicoes`, `ano`, `escopo_txt` e `resumo_executivo` do notebook. Para formatação de previsão, [forecast_table.sql](forecast_table.sql) lê o dataframe `previsao`. Esses objetos não nascem nos arquivos de apresentação.

**Processo.**
1. Identifique a aba e se a mudança é no componente compartilhado, na chamada da aba ou na tabela de apresentação. Para mudança de métrica, pare aqui e consulte o [contrato dos cálculos](../tools/CONTEXT.md).
2. No layout compacto, mantenha o trecho de [presentation.py](compact/presentation.py) idêntico à cópia embutida em [introduction.py](compact/introduction.py). Rode `python -m unittest discover -s tests -p test_scenario_presentation.py -v`. Para o simulador, verifique que números não invadem a célula vizinha a 320 e 390 px e que o desktop mantém as quatro colunas. Altere o trecho correspondente; revise a célula com os dados e controles nativos em prévia do Hex. Não trate um arquivo isolado como aplicação executável nem substitua um dataframe por valores de exemplo.
3. Compare a prévia com a [revisão anterior](../outputs/design-compact/verification.json) e os [critérios de revisão](../docs/hex-review-checkpoints.md). Testar uma prévia não publica uma versão.

**Saída.** Trecho de célula Python/SQL revisado e, quando a prévia for realmente exercitada, evidência identificando a aba e os filtros. Não sobrescreva capturas antigas para simular uma execução nova.

**Aceite.** Um revisor abre a aba na prévia, altera o ano ou cenário, usa **Run** e compara a saída recalculada com a referência independente para o mesmo filtro. Sem acesso à prévia, registre o teste pendente; não declare a aba publicada ou validada visualmente.

**Revisão de decisões e conferência pelo stakeholder:** [roteiro de células e conexões no editor Hex existente](native/README.md). O catálogo canônico está em [native/rules.py](native/rules.py); gere a cópia consultável com `python tools/render_rules.py`.
