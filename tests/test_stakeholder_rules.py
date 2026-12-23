from pathlib import Path
import runpy
import subprocess
import sys
import unittest

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "design/native"

def load(name):
    return runpy.run_path(str(NATIVE / name))

class NativeRules(unittest.TestCase):
    def test_all_displayed_families_and_definitions(self):
        f = load('rules.py')['regras_marginops']
        self.assertTrue(f['ID'].is_unique)
        self.assertFalse(f.isna().any().any())
        self.assertTrue((f.map(lambda v: len(str(v).strip()) > 0)).all().all())
        required = {'FIN01','FIN02','FIN03','FIN04','FIN05','FIN06','FIN07','FIN08','FIN09',
                    'DRV01','DRV02','DRV03','COO01','COO02','COO03','COO04','PRE01','PRE02',
                    'PRE03','PRE04','SIM01','SIM02','SIM03','SIM04','SIM05','SIM06','DIM01','DIM02','DIM03'}
        self.assertTrue(required <= set(f.ID))

    def test_github_guide_matches_native_source(self):
        r=subprocess.run([sys.executable,'tools/render_rules.py','--check'],cwd=ROOT)
        self.assertEqual(r.returncode,0)

    def test_applied_scope_raw_parquets(self):
        c=duckdb.connect()
        for t in ['sales','product','customer']:
            c.read_parquet(str(ROOT/'data/published'/f'{t}.parquet')).create_view(t)
        sql=(NATIVE/'recibo.sql').read_text()
        for year,market,cat,expected in [
            (2025,'Todos','Todas',(388544,161802,299946187.09960,131862649.08000)),
            (2024,'Germany','Computers',(None,9291,14846354.65830,6526458.35000)),
            (2025,'__ausente__','Todas',(0,0,0,0)),
        ]:
            for name in ['ano','mercado','categoria','caminho_vendas_conf','caminho_clientes_conf','caminho_produtos_conf']:
                sql=sql.replace('{{ '+name+' }}','$'+name)
            r=c.execute(sql,dict(ano=year,mercado=market,categoria=cat,caminho_vendas_conf=str(ROOT/'data/published/sales.parquet'),caminho_clientes_conf=str(ROOT/'data/published/customer.parquet'),caminho_produtos_conf=str(ROOT/'data/published/product.parquet'))).fetchdf().iloc[0]
            n,order,net,cogs=expected
            if n is not None: self.assertEqual(r.linhas,n)
            self.assertEqual(r.pedidos,order)
            self.assertAlmostEqual(r.receita_liquida,net,places=4)
            self.assertAlmostEqual(r.cpv,cogs,places=4)
            self.assertAlmostEqual(r.lucro_bruto,net-cogs,places=4)
            if n==0: self.assertTrue(pd.isna(r.margem_bruta) and pd.isna(r.ticket_medio))
            else:
                self.assertAlmostEqual(r.margem_bruta,(net-cogs)/net,places=8)
                self.assertAlmostEqual(r.ticket_medio,net/order,places=6)
        c.close()

