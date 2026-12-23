"""Compare candidate Hex cells and actual UI captures to an order-header/row oracle.
No import from a presentation cell ever defines the expected value. This is a local
release preflight, not a publisher. Guards in the hosted editor remain organizational.
"""
from datetime import date
from decimal import Decimal as D
from hashlib import sha256
from pathlib import Path
import argparse
import csv
import json
import re
import runpy
import sys
import tempfile
import duckdb
import pandas as pd
if __package__:
    from . import verify_decisions as reference  # Independent documented fit, not a notebook dependency.
else:
    import verify_decisions as reference
ROOT=Path(__file__).resolve().parents[1]
NATIVE=ROOT/'design/native'
DATA=ROOT/'data/published'
MANIFEST_SHA='bc76ad027dd3d311edd5af21cdadb8477f455f19a99b747b6db135e31f888887'
RELEASE_SHA='bd145ebd7048435207cc981991712a2a13d1d4711840d46dda9c3cb44dae81ae'
RATES=D('0.00000001')
# The published Parquets store transaction prices with 5 decimals. All unrounded
# finance SUMs are exact decimal arithmetic. Ratios have a floating divide.
METRICS={'linhas':('DIM03','0'),'pedidos':('FIN07','0'),'unidades':('FIN09','0'),
         'receita_bruta':('FIN01','0'),'descontos':('FIN03','0'),'receita_liquida':('FIN02','0'),
         'cpv':('FIN04','0'),'lucro_bruto':('FIN05','0'),'margem_bruta':('FIN06','0.00000001'),
         'ticket_medio':('FIN08','0.0000001')}
def digest(p): return sha256(p.read_bytes()).hexdigest()
def check_snapshot(data):
    manifest=data/'manifest.json'
    if digest(manifest)!=MANIFEST_SHA: raise ValueError('DIM03: manifesto não corresponde ao snapshot eb9985f')
    meta=json.loads(manifest.read_text()); src=meta['source_archive_sha256']
    if src!=RELEASE_SHA or len(meta['tables'])!=8: raise ValueError('DIM03: procedência ou inventário alterado')
    hashes={}
    for name, attrs in meta['tables'].items():
        h=digest(data/attrs['file'])
        if h!=attrs['sha256']: raise ValueError('DIM03: hash inválido '+name)
        hashes[name]=h
    return {'dataset':meta['dataset'],'release_official':meta['source'],'original_archive_sha256':src,
            'manifest_sha256':MANIFEST_SHA,'table_sha256':hashes}
def values(cursor):
    return dict(zip([v[0] for v in cursor.description],cursor.fetchall()[0],strict=True))
def norm(c,year,market,category):
    # Independent normalized order path. Aggregate by order FIRST so mixed-category
    # orders count once after filtering; never reference sales or native receipt SQL.
    sql="""WITH pedidos_do_recorte AS (
      SELECT o.OrderKey,count(*) AS n,sum(r.Quantity) q,sum(r.UnitPrice*r.Quantity) g,
             sum(r.NetPrice*r.Quantity) nli,sum(r.UnitCost*r.Quantity) cost,
             sum((r.UnitPrice-r.NetPrice)*r.Quantity) abat,sum((r.NetPrice-r.UnitCost)*r.Quantity) lucro
      FROM orders o INNER JOIN orderrows r ON r.OrderKey=o.OrderKey
      JOIN customer c ON c.CustomerKey=o.CustomerKey JOIN product p ON p.ProductKey=r.ProductKey
      WHERE o.DT>=make_date($ano,1,1) AND o.DT<make_date($ano+1,1,1)
        AND ($mercado='Todos' OR c.CountryFull=$mercado) AND ($categoria='Todas' OR p.CategoryName=$categoria)
      GROUP BY o.OrderKey)
     SELECT count(*) pedidos, coalesce(sum(n),0) linhas,coalesce(sum(q),0) unidades,
            coalesce(sum(g),0) receita_bruta,coalesce(sum(nli),0) receita_liquida,
            coalesce(sum(abat),0) descontos,coalesce(sum(cost),0) cpv,coalesce(sum(lucro),0) lucro_bruto
     FROM pedidos_do_recorte"""
    a=values(c.execute(sql,dict(ano=year,mercado=market,categoria=category)))
    a['ticket_medio']=a['receita_liquida']/a['pedidos'] if a['pedidos'] else None
    a['margem_bruta']=a['lucro_bruto']/a['receita_liquida'] if a['receita_liquida'] else None
    return a
