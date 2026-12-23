"""Run with python -m unittest discover -s tests -p 'test_scenario_presentation.py'.

Exercise the checked-in Hex presentation helpers only. No Hex runtime, browser,
data-processing dependency or remote notebook is needed. Browser geometry and
a live Hex Run are separate acceptance checks.
"""
import ast
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
from types import SimpleNamespace
import unittest


ROOT = Path(__file__).resolve().parents[1]
COMPACT = ROOT / 'design' / 'compact'
SOURCE = (COMPACT / 'presentation.py').read_text(encoding='utf-8')


class Rendering(HTMLParser):
    def __init__(self, markup):
        super().__init__()
        self.nodes = []
        self.text = []
        self.feed(markup)

    def handle_starttag(self, tag, attrs):
        self.nodes.append((tag, dict(attrs)))

    def handle_data(self, data):
        self.text.append(data)


def presentation_helpers():
    # Keep actual formatter, escaping and output markup; no plotting is needed
    # to check that the supplied scenario message appears intact and once.
    names = {'_dc_doc', '_dc_card', '_dc_num', '_dc_details',
             '_dc_scenario_header', '_dc_scenario_plots', '_dc_overview'}
    nodes = [n for n in ast.parse(SOURCE).body
             if (isinstance(n, ast.FunctionDef) and n.name in names)
             or (isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
                 and n.targets[0].id == '_dc_css')]
    space = {'_dc_HTML': str, '_dc_e': escape, '_dc_plot': lambda *args: '<figure></figure>'}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), 'presentation.py', 'exec'), space)
    return space


class ScenarioPresentationTests(unittest.TestCase):
    def test_native_cell_contains_the_canonical_helpers(self):
        self.assertTrue((COMPACT / 'introduction.py').read_text(encoding='utf-8').endswith(SOURCE),
                        'Refresh the compact helper block in the Hex introduction cell.')

    def test_numeric_card_uses_existing_result_and_responsive_css(self):
        functions = presentation_helpers()
        checks = json.loads((ROOT / 'outputs/verification/decision-checks.json').read_text(encoding='utf-8'))
        case = checks['scenario_cases'][1]
        sales, profit = float(case['net_sales_usd']), float(case['gross_profit_usd'])
        row = SimpleNamespace(receita_liquida_cenario=sales, lucro_bruto_cenario=profit,
                              margem_cenario=profit/sales, uplift_necessario=float(case['required_volume_uplift']))
        rendered = Rendering(functions['_dc_scenario_header'](SimpleNamespace(iloc=[row]), 'Verificação independente'))
        cards = [a for t,a in rendered.nodes if t=='article' and a.get('class')=='dc-card']
        groups = [a for t,a in rendered.nodes if 'dc-scenario-kpis' in a.get('class','').split()]
        self.assertEqual(len(cards), 4)
        self.assertEqual(len(groups), 1)
        self.assertNotIn('style', groups[0])  # an inline 4-column override broke mobile
        self.assertIn('US$ 327,7 mi', rendered.text)
        self.assertIn('20,1%', rendered.text)
        self.assertIn('repeat(2,minmax(0,1fr))', functions['_dc_css'])

    def test_empty_overview_has_a_decision_and_checkable_rules_without_plots(self):
        funcs = presentation_helpers()
        frame = SimpleNamespace(empty=True)
        rendered = Rendering(funcs['_dc_overview'](frame, None, None, 2025, 'Recorte vazio', ''))
        self.assertIn('Nenhuma venda neste recorte.', rendered.text)
        self.assertIn(('h2', {}), rendered.nodes)
        self.assertTrue(any('regra-fin06' in a.get('href', '') for t,a in rendered.nodes if t=='a'))

    def test_verdict_is_a_heading_and_uses_the_existing_escaped_message_once(self):
        baseline = 'A premissa < limite & cenário ainda hipotético.'
        rendered = Rendering(presentation_helpers()['_dc_scenario_plots'](None, None, '**'+baseline+'**'))
        self.assertIn(('section', {'class':'dc-note dc-scenario-verdict', 'aria-label':'Decisão do cenário'}), rendered.nodes)
        self.assertIn(('h3', {}), rendered.nodes)
        self.assertEqual(rendered.text.count(baseline), 1)
        self.assertIn('O volume assumido preserva o lucro bruto?', rendered.text)


if __name__ == '__main__':
    unittest.main()
