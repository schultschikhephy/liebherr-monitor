import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse

from callmebot_alert import create_alerts, post_message
from slack_alert import TemperatureAlerts


class CallMeBotTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.env = {"CALLMEBOT_PHONE": "+43123456789", "CALLMEBOT_API_KEY": "fake-secret",
                    "CALLMEBOT_STATE_DIR": self.directory.name}

    def response(self, status=200, body=b"Message queued. You will receive it in a few seconds."):
        response = MagicMock()
        response.status = status
        response.read.return_value = body
        response.__enter__.return_value = response
        return response

    @patch("callmebot_alert.urlopen")
    def test_request_encodes_phone_and_unicode_text(self, open_url):
        open_url.return_value = self.response()
        text = "Alarm: -18°C\nDoor & recovery + test"
        post_message(self.env["CALLMEBOT_PHONE"], self.env["CALLMEBOT_API_KEY"], text)
        request = open_url.call_args.args[0]
        self.assertEqual(request.get_method(), "GET")
        parsed = urlparse(request.full_url)
        self.assertEqual(parsed.scheme, "https")
        self.assertEqual(parsed.netloc, "api.callmebot.com")
        self.assertEqual(parse_qs(parsed.query), {"phone": ["+43123456789"],
                                                "apikey": ["fake-secret"], "text": [text]})

    @patch("callmebot_alert.urlopen")
    def test_rejects_api_error_even_with_http_200_without_exposing_response(self, open_url):
        open_url.return_value = self.response(body=b"ERROR invalid fake-secret")
        with self.assertRaises(RuntimeError) as error:
            post_message("+43123456789", "fake-secret", "test")
        self.assertNotIn("fake-secret", str(error.exception))

    @patch("callmebot_alert.urlopen")
    def test_network_and_http_errors_hide_secret_url(self, open_url):
        secret_url = "https://api.callmebot.com/?apikey=fake-secret"
        for error in [HTTPError(secret_url, 429, "fake-secret", {}, None),
                      URLError(secret_url), TimeoutError(secret_url)]:
            open_url.side_effect = error
            with self.assertRaises(RuntimeError) as caught:
                post_message("+43123456789", "fake-secret", "test")
            self.assertNotIn("fake-secret", str(caught.exception))

    @patch("callmebot_alert.post_message")
    def test_unconfigured_or_partial_configuration_sends_nothing(self, send):
        for values in [{}, {"CALLMEBOT_PHONE": "+43123456789"},
                       {"CALLMEBOT_API_KEY": "fake-secret"},
                       {"CALLMEBOT_PHONE": "../bad", "CALLMEBOT_API_KEY": "fake-secret"}]:
            values["CALLMEBOT_STATE_DIR"] = self.directory.name
            alerts = create_alerts(values)
            alerts.observe(-18, "model", "serial")
            self.assertFalse(alerts.send_test())
        send.assert_not_called()
        self.assertEqual(list(Path(self.directory.name).iterdir()), [])

    @patch("callmebot_alert.post_message")
    def test_alarm_recovery_and_restart_deduplication(self, send):
        alerts = create_alerts(self.env)
        for value in [-20, -19.9, -19, -18, -17]:
            alerts.observe(value, "model", "serial", door=0)
        self.assertEqual(send.call_count, 1)
        self.assertIn("TEMPERATURE ALARM", send.call_args.args[2])
        alerts = create_alerts(self.env)
        alerts.observe(-18, "model", "serial", door=0)
        self.assertEqual(send.call_count, 1)
        alerts.observe(-20, "model", "serial", door=0)
        alerts.observe(-20.1, "model", "serial", door=0)
        self.assertEqual(send.call_count, 2)
        self.assertIn("returned to normal", send.call_args.args[2])
        saved = json.loads(alerts.path.read_text())
        self.assertNotIn("fake-secret", json.dumps(saved))

    @patch("callmebot_alert.post_message")
    def test_slack_failure_does_not_duplicate_whatsapp(self, send):
        def fail(_target, _text):
            raise RuntimeError("Simulated Slack failure")
        slack = TemperatureAlerts("fake", Path(self.directory.name) / "slack.json", sender=fail)
        whatsapp = create_alerts(self.env)
        for value in [-20, -18, -17, -17]:
            slack.observe(value, "model", "serial")
            whatsapp.observe(value, "model", "serial")
        self.assertEqual(send.call_count, 1)
        self.assertFalse(slack.state.get("temperature_alarm_sent", False))
        self.assertTrue(whatsapp.state["temperature_alarm_sent"])

    @patch("callmebot_alert.post_message")
    def test_new_recipient_has_its_own_incident_state(self, send):
        first = create_alerts(self.env)
        first.observe(-18, "model", "serial")
        second = create_alerts({**self.env, "CALLMEBOT_PHONE": "+43987654321"})
        self.assertNotEqual(first.path, second.path)
        second.observe(-18, "model", "serial")
        self.assertEqual(send.call_count, 2)

    @patch("callmebot_alert.post_message")
    def test_manual_whatsapp_test_does_not_modify_alarm_state(self, send):
        alerts = create_alerts(self.env)
        self.assertTrue(alerts.send_test())
        self.assertIn("TEST:", send.call_args.args[2])
        self.assertIn("WhatsApp", send.call_args.args[2])
        self.assertFalse(alerts.path.exists())


if __name__ == "__main__":
    unittest.main()