def compare(out,rule,metric,context,actual,wanted,tol):
    same = actual is None and wanted is None
    if actual is not None and wanted is not None:
        da,db=D(str(actual)),D(str(wanted))
        same=da.is_finite() and db.is_finite() and abs(da-db)<=D(str(tol))
    out.append(dict(rule=rule,metric=metric,scope=context,actual=str(actual),expected=str(wanted),
                    absolute_tolerance=str(tol),passed=bool(same)))
def native_query(c,name,year,market,category):
    sql=re.sub(r'\{\{ (\w+) \}\}',r'$\1',(NATIVE/name).read_text())
    args=dict(ano=year,mercado=market,categoria=category,caminho_vendas_conf=str(DATA/'sales.parquet'),
              caminho_clientes_conf=str(DATA/'customer.parquet'),caminho_produtos_conf=str(DATA/'product.parquet'))
    return c.execute(sql,args)
def normalized_weekly(c,year,market,category):
    # SQL grouping only; use a separate calendar/edge policy in verify_decisions.
    c.execute("""CREATE OR REPLACE TEMP VIEW sales AS
       SELECT o.DT OrderDate,r.Quantity,r.NetPrice, c.CountryFull marketplace,p.CategoryName category
       FROM orders o JOIN orderrows r ON r.OrderKey=o.OrderKey
       JOIN customer c ON c.CustomerKey=o.CustomerKey JOIN product p ON p.ProductKey=r.ProductKey""")
    with c.cursor() as sub:
        # Use a view over the locally materialized scoped relation, no user-interpolated SQL.
        scoped=c.execute("""SELECT OrderDate,sum(Quantity*NetPrice) daily FROM sales
          WHERE ($m='Todos' OR marketplace=$m) AND ($g='Todas' OR category=$g)
            AND OrderDate < make_date($year+1,1,1) GROUP BY OrderDate ORDER BY OrderDate""",
          dict(m=market,g=category,year=year)).fetchdf()
        item=pd.DataFrame(dict(OrderDate=scoped.OrderDate,Quantity=1,NetPrice=scoped.daily))
        sub.register('sales',item)
        return reference.weekly_sales(sub,date(year,12,31))

def scores_from_capture(path,year):
    if path.suffix=='.csv':
        with path.open(encoding='utf-8-sig',newline='') as fp: rows=list(csv.DictReader(fp))
        if (len(rows)!=2 or {r['modelo'] for r in rows}!={'Ridge autorregressivo','Sazonal ingênuo (52 semanas)'}
                or any((r['ano'],r['mercado'],r['categoria'])!=(str(year),'Todos','Todas') for r in rows)):
            raise ValueError('Tabela de previsão sem os dois modelos e o recorte exigido.')
        return {r['modelo']:{'wape':D(r['WAPE']),'mae_usd':D(r['MAE_usd'])} for r in rows}
    s=path.read_text()
    if f'Previsão e validação — Ano {year} · Mercado: Todos · Categoria: Todas' not in s:
        raise ValueError('Recorte ausente/incorreto em '+path.name)
    rows=re.findall(r'^    - row "\d+ (Ridge autorregressivo|Sazonal ingênuo \(52 semanas\)) ([\d.eE+-]+) ([\d.eE+-]+)"',s,re.M)
    if len(rows)!=2 or len({v[0] for v in rows})!=2: raise ValueError('Linhas WAPE/MAE ausentes ou duplicadas: '+path.name)
    return {name:{'wape':D(w),'mae_usd':D(m)} for name,w,m in rows}
