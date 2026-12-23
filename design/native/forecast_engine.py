"""Célula de funções do notebook: previsão semanal; sem leitura de arquivo, rede ou identificadores."""
import numpy as np
import pandas as pd

def margem_prever_quatro(semanas, receita):
    """Quatro passos; não há argumento que receba valores reais da janela futura."""
    dias = pd.DatetimeIndex(semanas)
    observado = np.asarray(receita, dtype=float)
    if len(observado) <= 52 or not np.isfinite(observado).all() or (observado < 0).any():
        raise ValueError('Treino insuficiente, nulo, não finito ou negativo.')
    def vetor(passado, dia):
        k = len(passado)
        ang = 2*np.pi*dia.isocalendar().week/52.18
        return [passado[k-j] for j in (1,2,4,13,52)] + [
            np.mean(passado[k-4:]), np.mean(passado[k-13:]), k, np.sin(ang), np.cos(ang)]
    x=np.array([vetor(observado[:i], dias[i]) for i in range(52,len(observado))])
    media=x.mean(axis=0); desvio=x.std(axis=0); desvio[desvio<1e-8]=1
    z=np.column_stack((np.ones(len(x)),(x-media)/desvio))
    # Sistema de mínimos quadrados aumentado, intercepto SEM penalização. α=10.
    penalidade=np.diag([0.] + [np.sqrt(10.)]*(z.shape[1]-1))
    coef=np.linalg.lstsq(np.vstack((z,penalidade)), np.r_[observado[52:],np.zeros(z.shape[1])],rcond=None)[0]
    hist=observado.tolist(); prognostico=[]
    for i in range(4):
        dia=dias[-1]+pd.Timedelta(weeks=i+1)
        item=np.array(vetor(hist,dia))
        estimativa=max(0.,float(coef[0]+np.dot((item-media)/desvio,coef[1:])))
        prognostico.append(estimativa);hist.append(estimativa)
    return prognostico, observado[-52:-48].tolist()

def margem_validar_previsao(serie):
    mcols=['modelo','WAPE','MAE_usd']; pcols=['semana','ridge_ar','sazonal_ingenua_52s']
    fcols=['origem','semana','passo','modelo','real','previsto','erro_absoluto']
    def vazio(msg):
        return pd.DataFrame(columns=mcols),pd.DataFrame(columns=pcols),pd.DataFrame(columns=fcols),msg
    if serie.empty:
        return vazio('Sem semanas completas; nenhuma projeção foi emitida.')
    t=serie[['semana','receita']].copy();t['semana']=pd.to_datetime(t.semana)
    t=t.sort_values('semana').reset_index(drop=True)
    if t.semana.isna().any() or t.semana.duplicated().any() or (t.semana.dt.weekday!=0).any():
        raise ValueError('Semana não é segunda-feira válida e única.')
    if t.receita.isna().any() or not np.isfinite(t.receita.astype(float)).all() or (t.receita<0).any():
        raise ValueError('Receita semanal inválida; valor faltante não é semana comprovadamente sem pedidos.')
    if len(t)>1 and not t.semana.diff().iloc[1:].eq(pd.Timedelta(weeks=1)).all():
        raise ValueError('Série com lacunas. Complete as semanas internas sem vendas na consulta de origem.')
    if len(t)<77:
        return vazio('Histórico insuficiente: necessários 53 pontos de treino e 24 semanas de avaliação.')
    obs=t.receita.to_numpy(dtype=float);dias=pd.DatetimeIndex(t.semana)
    linhas=[]
    labels=('Ridge autorregressivo','Sazonal ingênuo (52 semanas)')
    for origem in range(len(t)-24,len(t),4):
        pred=margem_prever_quatro(dias[:origem],obs[:origem])
        for nome,valores in zip(labels,pred):
            for j,v in enumerate(valores):
                real=obs[origem+j]
                linhas.append([dias[origem-1],dias[origem+j],j+1,nome,real,v,abs(real-v)])
    dobras=pd.DataFrame(linhas,columns=fcols)
    receitas=dobras.groupby('modelo').real.sum()
    if (receitas<=0).any():
        return (pd.DataFrame(columns=mcols),pd.DataFrame(columns=pcols),dobras,
                'Janela de avaliação sem receita: WAPE indefinido; não selecionar nem projetar um modelo.')
    rows=[]
    for nome in labels:
        d=dobras.loc[dobras.modelo.eq(nome)]
        rows.append((nome,float(d.erro_absoluto.sum()/d.real.sum()),float(d.erro_absoluto.mean())))
    notas=pd.DataFrame(rows,columns=mcols)
    ridge,sazonal=margem_prever_quatro(dias,obs)
    futuro=pd.DataFrame(dict(semana=pd.date_range(dias[-1]+pd.Timedelta(weeks=1),periods=4,freq='W-MON'),
                             ridge_ar=ridge,sazonal_ingenua_52s=sazonal))
    return notas,futuro,dobras,('Menor WAPE no último bloco: '+notas.sort_values('WAPE',kind='stable').iloc[0].modelo+
                                '. Seis cortes de quatro semanas, estritamente fora do treino. Não é ganho realizado nem cenário de promoção.')
