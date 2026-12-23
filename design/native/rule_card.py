"""Dropdown obrigatório regra_escolhida alimentado por opcoes_regra. Mostrar ficha_regra como Table."""
import pandas as pd
_id_escolhido = str(regra_escolhida).split(' · ',1)[0]
_selecao_regra = consulta_regras.loc[consulta_regras.ID.eq(_id_escolhido)]
if _selecao_regra.empty:
    ficha_regra = pd.DataFrame([('Seleção','Selecione uma regra deste grupo e pressione Run.')],columns=['Campo','Definição'])
else:
    ficha_regra = _selecao_regra.iloc[0].drop('Grupo').rename_axis('Campo').reset_index(name='Definição')
ficha_regra