def cards_from_capture(path,year):
    s=path.read_text()
    if f'Ano {year} · Mercado: Todos · Categoria: Todas' not in s: raise ValueError('Recorte executivo incorreto: '+path.name)
    rows=re.findall(r'(?m)^\s*- article:\n\s*- generic: ([^\n]+)\n\s*- generic: ([^\n]+)',s)
    out={}
    for name,val in rows:
        raw=val.strip('"').replace('US$ ',''); pct=raw.endswith('%'); mil=raw.endswith(' mi')
        v=D(raw.removesuffix('%').removesuffix(' mi').replace('.','').replace(',','.'))
        if name in out: raise ValueError('Indicador duplicado: '+name)
        out[name]=(v*(1_000_000 if mil else 1)/(100 if pct else 1),
                   D(50_000 if mil else '0.0005' if pct else '0' if name=='Pedidos' else '0.5'))
    if set(out)!={'Receita líquida','Lucro bruto','Margem bruta','Pedidos','Ticket médio'}:
        raise ValueError('Conjunto incorreto de cartões em '+path.name)
    return out
def historical_captures(folder=None):
    if folder is not None:
        return {year:(folder/f'executivo-{year}.txt',folder/f'previsao-{year}.csv'
                      if (folder/f'previsao-{year}.csv').is_file() else folder/f'previsao-{year}.txt') for year in (2024,2025)}
    return {year:(ROOT/'outputs/design-compact'/fn,ROOT/f'outputs/verification/published-manual-{year}.txt') for year,fn in [(2024,'filter-2024.txt'),(2025,'restored-2025.txt')]}
def screen_scenario(path):
    s=path.read_text()
    if 'Ano 2025 · Mercado: Todos · Categoria: Todas' not in s:
        raise ValueError('SIM05: recorte do cenário não identificado')
    # Verify the controls as well as their output; do not infer inputs from rounded results.
    controls=[D(i.replace(',','.')) for i in re.findall(r'- slider:\n\s*- generic: "?([0-9,.]+)',s)]
    if controls!=[5,10,15]: raise ValueError('SIM05: selecione 5%/10%/15% para a referência')
    pairs=dict(re.findall(r'(?m)^\s*- article:\n\s*- generic: ([^\n]+)\n\s*- generic: ([^\n]+)',s))
    labels=('Receita do cenário','Lucro bruto','Margem bruta','Volume necessário')
    if all(n in pairs for n in labels):
        v=[D(pairs[n].strip('"').replace('US$ ','').removesuffix('%').removesuffix(' mi').replace('.','').replace(',','.')) for n in labels]
        return [v[0]*1_000_000,v[1]*1_000_000,v[2]/100,v[3]/100]
    def pick(label):
        pattern=r'- generic "'+label+r'"\n- generic: (?:\$ )?([\d,.]+)( mi|%)'
        x=re.search(pattern,s)
        if not x: raise ValueError('Cenário sem campo: '+label)
        return D(x[1].replace('.','').replace(',','.'))*(1_000_000 if x[2]==' mi' else D('.01'))
    return [pick(k) for k in ('Cenário receita','Cenário lucro bruto','Cenário margem','Cenário volume necessário')]
def scenario_oracle(c):
    # Simulate transactions, not the already aggregated dashboard calculation.
    row=c.execute("""SELECT SUM(r.Quantity*r.NetPrice*(0.95::DECIMAL)*(1.15::DECIMAL)) net,
       SUM(r.Quantity*r.UnitCost*(1.10::DECIMAL)*(1.15::DECIMAL)) cpv,
       SUM(r.Quantity*(r.NetPrice-r.UnitCost)) base,
       SUM(r.Quantity*(r.NetPrice*(0.95::DECIMAL)-r.UnitCost*(1.10::DECIMAL))) contribuicao
       FROM orders o JOIN orderrows r USING(OrderKey)
       WHERE o.DT>=DATE '2025-01-01' AND o.DT<DATE '2026-01-01'""").fetchone()
    net,cost,base,contrib=row;return [net,net-cost,(net-cost)/net,base/contrib-1]
