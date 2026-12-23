# MarginOps: mapa do aplicativo e do repositório

O notebook e a aplicação publicada vivem **no Hex**. Este Git guarda a base sintética Contoso, os verificadores independentes e trechos das células de apresentação. Não há exportação completa do notebook aqui: não se recompõe a aplicação simplesmente executando este repositório.

| Tarefa | Caminho de trabalho | Evidência de saída |
|---|---|---|
| Conferir um número, sem baixar a base novamente | [Contrato de dados](tools/CONTEXT.md) → [manifesto das oito tabelas](data/published/manifest.json) | Recibo e números em `outputs/local/verification/` para esta execução; [referências históricas](outputs/verification/) para comparação |
| Alterar apresentação de uma aba | [Contrato de apresentação](design/CONTEXT.md) → célula da aba | [Evidência da revisão compacta](outputs/design-compact/verification.json) |
| Interpretar uma conclusão ou planejar uma revisão nativa | [Caso de negócio](docs/business-case-study.md), [guia operacional](docs/hex-operating-guide.md), [critérios de revisão](docs/hex-review-checkpoints.md) | [Página do projeto e link público](README.md) |

Para discutir ferramentas e escala, parta do [benchmark e das alternativas avaliadas](docs/decisao-arquitetura.md). Para saber o que significa uma taxa de recompra ou um erro de previsão, leia os [critérios de cálculo](docs/decision-verification.md).

**Limites de mudança.** O [brief nativo](docs/hex-agent-build-brief.md) fixa o snapshot pelo commit `eb9985f`. Conserve o caminho `data/published/`, a [licença dos dados](DATA_LICENSE) e as evidências antigas. Um novo relatório local comprova uma execução local, não uma nova publicação do Hex. Os diretórios atuais continuam nos mesmos lugares porque scripts, links públicos e o notebook dependem desses caminhos.

**Conferência de negócio:** [índice de regras em português](docs/regras-de-negocio.md) → [recortes reproduzíveis](docs/conferencias-de-negocio.md) → [células nativas para integrar ao Hex](design/native/README.md).

**Validação de ponta a ponta:** veja [auditoria de cálculos e prova de UI](docs/auditoria-numerica.md) e [skill local](.agents/skills/verify-marginops/SKILL.md).
