# Dados: reproduzir a fonte ou conferir uma decisão

**Entradas.** Para auditoria, comece pelo [manifesto publicado](../data/published/manifest.json) e pelos arquivos indicados em `tables.*.file`; para o simulador e a previsão, o verificador usa [sales.parquet](../data/published/sales.parquet). Os [critérios históricos](../docs/hex-review-checkpoints.md) servem de referência, não de novos resultados.

**Processo.** Execute comandos na raiz, em cópia de trabalho isolada: os verificadores reescrevem seus relatórios.

1. Para auditar um snapshot existente, pule a aquisição. Rode `python tools/verify_source.py` (DuckDB) e depois `python tools/verify_decisions.py` (DuckDB, NumPy e pandas). O primeiro confere hashes, granularidade, chaves e valores; o segundo recalcula decomposição, cenários e previsão.
2. Só para preparar **outro** snapshot, consulte [prepare_source.py](prepare_source.py) e [publish_dataset.py](publish_dataset.py). A aquisição usa o 7-Zip em `C:/Program Files/7-Zip/7z.exe`, a rede e `data/source/` local, ignorado pelo Git. A publicação lê o material extraído, projeta os clientes, reescreve os Parquets e o manifesto e atualiza `DATA_LICENSE`. Não é uma etapa necessária para conferir um KPI e não atualiza o aplicativo Hex.

**Saídas.** [source-checks.json](../outputs/verification/source-checks.json) e [decision-checks.json](../outputs/verification/decision-checks.json) são produtos dos verificadores; não corrija um número editando esses JSONs.

**Aceite.** Em uma execução de auditoria, o revisor confirma que ambos os comandos terminaram sem erro e produziram `status: passed` nos dois relatórios desta execução. Se falharem, registre a asserção e pare antes de propagar números ao Hex.
