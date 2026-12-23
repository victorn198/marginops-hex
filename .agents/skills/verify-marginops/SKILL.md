---
name: verify-marginops
description: Reconcile native MarginOps cells, real Hex preview values, and normalized Contoso facts before attributing metrics to a release.
---
# Verificar MarginOps

**Doctor:** use a raiz deste repo, venv 3.12 e dependências fixadas; `python tools/audit_hex.py` confere oito hashes e os arquivos históricos. O app não parte de localhost: o notebook completo existe no Hex.

**Dirigir:** percorra [a sequência operacional](../../../docs/auditoria-numerica.md#comandos-e-decisão-de-release) no projeto **existente**: Visão executiva em 2024/2025 → Previsão no mesmo recorte → Simulador com 5%, 10%, 15%. Verifique título, ano, filtros e Run antes de capturar; use os CSVs numéricos da própria Table display, não o texto de um agente. Prove ainda que o ranking não mistura dimensões e a ficha COO03 distingue coorte imatura de zero.

**Resultado:** preserve os cinco arquivos e `preview-audit.json` num diretório de evidência desta versão. Não altere instantâneos históricos nem afrouxe a tolerância. Falha de editor, acesso, schema, fonte ou cálculo bloqueia a etapa que depende dela. A prova local não muda o estado da publicação. Não limpe arquivos de evidência ao fechar a aba.
