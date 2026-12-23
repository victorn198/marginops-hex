"""Após o cálculo: séries de histórico, holdout realmente previsto e futuro hipotético identificadas."""
import plotly.graph_objects as go
fig_prev = go.Figure()
_hist=serie_semanal_conferida.tail(52)
fig_prev.add_scatter(x=_hist.semana,y=_hist.receita,mode='lines',name='Observado · vendas',
                     line=dict(color='#345f8b'))
for _nome,_col,_cor in [('Ridge autorregressivo','ridge_ar','#956331'),('Sazonal ingênuo (52 semanas)','sazonal_ingenua_52s','#147969')]:
    _dobras=auditar_previsao.loc[auditar_previsao.modelo.eq(_nome)]
    fig_prev.add_scatter(x=_dobras.semana,y=_dobras.previsto,name='Validação · '+_nome,mode='markers',marker=dict(color=_cor,size=4))
    fig_prev.add_scatter(x=previsao.semana,y=previsao[_col],name='Projeção · '+_nome,mode='lines+markers',line=dict(color=_cor,dash='dash'))
fig_prev.update_layout(yaxis_title='Receita líquida (USD)',xaxis_title='Semana')
