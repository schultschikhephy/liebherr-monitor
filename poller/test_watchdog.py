import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

from watchdog import InfluxSource, Watchdog, http_source, notification_senders, positive_seconds


class WatchdogTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "health.json"
        self.now = 10000
        self.sample_time = self.now
        self.messages = {"Slack": [], "WhatsApp": []}
        self.senders = {name: output.append for name, output in self.messages.items()}
        self.watcher = self.create()

    def create(self, source=None, mode="data"):
        return Watchdog(source or (lambda: self.sample_time), self.senders,
                        self.path, clock=lambda: self.now, mode=mode)

    def test_exact_missing_data_boundary_and_no_repeat(self):
        self.assertEqual(self.watcher.step(), "healthy")
        self.now += 119
        self.watcher.step()
        self.assertEqual(self.messages["Slack"], [])
        self.now += 1
        self.assertEqual(self.watcher.step(), "unavailable")
        self.now += 300
        self.watcher.step()
        for output in self.messages.values():
            self.assertEqual(len(output), 1)
            self.assertIn("MONITORING ALARM", output[0])

    def test_health_report_distinguishes_fresh_failed_check_and_stale(self):
        reports = []
        self.watcher.reporter = reports.append
        self.watcher.step()
        self.sample_time = None
        self.now += 15
        self.watcher.step()
        self.now += 105
        self.watcher.step()
        self.assertEqual([r["status"] for r in reports], ["healthy", "waiting", "unavailable"])
        self.assertEqual([r["source_ok"] for r in reports], [True, False, False])
        self.assertEqual([r["sample_age_seconds"] for r in reports], [0.0, 15.0, 120.0])
        self.assertEqual(set(reports[0]), {"checked_at", "status", "source_ok", "sample_age_seconds"})

    def test_empty_database_health_report_does_not_invent_last_sample(self):
        reports = []
        self.watcher.reporter = reports.append
        self.sample_time = None
        self.watcher.step()
        self.assertEqual(reports[0]["sample_age_seconds"], -1.0)
        self.assertEqual(reports[0]["status"], "waiting")

    def test_readonly_check_never_publishes_heartbeat(self):
        reporter = MagicMock()
        self.watcher.reporter = reporter
        self.assertEqual(self.watcher.step(notify=False), "healthy")
        reporter.assert_not_called()
        self.assertFalse(self.path.exists())

    def test_failed_health_write_does_not_prevent_alarm_or_recovery(self):
        def fail(_report):
            raise RuntimeError("secret-health-write-token")
        self.watcher.reporter = fail
        self.now += 120
        with patch("builtins.print") as output:
            self.watcher.step()
            self.sample_time = self.now
            self.watcher.step()
        self.assertNotIn("secret-health-write-token", str(output.call_args_list))
        for messages in self.messages.values():
            self.assertEqual(len(messages), 2)
            self.assertIn("MONITORING ALARM", messages[0])
            self.assertIn("MONITORING RESTORED", messages[1])

    def test_recovery_once_and_rearm_without_cooldown(self):
        self.now += 120
        self.watcher.step()
        self.now += 15
        self.sample_time = self.now
        self.watcher.step()
        self.watcher.step()
        self.now += 120
        self.watcher.step()
        for output in self.messages.values():
            self.assertEqual(len(output), 3)
            self.assertIn("RESTORED", output[1])

    def test_restart_preserves_outage_and_recovery_delivery(self):
        self.now += 120
        self.watcher.step()
        self.watcher = self.create()
        self.watcher.step()
        self.assertEqual(len(self.messages["Slack"]), 1)
        self.sample_time = self.now
        self.watcher.step()
        self.watcher = self.create()
        self.watcher.step()
        self.assertEqual(len(self.messages["Slack"]), 2)

    def test_new_empty_database_gets_startup_grace_without_false_recovery(self):
        self.sample_time = None
        self.watcher.step()
        self.now += 119
        self.watcher.step()
        self.assertEqual(self.messages["Slack"], [])
        self.sample_time = self.now
        self.watcher.step()
        self.assertEqual(self.messages["Slack"], [])

    def test_empty_database_alarm_and_grace_survive_restart(self):
        self.sample_time = None
        self.watcher.step()
        self.now += 100
        self.watcher = self.create()
        self.now += 20
        self.watcher.step()
        self.assertEqual(len(self.messages["Slack"]), 1)

    def test_query_failure_is_detected_and_does_not_expose_secret(self):
        def fail():
            raise RuntimeError("secret-token")
        self.watcher.step()
        self.watcher.source = fail
        self.now += 120
        with patch("builtins.print") as output:
            self.watcher.step()
        self.assertNotIn("secret-token", str(output.call_args_list))
        self.assertEqual(len(self.messages["WhatsApp"]), 1)
        self.watcher.source = lambda: self.now
        self.watcher.step()
        self.assertIn("RESTORED", self.messages["Slack"][-1])

    def test_failed_channel_retries_without_duplicating_successful_channel(self):
        def fail(_text):
            raise RuntimeError("secret-token")
        self.senders["WhatsApp"] = fail
        self.now += 120
        self.watcher.step()
        self.watcher.step()
        self.assertEqual(len(self.messages["Slack"]), 1)
        self.senders["WhatsApp"] = self.messages["WhatsApp"].append
        self.watcher.step()
        self.assertEqual(len(self.messages["WhatsApp"]), 1)
        self.assertEqual(len(self.messages["Slack"]), 1)

    def test_failed_alarm_does_not_produce_spurious_recovery(self):
        def fail(_text):
            raise RuntimeError("failed")
        self.senders["WhatsApp"] = fail
        self.now += 120
        self.watcher.step()
        self.senders["WhatsApp"] = self.messages["WhatsApp"].append
        self.sample_time = self.now
        self.watcher.step()
        self.assertEqual(self.messages["WhatsApp"], [])
        self.assertEqual(len(self.messages["Slack"]), 2)

    def test_check_only_never_sends_or_writes(self):
        self.now += 120
        self.assertEqual(self.watcher.step(notify=False), "unavailable")
        self.assertFalse(self.path.exists())
        self.assertEqual(self.messages["Slack"], [])

    def test_corrupt_state_does_not_reset_incident(self):
        self.path.write_text("invalid json")
        with self.assertRaises(RuntimeError):
            self.create()

    def test_unwritable_state_prevents_sending(self):
        self.now += 120
        with patch.object(self.watcher, "save", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                self.watcher.step()
        self.assertEqual(self.messages["Slack"], [])

    def test_invalid_future_samples_do_not_keep_monitor_healthy(self):
        self.sample_time = float("nan")
        self.watcher.step()
        self.now += 120
        self.sample_time = self.now + 1000
        self.assertEqual(self.watcher.step(), "unavailable")

    def test_server_outage_and_recovery_text(self):
        self.watcher = self.create(mode="http")
        self.sample_time = None
        self.watcher.step()
        self.now += 120
        self.watcher.step()
        self.assertIn("Server health checks", self.messages["Slack"][0])
        self.sample_time = self.now
        self.watcher.step()
        self.assertIn("server health endpoint", self.messages["Slack"][1])


class SourceTests(unittest.TestCase):
    def test_influx_source_uses_latest_valid_stored_sample(self):
        def record(value, timestamp):
            result = MagicMock()
            result.get_value.return_value = value
            result.get_time.return_value = datetime.fromtimestamp(timestamp, timezone.utc)
            return result
        client = MagicMock()
        table = MagicMock()
        table.records = [record(-20, 100), record(float("nan"), 300), record(-19, 200)]
        client.query_api().query.return_value = [table]
        self.assertEqual(InfluxSource(client, 'fridge"test')(), 200)
        query = client.query_api().query.call_args.args[0]
        self.assertIn('fridge\\"test', query)
        self.assertIn('r.zone == "0"', query)
        client.query_api().query.return_value = []
        self.assertIsNone(InfluxSource(client, "fridge")())

    @patch("watchdog.urlopen")
    def test_remote_health_requires_ok_database(self, open_url):
        response = MagicMock()
        response.__enter__.return_value = response
        response.status = 200
        response.read.return_value = b'{"database":"ok"}'
        open_url.return_value = response
        source = http_source("http://example.invalid:3000/api/health", lambda: 123)
        self.assertEqual(source(), 123)
        response.read.return_value = b'{"database":"failing"}'
        self.assertIsNone(source())

    @patch("watchdog.post_webhook")
    @patch("watchdog.post_message")
    def test_both_channels_are_wired_independently(self, whatsapp, slack):
        senders = notification_senders({"SLACK_WEBHOOK_URL": "https://hooks.slack.com/services/TEST/TEST/TEST",
                                       "CALLMEBOT_PHONE": "+43123456789",
                                       "CALLMEBOT_API_KEY": "fake-key"})
        for send in senders.values():
            send("test")
        slack.assert_called_once_with("https://hooks.slack.com/services/TEST/TEST/TEST", "test")
        whatsapp.assert_called_once_with("+43123456789", "fake-key", "test")

    def test_intervals_and_required_channels(self):
        for value in [0, -1, "nan", "inf"]:
            with self.assertRaises(ValueError):
                positive_seconds(value)
        with self.assertRaises(ValueError):
            notification_senders({})


if __name__ == "__main__":
    unittest.main()