class NativeDecisionTests(unittest.TestCase):
    def test_snapshot_paths_match_all_three_files(self):
        import os
        prior=os.getcwd()
        try:
            os.chdir(ROOT)
            paths=load('snapshot_paths.py')
        finally: os.chdir(prior)
        for var,table in [('vendas','sales'),('clientes','customer'),('produtos','product')]:
            self.assertEqual(Path(paths[f'caminho_{var}_conf']),ROOT/f'data/published/{table}.parquet')

    def test_catalogue_navigation_reacts_without_stale_rule(self):
        native=load('rules.py')
        chosen=runpy.run_path(str(NATIVE/'select_rule.py'),init_globals=dict(**native,grupo_regra='Clientes'))
        self.assertEqual(len(chosen['opcoes_regra']),4)
        for selected,expected in [(chosen['opcoes_regra'][2],'COO03'),('SIM01 · Outra aba','Selecione')]:
            card=runpy.run_path(str(NATIVE/'rule_card.py'),init_globals=dict(**chosen,regra_escolhida=selected))['ficha_regra']
            self.assertIn(expected,str(card['Definição'].tolist()))

    def test_raw_witness_reconciles_decision_and_category(self):
        import sys
        sys.path.insert(0,str(ROOT/'tools'))
        from verify_decisions import scenario
        decidir=load('decision.py')['construir_decisao_marginops']
        c=duckdb.connect()
        for nome in ('sales','product','customer'):
            c.read_parquet(str(ROOT/'data/published'/f'{nome}.parquet')).create_view(nome)
        # Build the KPI/driver structures as the app exposes them, directly from the parquet.
        money=c.execute("""SELECT year(OrderDate) y, sum((NetPrice-UnitCost)*Quantity) profit,
                 sum(NetPrice*Quantity) net, sum(UnitCost*Quantity) cost, count(distinct OrderKey) n
                 FROM sales WHERE year(OrderDate) IN (2024,2025) GROUP BY 1 ORDER BY 1""").fetchall()
        _,old,oldnet,_,_=money[0];_,gp,net,cost,n=money[1]
        k=pd.DataFrame([dict(lucro_bruto=gp,lucro_bruto_ant=old,receita_liquida=net,
                             pedidos=n,ticket_medio=net/n,margem_bruta=gp/net,margem_bruta_ant=old/oldnet)])
        lens=c.execute("""SELECT 'Categoria' AS dimensao,CategoryName AS item,
                sum((CASE WHEN year(OrderDate)=2025 THEN 1 ELSE -1 END)*Quantity*(NetPrice-UnitCost)) AS delta_lucro_bruto,
                sum((CASE WHEN year(OrderDate)=2025 THEN 1 ELSE -1 END)*Quantity*NetPrice) AS delta_receita,
                NULL::DOUBLE AS delta_margem_pb
                FROM sales JOIN product USING(ProductKey) WHERE year(OrderDate) IN (2024,2025) GROUP BY 1,2""").fetchdf()
        c.register('contribuicoes',lens)
        rank=c.execute((NATIVE/'prioridades.sql').read_text().replace('{{ lente_prioridade }}','$lente'),
                       {'lente':'Categoria'}).fetchdf()
        self.assertEqual(rank.iloc[0].segmento,'TV and Video')
        self.assertAlmostEqual(rank.iloc[0].variacao_lucro_usd,-8486811.9253,places=4)
        sql=(NATIVE/'recibo.sql').read_text()
        import re
        qs=re.sub(r'\{\{ (\w+) \}\}',r'$\1',sql)
        paths=dict(caminho_vendas_conf=str(ROOT/'data/published/sales.parquet'),
                   caminho_clientes_conf=str(ROOT/'data/published/customer.parquet'),caminho_produtos_conf=str(ROOT/'data/published/product.parquet'))
        recibo=c.execute(qs,dict(ano=2025,mercado='Todos',categoria='Todas',**paths)).fetchdf()
        sc=scenario(net,cost,5,10,15)
        sim=pd.DataFrame([dict(lucro_bruto_cenario=sc['gross_profit_usd'],uplift_necessario=sc['required_volume_uplift'])])
        out=decidir(k,lens,sim,'2025 · Todos · Todas',recibo)
        self.assertEqual(len(out),3)
        text=' '.join(out['Leitura do recorte'])
        for expected in ('13.604.155,56','TV and Video','Não preserva','7.198.579,70'):
            self.assertIn(expected,text)
        self.assertIn('20,15',out.iloc[-1]['Próximo passo'])
        invalid=recibo.copy();invalid['pedidos']+=1
        with self.assertRaisesRegex(ValueError,'não confere: pedidos'): decidir(k,lens,sim,'2025',invalid)
        vazio=c.execute(qs,dict(ano=2025,mercado='sem vendedor',categoria='Todas',**paths)).fetchdf()
        sem=decidir(pd.DataFrame(),pd.DataFrame(),pd.DataFrame(),'Vazio',vazio)
        self.assertIn('Nenhum item',sem.iloc[0]['Leitura do recorte'])
        c.close()
