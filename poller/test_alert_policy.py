import json
import pathlib
import re
import unittest
from decimal import Decimal

from alert_rules import LOWER_LIMIT_C, UPPER_LIMIT_C, load_limits, outside_limits


class AlertPolicyTests(unittest.TestCase):
    def test_exact_boundaries_match_notification_policy(self):
        for value, alarm in [('-22.01', True), ('-22', True), ('-21.99', False),
                             ('-20', False), ('-18.01', False), ('-18', True), ('-17.99', True)]:
            self.assertEqual(outside_limits(Decimal(value)), alarm, value)

    def test_configuration_rejects_invalid_or_reversed_limits(self):
        for low, high in [('nan', '-18'), ('-22', 'inf'), ('-18', '-22'),
                          ('-20', '-20'), ('bad', '-18'), ('-1e101', '-18')]:
            with self.assertRaises(ValueError):
                load_limits({'TEMP_ALERT_LOW_C': low, 'TEMP_ALERT_HIGH_C': high})
        self.assertEqual(load_limits({'TEMP_ALERT_LOW_C': '-24', 'TEMP_ALERT_HIGH_C': '-16'}),
                         (Decimal('-24'), Decimal('-16')))

    def test_dashboard_queries_and_colours_use_same_limits_as_notifications(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        for path in (root / 'grafana/templates/dashboards').glob('*.tpl'):
            rendered = path.read_text(encoding='utf-8').replace('${TEMP_ALERT_LOW_C}', str(LOWER_LIMIT_C)).replace('${TEMP_ALERT_HIGH_C}', str(UPPER_LIMIT_C)).replace('${WATCHDOG_STALE_SECONDS}', '120')
            dashboard = json.loads(rendered)
            query_limits = set()
            coloured_cards = 0
            for panel in dashboard['panels']:
                defaults = panel['fieldConfig']['defaults']
                ranges = [m['options'] for m in defaults.get('mappings', []) if m['type'] == 'range']
                if ranges and defaults.get('unit') == 'celsius':
                    self.assertEqual(defaults['color']['fixedColor'], 'green')
                    self.assertEqual(Decimal(str(ranges[0]['to'])), LOWER_LIMIT_C)
                    self.assertEqual(Decimal(str(ranges[1]['from'])), UPPER_LIMIT_C)
                    self.assertTrue(all(m['result']['color'] == 'red' for m in ranges))
                    coloured_cards += 1
                for target in panel.get('targets', []):
                    for op, value in re.findall(r'r\._value (>=|<=) float\(v: (-?[0-9.]+)\)', target['query']):
                        query_limits.add((op, Decimal(value)))
                if panel['type'] == 'timeseries':
                    targets = {t['refId']: t['query'] for t in panel['targets']}
                    self.assertIn(f'_value: float(v: {UPPER_LIMIT_C})', targets['C'])
                    self.assertIn(f'_value: float(v: {LOWER_LIMIT_C})', targets['D'])
                    self.assertIn('upper_alarm_limit', targets['E'])
                    self.assertIn('lower_alarm_limit', targets['F'])
            self.assertEqual(query_limits, {('>=', UPPER_LIMIT_C), ('<=', LOWER_LIMIT_C)})
            self.assertGreaterEqual(coloured_cards, 2)

    def test_nondefault_limits_render_as_numbers_everywhere(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        for path in (root / 'grafana/templates/dashboards').glob('*.tpl'):
            rendered = path.read_text(encoding='utf-8').replace('${TEMP_ALERT_LOW_C}', '-24.5').replace('${TEMP_ALERT_HIGH_C}', '-16.5').replace('${WATCHDOG_STALE_SECONDS}', '120')
            dashboard = json.loads(rendered)
            self.assertIn('-24.5', dashboard['description'])
            self.assertIn('-16.5', dashboard['description'])
            for panel in dashboard['panels']:
                for mapping in panel['fieldConfig']['defaults'].get('mappings', []):
                    if mapping['type'] == 'range':
                        self.assertIsInstance(mapping['options']['from'], (float, int))
                        self.assertIsInstance(mapping['options']['to'], (float, int))


if __name__ == '__main__':
    unittest.main()
