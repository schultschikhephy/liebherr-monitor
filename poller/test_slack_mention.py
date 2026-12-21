import json
import unittest
from unittest.mock import MagicMock, patch

from slack_alert import post_webhook


class SlackMentionTests(unittest.TestCase):
    def test_only_intentional_channel_mention_is_parsed(self):
        response = MagicMock()
        response.status = 200
        response.read.return_value = b"ok"
        with patch("slack_alert.urlopen") as opening:
            opening.return_value.__enter__.return_value = response
            post_webhook("https://example.invalid/webhook", "Alert: device <@U123> & <!everyone> > warm")
        payload = json.loads(opening.call_args.args[0].data)
        self.assertTrue(payload["text"].startswith("<!channel>\n"))
        self.assertEqual(payload["text"].count("<!channel>"),1)
        self.assertIn("&lt;@U123&gt;",payload["text"])
        self.assertIn("&lt;!everyone&gt;",payload["text"])
        self.assertTrue(payload["mrkdwn"])
        self.assertFalse(payload["unfurl_links"])
