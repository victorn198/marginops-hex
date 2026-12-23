"""Depois do Dropdown nativo grupo_regra (opções: grupos_regra)."""
consulta_regras = (regras_marginops if grupo_regra in (None, 'Todas') else
                   regras_marginops.loc[regras_marginops.Grupo.eq(grupo_regra)]).copy()
opcoes_regra = (consulta_regras.ID + ' · ' + consulta_regras.Indicador).tolist()
