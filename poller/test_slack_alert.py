import json
import tempfile
import unittest
from pathlib import Path
from slack_alert import TemperatureAlerts


class AlertTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "state.json"
        self.now = 10000
        self.sent = []
        self.alert = self.new_alert()

    def new_alert(self, sender=None):
        return TemperatureAlerts("fake-webhook", self.path, lambda: self.now,
                                 sender or (lambda url, text: self.sent.append(text)))

    def sample(self, temperature):
        self.alert.observe(temperature, "test model", "test serial")

    def test_exact_threshold_both_directions(self):
        self.sample(-20)
        self.assertEqual(self.sent, [])
        self.sample(-18)
        self.assertEqual(len(self.sent), 1)
        self.now += 600
        self.sample(-20)
        self.assertEqual(len(self.sent), 2)

    def test_small_and_invalid_changes_do_not_alert(self):
        for value in [-20, None, "NaN", "Infinity", -19.95, -19.9]:
            self.sample(value)
        self.assertEqual(self.sent, [])

    def test_recovery_is_immediate_and_survives_restart(self):
        self.sample(-20)
        self.sample(-18)
        self.alert = self.new_alert()
        self.now += 15
        self.sample(-20)
        self.assertEqual(len(self.sent), 2)
        self.assertIn("returned to normal", self.sent[1])
        self.alert = self.new_alert()
        self.sample(-20)
        self.assertEqual(len(self.sent), 2)

    def test_failed_request_retries_on_next_observation(self):
        def fail(url, text):
            self.sent.append(text)
            raise RuntimeError("Simulated timeout")
        self.alert = self.new_alert(fail)
        self.sample(-20)
        self.sample(-18)
        self.alert = self.new_alert()
        self.now += 15
        self.sample(-18)
        self.assertEqual(len(self.sent), 2)
        self.sample(-18)
        self.assertEqual(len(self.sent), 2)

    def test_state_is_writable_before_send(self):
        def check(url, text):
            state = json.loads(self.path.read_text())
            self.assertEqual(state["previous"], "-18")
            self.sent.append(text)
        self.alert = self.new_alert(check)
        self.sample(-20)
        self.sample(-18)
        self.assertEqual(len(self.sent), 1)

    def test_corrupt_or_unwritable_state_fails_closed(self):
        self.path.write_text("invalid json")
        self.alert = self.new_alert()
        self.sample(-20)
        self.sample(-18)
        self.assertEqual(self.sent, [])
        self.path.unlink()
        self.path.mkdir()
        self.alert = self.new_alert()
        self.sample(-20)
        self.sample(-18)
        self.assertEqual(self.sent, [])

    def test_disabled_webhook_does_not_create_state(self):
        self.alert = TemperatureAlerts("", self.path)
        self.sample(-20)
        self.sample(-18)
        self.assertFalse(self.path.exists())

    def test_manual_test_preserves_readings_and_does_not_delay_alerts(self):
        self.sample(-20)
        self.assertTrue(self.alert.send_test())
        self.assertIn("TEST:", self.sent[0])
        self.assertEqual(self.alert.state["previous"], "-20")
        self.alert = self.new_alert()
        self.sample(-18)
        self.assertEqual(len(self.sent), 2)
        self.assertTrue(self.alert.send_test())
        self.assertEqual(len(self.sent), 3)

    def test_manual_test_has_no_cooldown(self):
        self.sample(-20)
        self.sample(-18)
        self.alert = self.new_alert()
        self.assertTrue(self.alert.send_test())
        self.assertTrue(self.alert.send_test())
        self.assertEqual(len(self.sent), 3)

    def test_slow_warming_and_no_repeat_until_recovered(self):
        for value in [-20, -19.5, -19, -18.5, -18]:
            self.sample(value)
        self.assertEqual(len(self.sent), 1)
        self.assertIn("TEMPERATURE ALARM", self.sent[0])
        for value in [-17, -16, -22, -24]:
            self.now += 600
            self.sample(value)
        self.assertEqual(len(self.sent), 1)
        self.now += 600
        self.sample(-21.99)
        self.assertEqual(len(self.sent), 2)
        self.assertIn("returned to normal", self.sent[1])
        self.now += 600
        self.sample(-20)
        self.assertEqual(len(self.sent), 2)
        self.sample(-22)
        self.assertEqual(len(self.sent), 3)

    def test_startup_outside_range_and_restart_deduplication(self):
        self.sample(-22)
        self.assertEqual(len(self.sent), 1)
        self.alert = self.new_alert()
        self.now += 600
        self.sample(-23)
        self.assertEqual(len(self.sent), 1)
        self.sample(-20)
        self.assertEqual(len(self.sent), 2)
        self.alert = self.new_alert()
        self.now += 600
        self.sample(-20)
        self.assertEqual(len(self.sent), 2)

    def test_invalid_temperature_does_not_send_recovery(self):
        self.sample(-18)
        self.now += 600
        for value in [None, "NaN", "Infinity", "bad"]:
            self.sample(value)
        self.assertEqual(len(self.sent), 1)
        self.sample(-18.01)
        self.assertEqual(len(self.sent), 2)

    def test_each_new_incident_is_reported_without_delay(self):
        self.assertTrue(self.alert.send_test())
        self.sample(-18)
        self.now += 15
        self.sample(-20)
        self.assertEqual(len(self.sent), 3)
        self.sample(-18)
        self.assertEqual(len(self.sent), 4)
        self.now += 15
        self.sample(-20)
        self.assertEqual(len(self.sent), 5)

    def test_migration_discards_old_change_alerts(self):
        self.path.write_text(json.dumps({"serial": "test serial", "previous": "-20",
                                        "pending_from": "-20.1",
                                        "pending_temperature": {"from": "-22", "to": "-20"},
                                        "last_attempt": self.now}))
        self.alert = self.new_alert()
        self.assertNotIn("last_attempt", self.alert.state)
        self.sample(-20)
        self.assertEqual(self.sent, [])
        self.sample(-18)
        self.assertEqual(len(self.sent), 1)

    def door_sample(self, seconds, door=1, temperature=-20):
        self.now = 10000 + seconds
        self.alert.observe(temperature, "test model", "test serial", door=door)

    def test_door_over_60_seconds_once_per_opening(self):
        for seconds in [0, 15, 30, 45, 60]:
            self.door_sample(seconds)
        self.assertEqual(self.sent, [])
        self.door_sample(75)
        self.assertEqual(len(self.sent), 1)
        self.assertIn("Door", self.sent[0])
        for seconds in range(90, 751, 15):
            self.door_sample(seconds)
        self.assertEqual(len(self.sent), 1)
        self.door_sample(765, door=0)
        for seconds in range(780, 856, 15):
            self.door_sample(seconds)
        self.assertEqual(len(self.sent), 2)

    def test_door_close_or_missing_data_resets_timer(self):
        self.door_sample(0)
        self.door_sample(45)
        self.door_sample(60, door=0)
        self.door_sample(75)
        self.door_sample(105)
        self.door_sample(120, door=None)
        self.door_sample(135)
        self.door_sample(195)
        self.assertEqual(self.sent, [])
        self.door_sample(210)
        self.assertEqual(len(self.sent), 1)

    def test_door_unknown_gap_or_restart_restarts_duration(self):
        self.door_sample(0)
        self.door_sample(75)
        self.door_sample(105)
        self.assertEqual(self.sent, [])
        self.alert = self.new_alert()
        for seconds in [120, 150, 180]:
            self.door_sample(seconds)
        self.assertEqual(self.sent, [])
        self.door_sample(195)
        self.assertEqual(len(self.sent), 1)

    def test_door_and_temperature_combine_but_do_not_delay_recovery(self):
        for seconds in [0, 15, 30, 45, 60]:
            self.door_sample(seconds)
        self.door_sample(75, temperature=-18)
        self.assertEqual(len(self.sent), 1)
        self.assertIn("Door", self.sent[0])
        self.assertIn("TEMPERATURE ALARM", self.sent[0])
        self.door_sample(90, door=0)
        self.assertEqual(len(self.sent), 2)
        self.assertIn("returned to normal", self.sent[1])
        for seconds in range(105, 676, 15):
            self.door_sample(seconds)
        self.assertEqual(len(self.sent), 3)
        self.assertIn("Door", self.sent[2])

    def test_door_closing_sends_no_message_on_either_channel(self):
        for label in ["Slack", "WhatsApp"]:
            messages = []
            alert = TemperatureAlerts("fake-destination", self.path.with_name(label + ".json"),
                                      lambda: self.now, lambda url, text: messages.append(text), label=label)
            for seconds in [0, 15, 30, 45, 60, 75]:
                self.now = 10000 + seconds
                alert.observe(-20, "model", "serial", door=1)
            self.assertEqual(len(messages), 1)
            for seconds in [90, 105]:
                self.now = 10000 + seconds
                alert.observe(-20, "model", "serial", door=0)
            self.assertEqual(len(messages), 1)

    def test_door_alert_does_not_require_valid_temperature(self):
        for seconds in [0, 15, 30, 45, 60, 75]:
            self.door_sample(seconds, temperature=None)
        self.assertEqual(len(self.sent), 1)
        self.assertIn("Door", self.sent[0])


if __name__ == "__main__":
    unittest.main()
