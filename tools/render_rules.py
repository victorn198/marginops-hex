"""Materializa a mesma tabela nativa em Markdown para consulta sem login. Não acessa Hex."""
import argparse
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]
DESTINO=ROOT/'docs/regras-de-negocio.md'
def render():
    data=runpy.run_path(str(ROOT/'design/native/rules.py'))['regras_marginops']
    partes=['# MarginOps: como conferir cada número', '',
        'Escolha a pergunta da reunião. Os IDs são os mesmos da tabela de regras do notebook. '
        'As definições são estáveis; números dependem do recorte. [Ver quatro conferências com dados da fonte](conferencias-de-negocio.md).','']
    for grupo, sub in data.groupby('Grupo',sort=False):
        partes.append('**'+grupo+':** '+ ' · '.join(f'[{r.Indicador}](#regra-{r.ID.lower()})' for r in sub.itertuples()))
        partes.append('')
    for grupo, sub in data.groupby('Grupo',sort=False):
        partes.extend(['','## '+grupo])
        for r in sub.to_dict('records'):
            partes.extend(['',f'<a id="regra-{r["ID"].lower()}"></a>',f'### {r["ID"]}: {r["Indicador"]}','',
                           f'**{r["Fórmula"]}** ({r["Unidade"]}).',''])
            partes.extend(f'- **{nome}:** {r[nome]}' for nome in ['Numerador','Denominador','Grão','Filtros','Zero, nulos e exclusões','Origem'])
    return '\n'.join(partes)+'\n'
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--check',action='store_true');a=p.parse_args()
    value=render()
    if a.check:
        if not DESTINO.exists() or DESTINO.read_text(encoding='utf-8')!=value:
            raise SystemExit('Guia divergente: rode python tools/render_rules.py.')
    else: DESTINO.write_text(value,encoding='utf-8')
