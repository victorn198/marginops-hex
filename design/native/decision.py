"""Célula Python de funções: apenas converter saídas existentes em decisões conferíveis."""
from math import isfinite
import pandas as pd

def _mop_num(x):
    return None if x is None or pd.isna(x) or not isfinite(float(x)) else float(x)

def _mop_txt(x, unit='USD'):
    if x is None:
        return 'indisponível'
    return ('US$ ' if unit=='USD' else '') + f'{x:,.2f}'.translate(str.maketrans(',.','.,')) + (
        '' if unit=='USD' else ' '+unit)

def construir_decisao_marginops(kpis, contribuicoes, sim, escopo_txt, recibo_escopo):
    colunas=['Pergunta','Leitura do recorte','Próximo passo','Como conferir','Escopo']
    linhas=[]
    def registrar(pergunta, resposta, acao, regra):
        linhas.append([pergunta, resposta, acao, regra, str(escopo_txt)])
    if len(recibo_escopo)!=1 or len(kpis)>1 or len(sim)>1:
        raise ValueError('Esperado exatamente um recibo e no máximo uma linha de KPIs/cenário.')
    if not int(recibo_escopo.iloc[0]['linhas']):
        registrar('Existem vendas neste recorte?', 'Nenhum item de venda.',
                  'Troque ano, mercado ou categoria e pressione Run. Não estime lucro ou equilíbrio.',
                  'FIN02 · FIN06 · SIM05')
        return pd.DataFrame(linhas,columns=colunas)
    if kpis.empty:
        raise ValueError('O recibo tem vendas, mas a célula de KPIs não retornou valores.')
    k=kpis.iloc[0]; rec=recibo_escopo.iloc[0]
    for nome, tolerancia in [('receita_liquida',.01),('lucro_bruto',.01),('pedidos',0),
                              ('ticket_medio',.01),('margem_bruta',1e-7)]:
        a,b=_mop_num(k[nome]),_mop_num(rec[nome])
        if (a is None)!=(b is None) or (a is not None and abs(a-b)>tolerancia):
            raise ValueError('Recibo do filtro não confere: '+nome+'; confira os parâmetros antes da publicação.')
    a,b,ma,mb=(_mop_num(k[n]) for n in ('lucro_bruto','lucro_bruto_ant','margem_bruta','margem_bruta_ant'))
    if a is None or b is None:
        registrar('O lucro bruto cresceu?', 'Sem comparação completa com o ano anterior.',
                  'Confira o ano de comparação antes de concluir.', 'FIN05 · FIN10')
    else:
        delta=a-b
        texto=('Aumentou ' if delta>0 else 'Caiu ' if delta<0 else 'Não variou: ')+_mop_txt(abs(delta))+'.'
        if ma is not None and mb is not None:
            texto+=' A margem mudou '+_mop_txt(100*(ma-mb),'p.p.')+'.'
        registrar('O lucro bruto cresceu?',texto,'Olhe o valor absoluto junto da margem; não use o percentual isolado.',
                  'FIN05 · FIN06 · FIN10 · FIN11')
    cats=contribuicoes.loc[contribuicoes['dimensao'].eq('Categoria'),['item','delta_lucro_bruto']].dropna()
    if not cats.empty:
        dr=cats.sort_values(['delta_lucro_bruto','item'],ascending=[True,True]).iloc[0]
        perda=float(dr['delta_lucro_bruto'])
        registrar('Que categoria investigar primeiro?',
                  str(dr['item'])+': '+_mop_txt(perda)+'.' if perda<0 else 'Nenhuma categoria com queda observada no comparativo disponível.',
                  'Abra Motores → categoria e produto. A variação aponta onde investigar, não prova a causa.',
                  'FIN12 · DRV01–03')
    if not sim.empty:
        s=sim.iloc[0]; sc,eq=_mop_num(s['lucro_bruto_cenario']),_mop_num(s['uplift_necessario'])
        if sc is not None and a is not None:
            d=sc-a
            decisao='Preserva' if d>=0 else 'Não preserva'
            registrar('A promoção preserva o lucro bruto?',decisao+'; diferença de '+_mop_txt(d)+'.',
                      ('Teste se o aumento de unidades é plausível: equilíbrio em '+_mop_txt(100*eq,'%')+'.'
                       if eq is not None else 'Equilíbrio não disponível neste recorte; não recomendar aumento de volume.'),
                      'SIM03 · SIM05')
    return pd.DataFrame(linhas,columns=colunas)
