"""Substituir as antigas definições de metricas_prev/previsao, não duplicar produtores no DAG."""
metricas_prev, previsao, auditar_previsao, previsao_nota = margem_validar_previsao(serie_semanal_conferida)
# Exportação da tabela que alimenta os cartões. Preserve a precisão numérica e a seleção no CSV.
recibo_previsao_exibida = metricas_prev.assign(ano=ano, mercado=mercado, categoria=categoria, escopo=escopo_txt)
