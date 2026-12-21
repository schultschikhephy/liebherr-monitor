import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from callmebot_alert import create_alerts
from settings import main, notification_settings, runtime_settings, validate_service_settings
from slack_alert import TemperatureAlerts
from watchdog import Watchdog


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.env = {'LIEBHERR_API_URL': 'http://example.invalid:8080',
                    'INFLUX_URL': 'http://influxdb:8086', 'INFLUX_ORG': 'lh',
                    'INFLUX_BUCKET': 'fridge', 'INFLUX_TOKEN': 'fake-db-secret',
                    'SLACK_WEBHOOK_URL': 'https://hooks.slack.com/services/TEST/TEST/TEST',
                    'CALLMEBOT_PHONE': '+43123456789', 'CALLMEBOT_API_KEY': 'fake-phone-secret'}

    def test_defaults_match_existing_behavior(self):
        config = validate_service_settings(self.env)
        self.assertEqual(config.poll_interval, 15)
        self.assertEqual(config.door_open_seconds, 60)
        self.assertEqual(config.door_max_gap_seconds, 60)
        self.assertEqual(config.watchdog_stale_seconds, 120)

    def test_slow_polling_adjusts_door_continuity_window(self):
        config = runtime_settings({**self.env, 'POLL_INTERVAL': '60'})
        self.assertEqual(config.door_max_gap_seconds, 240)

    def test_nondefault_timings_and_explicit_gap(self):
        config = runtime_settings({**self.env, 'POLL_INTERVAL': '10', 'DOOR_OPEN_SECONDS': '45',
                                   'DOOR_MAX_GAP_SECONDS': '90', 'WATCHDOG_STALE_SECONDS': '180',
                                   'WATCHDOG_INTERVAL_SECONDS': '20'})
        self.assertEqual(config.door_open_seconds, 45)
        self.assertEqual(config.door_max_gap_seconds, 90)
        self.assertEqual(config.watchdog_interval_seconds, 20)

    def test_bad_values_and_inconsistent_intervals_are_rejected(self):
        for key in ['POLL_INTERVAL', 'DOOR_OPEN_SECONDS', 'DOOR_MAX_GAP_SECONDS']:
            for value in ['0', '-1', '1.5', 'nan', '']:
                if key == 'DOOR_MAX_GAP_SECONDS' and value == '':
                    continue
                with self.assertRaises(ValueError, msg=(key, value)):
                    runtime_settings({**self.env, key: value})
        for overrides in [{'WATCHDOG_STALE_SECONDS': '15'}, {'WATCHDOG_INTERVAL_SECONDS': '120'},
                          {'DOOR_MAX_GAP_SECONDS': '10'}, {'WATCHDOG_STALE_SECONDS': 'inf'},
                          {'WATCHDOG_INTERVAL_SECONDS': 'nan'}]:
            with self.assertRaises(ValueError):
                runtime_settings({**self.env, **overrides})

    def test_invalid_destinations_do_not_echo_secret_values(self):
        for key, value in [('SLACK_WEBHOOK_URL', 'http://evil.invalid/fake-sensitive-secret'),
                           ('SLACK_WEBHOOK_URL', 'https://hooks.slack.com:bad/services/fake-sensitive-secret'),
                           ('CALLMEBOT_PHONE', 'fake-sensitive-secret'), ('CALLMEBOT_API_KEY', '')]:
            with self.assertRaises(ValueError) as caught:
                notification_settings({**self.env, key: value})
            self.assertNotIn('fake-sensitive-secret', str(caught.exception))

    def test_service_roles_require_only_their_own_connections(self):
        for key in ['LIEBHERR_API_URL', 'INFLUX_URL', 'INFLUX_TOKEN']:
            with self.assertRaises(ValueError):
                validate_service_settings({**self.env, key: ''})
        external = {key: value for key, value in self.env.items() if not key.startswith('INFLUX')}
        external.pop('LIEBHERR_API_URL')
        external['MONITOR_URL'] = 'http://example.invalid:3000/api/health'
        validate_service_settings(external, 'http')

    def test_check_command_redacts_credentials_and_does_not_send(self):
        output = io.StringIO()
        with patch.dict(os.environ, self.env, clear=True), patch('sys.argv', ['settings.py', '--check']), redirect_stdout(output):
            self.assertEqual(main(), 0)
        for secret in [self.env['INFLUX_TOKEN'], self.env['SLACK_WEBHOOK_URL'],
                       self.env['CALLMEBOT_PHONE'], self.env['CALLMEBOT_API_KEY']]:
            self.assertNotIn(secret, output.getvalue())
        self.assertIn('door open > 60s', output.getvalue())


class ConfiguredAlertTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'slack.json'
        self.now = 10000
        self.sent = []

    def test_custom_door_delay_applies_to_both_channels_at_exact_boundary(self):
        env = {'DOOR_OPEN_SECONDS': '30', 'POLL_INTERVAL': '10',
               'CALLMEBOT_PHONE': '+43123456789', 'CALLMEBOT_API_KEY': 'fake-key',
               'CALLMEBOT_STATE_DIR': self.directory.name}
        with patch.dict(os.environ, {'DOOR_OPEN_SECONDS': '30', 'POLL_INTERVAL': '10'}):
            slack = TemperatureAlerts('fake', self.path, clock=lambda: self.now,
                                      sender=lambda target, text: self.sent.append(text))
            whatsapp = create_alerts(env)
        whatsapp.clock = lambda: self.now
        with patch('callmebot_alert.post_message') as send:
            for seconds in [0, 10, 20, 30]:
                self.now = 10000 + seconds
                for alert in [slack, whatsapp]:
                    alert.observe(-20, 'model', 'serial', door=1)
            self.assertEqual(self.sent, [])
            send.assert_not_called()
            self.now += 1
            for alert in [slack, whatsapp]:
                alert.observe(-20, 'model', 'serial', door=1)
            self.assertEqual(len(self.sent), 1)
            send.assert_called_once()

    def test_slow_polling_does_not_keep_resetting_door_timer(self):
        with patch.dict(os.environ, {'POLL_INTERVAL': '60'}):
            alert = TemperatureAlerts('fake', self.path, clock=lambda: self.now,
                                      sender=lambda target, text: self.sent.append(text))
        alert.observe(-20, 'model', 'serial', door=1)
        self.now += 60.1
        alert.observe(-20, 'model', 'serial', door=1)
        self.assertEqual(len(self.sent), 1)

    def test_slack_recipient_change_starts_independent_incident_tracking(self):
        for target in ['first-webhook', 'second-webhook']:
            alert = TemperatureAlerts(target, self.path,
                                      sender=lambda target, text: self.sent.append((target, text)))
            alert.observe(-18, 'model', 'serial')
            alert.observe(-18, 'model', 'serial')
        self.assertEqual([target for target, text in self.sent], ['first-webhook', 'second-webhook'])
        self.assertNotIn('second-webhook', self.path.read_text())

    def test_existing_slack_incident_survives_routing_upgrade(self):
        self.path.write_text(json.dumps({'serial': 'serial', 'temperature_alarm_sent': True}))
        alert = TemperatureAlerts('fake', self.path, sender=lambda target, text: self.sent.append(text))
        alert.observe(-18, 'model', 'serial')
        self.assertEqual(self.sent, [])
        self.assertTrue(alert.state.get('recipient_id'))

    def test_invalid_state_type_stays_disabled_during_routing_upgrade(self):
        self.path.write_text('[]')
        alert = TemperatureAlerts('fake', self.path, sender=lambda target, text: self.sent.append(text))
        alert.observe(-18, 'model', 'serial')
        self.assertTrue(alert.blocked)
        self.assertEqual(self.sent, [])

    def test_existing_watchdog_flag_migrates_without_duplicate_alarm(self):
        self.path.write_text(json.dumps({'first_started': 10000, 'last_sample': 10000,
                                        'notified': {'Slack': True}}))
        watcher = Watchdog(lambda: 10000, {'Slack-new-route': self.sent.append}, self.path,
                           clock=lambda: 10120)
        watcher.step()
        self.assertEqual(self.sent, [])
        self.assertTrue(watcher.state['notified']['Slack-new-route'])


if __name__ == '__main__':
    unittest.main()