ARCHIVED={
  'filter-2024.txt':'ac6de60bba25af03f24e44391e88e6d348c0a550b1d15997ca496f76ff352bed',
  'restored-2025.txt':'33db145f3b33dca433d6357e25eb9abb89e8c2573f3f222d075e681408b51464',
  'published-manual-2024.txt':'9fb70979da0f9e13da91ee3d59dbb0076725ad22a403d684e032e258ae9023d3',
  'published-manual-2025.txt':'7cf1991fce2741d9251880fe180b2eb18e2316c13d1d3dba78cb48af589b0621',
  'published-manual-scenario-5-10-15.txt':'bdb3796b558de73464bfa34775d85ee551d2a29779ef36569cab2ad2b6ecad78',
}
def known_archive(report):
    # Only four proven historical discrepancies for these immutable files. Never use as a release waiver.
    allowed={(str(yr)+'/Todos/Todas','Ridge autorregressivo '+k) for yr in (2024,2025) for k in ('wape','mae_usd')}
    found={(r['scope'],r['metric']) for r in report['screen'] if not r['passed']}
    return report['screen_sha256']==ARCHIVED and found==allowed
def run(c,folder=None):
    attrs=check_snapshot(DATA)
    for t in ['orders','orderrows','customer','product']:
        c.read_parquet(str(DATA/f'{t}.parquet')).create_view(t)
    cand=[];render=[]; hashes={}; captures=historical_captures(folder)
    engine=runpy.run_path(str(NATIVE/'forecast_engine.py'))['margem_validar_previsao']
    for year,market,cat in [(2024,'Todos','Todas'),(2025,'Todos','Todas'),(2024,'Germany','Computers'),
                            (2025,'United States','TV and Video'),(2025,'__vazio__','Todas')]:
        ctx=f'{year}/{market}/{cat}';want=norm(c,year,market,cat);got=values(native_query(c,'recibo.sql',year,market,cat))
        for name,(rule,tol) in METRICS.items():
            compare(cand,rule,name,ctx,got[name],want[name],tol)
        if market=='__vazio__': continue
        expected_series=normalized_weekly(c,year,market,cat)
        nf=native_query(c,'forecast_weekly.sql',year,market,cat).fetchdf()
        if list(pd.to_datetime(nf.semana))!=list(expected_series.index):
            raise ValueError('PRE01: calendário independente divergente: '+ctx)
        compare(cand,'PRE01','maior diferença semanal USD',ctx,
                (nf.receita.to_numpy(dtype=float)-expected_series.to_numpy(dtype=float)).__abs__().max(),0,'0.000001')
        metrics,future,folds,note=engine(nf)
        ref_scores,ref_folds=reference.compare_models(expected_series,len(expected_series))
        rid,sea='Ridge autorregressivo','Sazonal ingênuo (52 semanas)'
        models={rid:'ridge_recursive',sea:'seasonal_naive_52w'}
        for label,model in models.items():
            for key,col,rule,tol in [('wape','WAPE','PRE02',RATES),('mae_usd','MAE_usd','PRE03','0.01')]:
                compare(cand,rule,label+' '+key,ctx,metrics.loc[metrics.modelo.eq(label),col].iloc[0],ref_scores[model][key],tol)
            for pair in (v for v in ref_folds if v['model']==model):
                subset=folds.loc[folds.modelo.eq(label)&(folds.origem==pd.Timestamp(pair['origin']))]
                if len(subset)!=4: raise ValueError('PRE04: origem/horizonte faltante: '+ctx)
                compare(cand,'PRE04',label+' erro na origem '+pair['origin'],ctx,
                        subset.erro_absoluto.sum(),pair['absolute_error_sum'],'0.01')
        pred=reference.ridge_fit_predict(expected_series)
        base=expected_series.iloc[-52:-48].to_numpy()
        for i in range(4):
            compare(cand,'PRE04','ridge t+'+str(i+1),ctx,future.iloc[i].ridge_ar,pred[i],'0.01')
            compare(cand,'PRE04','sazonal t+'+str(i+1),ctx,future.iloc[i].sazonal_ingenua_52s,base[i],'0.01')
        if market!='Todos': continue
        card_file,model_file=captures[year]
        for f in (card_file,model_file): hashes[f.name]=digest(f)
        labels={'Receita líquida':'receita_liquida','Lucro bruto':'lucro_bruto','Margem bruta':'margem_bruta',
                'Pedidos':'pedidos','Ticket médio':'ticket_medio'}
        for label,(v,tol) in cards_from_capture(card_file,year).items():
            key=labels[label]; compare(render,METRICS[key][0],label,ctx,v,want[key],tol)
        for label,vals in scores_from_capture(model_file,year).items():
            for k,rule,tol in [('wape','PRE02',RATES),('mae_usd','PRE03','0.01')]:
                compare(render,rule,label+' '+k,ctx,vals[k],ref_scores[models[label]][k],tol)
    scenario_path=(folder/'cenario-5-10-15.txt') if folder else (ROOT/'outputs/verification/published-manual-scenario-5-10-15.txt')
    hashes[scenario_path.name]=digest(scenario_path)
    for metric,rule,tol,a,b in zip(('receita','lucro','margem','equilíbrio'),('SIM01','SIM03','SIM04','SIM05'),
            (50000,50000,D('.0005'),D('.0005')),screen_scenario(scenario_path),scenario_oracle(c),strict=True):
        compare(render,rule,metric,'2025/Todos/Todas;5/10/15',a,b,tol)
    return dict(snapshot=attrs,candidate=cand,screen=render,screen_sha256=hashes,
                cell_sha256={f.name:digest(f) for f in [NATIVE/'forecast_engine.py',NATIVE/'recibo.sql',NATIVE/'forecast_weekly.sql']},
                screen_kind='capturas fornecidas para prévia' if folder else 'capturas históricas; não certificam produção atual')
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--capture-dir',type=Path)
    p.add_argument('--release',action='store_true',help='Exige as cinco capturas reais exportadas da prévia para conferir os números nas tabelas/cartões.')
    p.add_argument('--output',type=Path,default=ROOT/'outputs/local/verification/native-audit.json')
    args=p.parse_args()
    out=args.output.resolve()
    if out.is_relative_to(ROOT) and not out.is_relative_to(ROOT/'outputs/local'):
        p.error('Gravar recibos somente em outputs/local ou em destino externo.')
    out.parent.mkdir(parents=True,exist_ok=True)
    try:
        if args.release and not args.capture_dir: raise ValueError('--release exige --capture-dir com as capturas da PRÉVIA.')
        with duckdb.connect() as c:
            c.execute('set threads=2'); report=run(c,args.capture_dir)
        missed=[a for a in report['candidate'] if not a['passed']]
        badscreen=[a for a in report['screen'] if not a['passed']]
        report.update(candidate_status='failed' if missed else 'passed',
                      screen_status='mismatch' if badscreen else 'matched',
                      verified_live=False,release_numbers_pass=bool(args.release and not missed and not badscreen))
        if not args.capture_dir and not known_archive(report):
            raise ValueError('Evidência histórica alterada, incompleta ou diferença não registrada. Não regrave os arquivos para fazer passar.')
        if args.release and any(h in ARCHIVED.values() for h in report['screen_sha256'].values()):
            report['release_numbers_pass']=False
            report['release_blocker']='Captura arquivada reutilizada. Gere as cinco saídas na prévia do commit em análise.'
        status=bool(missed or (args.capture_dir and badscreen) or (args.release and not report['release_numbers_pass']))
    except Exception as exc:
        report={'candidate_status':'failed','error':str(exc),'release_numbers_pass':False};status=True
    with tempfile.NamedTemporaryFile(mode='w',dir=out.parent,delete=False,encoding='utf-8') as fp:
        json.dump(report,fp,ensure_ascii=False,indent=2);fp.write('\n');tmp=Path(fp.name)
    tmp.replace(out)
    for kind in ('candidate','screen'):
        rows=report.get(kind,[]); print(f'{kind}: {sum(a["passed"] for a in rows)}/{len(rows)}')
        for a in rows:
            if not a['passed']: print('DIVERGÊNCIA',a)
    if 'error' in report: print('ERRO:',report['error'],file=sys.stderr)
    print(out);return int(status)
if __name__=='__main__': raise SystemExit(main())
