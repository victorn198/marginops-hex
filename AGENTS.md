# MarginOps: onde começar

Consulte o [mapa do projeto](CONTEXT.md) e siga a rota da tarefa:

| Se a pergunta é… | Abra |
|---|---|
| O que o aplicativo entrega e qual é o limite da análise? | [Caso de negócio](docs/business-case-study.md) |
| De onde vêm as tabelas ou como reproduzir os indicadores? | [Dados e verificadores](tools/CONTEXT.md) |
| Onde mudar uma célula de apresentação e conferir o resultado? | [Apresentação no Hex](design/CONTEXT.md) |
| Onde está a versão que o público vê? | [Aplicativo e contexto de publicação](README.md) |
| Por que manter Hex, SQL local e Python? Quando valeria migrar? | [Decisão e benchmark](docs/decisao-arquitetura.md) |

| Mudança que poderia parecer correta sem ser | Verificação que barra regressão |
|---|---|
| Recontar pedidos por item, aplicar o desconto ao preço errado, esconder erro monetário com arredondamento | [Fixture com mutações executadas](tests/test_audit_hex.py), [comparação origem/recibo](tools/audit_hex.py) |
| Validar um modelo com o próprio modelo ou usar o futuro | Implementações separadas, seis origens, quatro passos e alternativa sazonal; [teste de perturbação dentro da janela](tests/test_audit_hex.py) |
| Confundir prova local com o que o stakeholder vê | [Skill de conferência](.agents/skills/verify-marginops/SKILL.md); `tools/audit_hex.py --release --capture-dir ...` exige prévia real conferida antes de publicar |
