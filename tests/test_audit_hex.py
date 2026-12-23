import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch
import duckdb
import numpy as np
import pandas as pd

from tools import audit_hex as audit

class EarningFixtures(unittest.TestCase):
    """Expected values hand-calculated, independent of both queries; dates and multi-line keys matter."""
    def test_receipt_rejects_bad_grain_or_price_and_kills_proven_mutations(self):
        with tempfile.TemporaryDirectory() as temp, duckdb.connect() as c:
            def save(name, frame):
                c.register('buf',frame); c.execute('COPY buf TO ? (FORMAT PARQUET)',[str(Path(temp)/f'{name}.parquet')]);c.unregister('buf')
            cust=pd.DataFrame(dict(CustomerKey=[1],CountryFull=['BR']));prod=pd.DataFrame(dict(ProductKey=[1,2],CategoryName=['A','B']))
            cols=['OrderKey','ProductKey','OrderDate','Quantity','UnitPrice','NetPrice','UnitCost']
            raw=pd.DataFrame([(10,1,'2023-12-31',1,999,999,1),(11,1,'2024-01-01',2,100,90,40),
                              (11,2,'2024-01-01',1,50,40,10),(12,2,'2024-12-31',1,30,30,20),
                              (13,1,'2025-01-01',1,999,999,1)],columns=cols)
            raw['CustomerKey']=1;raw['OrderDate']=pd.to_datetime(raw.OrderDate)
            save('customer',cust);save('product',prod);save('sales',raw)
            with patch.object(audit,'DATA',Path(temp)):
                native=(audit.NATIVE/'recibo.sql').read_text()
                q=lambda: audit.values(audit.native_query(c,'recibo.sql',2024,'Todos','Todas'))
                got=q();self.assertEqual([got[x] for x in ('linhas','pedidos','unidades','receita_bruta','descontos','receita_liquida','cpv','lucro_bruto','ticket_medio')],[3,2,4,280,30,250,110,140,125])
                self.assertAlmostEqual(got['margem_bruta'],.56)
                # Change the actual query and execute it; merely checking the comparator in isolation is insufficient.
                bad=[('count(DISTINCT OrderKey)','count(OrderKey)','pedidos','FIN07',2),
                     ('sum(Quantity * NetPrice)','sum(Quantity * UnitPrice)','receita_liquida','FIN02',250),
                     ('sum(Quantity * UnitCost)','sum(UnitCost)','cpv','FIN04',110)]
                for src,dst,k,rule,expected in bad:
                    with self.subTest(rule=rule),patch.object(Path,'read_text',return_value=native.replace(src,dst)):
                        mutated=q(); witness=[];audit.compare(witness,rule,k,'fixture',mutated[k],expected,0)
                        self.assertFalse(witness[0]['passed'])
                for col,invalid in [('Quantity',0),('Quantity',-1),('UnitCost',-1),('NetPrice',101),('NetPrice',None)]:
                    with self.subTest(col=col,invalid=invalid):
                        corrupt=raw.copy();corrupt.loc[1,col]=invalid;save('sales',corrupt)
                        with self.assertRaisesRegex(duckdb.Error,'Valores de item inválidos'): q()

class ForecastTrust(unittest.TestCase):
    def test_no_future_truth_in_any_of_four_steps_of_origin(self):
        fun=runpy.run_path(str(audit.NATIVE/'forecast_engine.py'))['margem_validar_previsao']
        hist=pd.DataFrame({'semana':pd.date_range('2020-01-06',periods=130,freq='W-MON'),
                          'receita':100.+10*np.sin(np.arange(130)/7)})
        _,_,before,_=fun(hist)
        changed=hist.copy();changed.loc[106:109,'receita']+=1e6
        _,_,after,_=fun(changed)
        old=before.loc[before.origem.eq(before.origem.min())]
        new=after.loc[after.origem.eq(after.origem.min())]
        np.testing.assert_array_equal(old.previsto.to_numpy(),new.previsto.to_numpy())
        self.assertTrue((new.real-old.real>999999).all())
        self.assertTrue((old.semana>old.origem).all())
        self.assertEqual(set(old.passo),{1,2,3,4})
        self.assertTrue(fun(hist.iloc[:65])[0].empty)
        zeros=hist.assign(receita=0.)
        self.assertTrue(fun(zeros)[0].empty and fun(zeros)[1].empty)
        with self.assertRaisesRegex(ValueError,'lacunas'):fun(hist.drop(index=20))
        with self.assertRaisesRegex(ValueError,'inválida'):fun(hist.assign(receita=-1))

    def test_historical_numeric_divergence_is_real_and_cannot_pass_release(self):
        for year in [2024,2025]:
            path=audit.historical_captures()[year][1]
            captured=audit.scores_from_capture(path,year)['Ridge autorregressivo']['wape']
            witness=[];audit.compare(witness,'PRE02','ridge',str(year),captured,
                                     {2024:'0.1918077359513339',2025:'0.0868303920379314'}[year],audit.RATES)
            self.assertFalse(witness[0]['passed'])
        with tempfile.TemporaryDirectory() as temp:
            dest=Path(temp)/'report.json';dest.write_text('{"release_numbers_pass":true}')
            with patch('sys.argv',['audit','--release','--output',str(dest)]):
                self.assertEqual(audit.main(),1)
            import json
            self.assertFalse(json.loads(dest.read_text())['release_numbers_pass'])

class RankingAndScenario(unittest.TestCase):
    def test_ranking_is_single_dimension_signed_and_magnitude_not_turnover(self):
        with duckdb.connect() as c:
            c.execute("""create table contribuicoes as
            select * from (values ('Categoria','A',-40,500,40),('Categoria','B',40,400,30),
            ('Categoria','D',2,100000,2),('Categoria','C',null,0,1),('Mercado','Brasil',900,5,70))
            t(dimensao,item,delta_lucro_bruto,delta_receita,delta_margem_pb)""")
            sql=(audit.NATIVE/'prioridades.sql').read_text().replace('{{ lente_prioridade }}',"'Categoria'")
            rows=c.execute(sql).fetchall()
            self.assertEqual([(a[0],a[-1]) for a in rows],[('A','Perda'),('B','Ganho'),('D','Ganho')])
            mutant=sql.replace('abs(delta_lucro_bruto) DESC','delta_receita DESC')
            self.assertNotEqual(c.execute(mutant).fetchall(),rows)

    def test_scenario_oracle_linewise_and_display_rounding(self):
        with duckdb.connect() as c:
            c.execute("CREATE TABLE orders(OrderKey INTEGER,DT DATE); INSERT INTO orders VALUES (1,DATE '2025-01-01'),(2,DATE '2024-12-31')")
            c.execute("CREATE TABLE orderrows(OrderKey INTEGER, Quantity INTEGER,NetPrice DECIMAL(10,2),UnitCost DECIMAL(10,2)); INSERT INTO orderrows VALUES (1,2,100,40),(1,1,50,20),(2,5,999,999)")
            # Base net=250, cost=100. New net=273.125, cost=126.5, GP=146.625.
            a=audit.scenario_oracle(c)
            self.assertEqual(a[0],audit.D('273.125'))
            self.assertEqual(a[1],audit.D('146.625'))
            self.assertEqual(a[3],audit.D(150)/audit.D('127.5')-1)
            # Swapping assumed volume into discount creates a visibly wrong scenario.
            mutant_net=audit.D(250)*(1-audit.D('.15'))*(1+audit.D('.05'))
            checks=[];audit.compare(checks,'SIM01','receita','manual',mutant_net,a[0],'0.01')
            self.assertFalse(checks[0]['passed'])
