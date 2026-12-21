"""Optional CallMeBot delivery, using the same rules as Slack with separate state."""
import os
import re
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from slack_alert import TemperatureAlerts
from settings import runtime_settings


def post_message(phone, api_key, text):
    query = urlencode({"phone": phone, "apikey": api_key, "text": text})
    request = Request("https://api.callmebot.com/whatsapp.php?" + query,
                      headers={"User-Agent": "Liebherr-Fridge-Monitor/1.0"})
    try:
        with urlopen(request, timeout=10) as response:
            body = response.read(65536).decode("utf-8", errors="replace")
            if not (200 <= response.status < 300 and "message queued" in body.lower()):
                # The response may echo credentials; never log it or the URL.
                raise RuntimeError("CallMeBot did not confirm message queued; "
                                   "check the activated phone number, API key and service availability.")
    except HTTPError as exc:
        raise RuntimeError(f"CallMeBot HTTP {exc.code}") from None
    except (URLError, TimeoutError, OSError):
        raise RuntimeError("CallMeBot connection failed") from None


def create_alerts(environ=None):
    env = os.environ if environ is None else environ
    phone = env.get("CALLMEBOT_PHONE", "").strip()
    api_key = env.get("CALLMEBOT_API_KEY", "").strip()
    enabled = bool(phone and api_key and re.fullmatch(r"\+?[1-9][0-9]{6,14}", phone))
    if not enabled:
        print("WhatsApp alerts disabled: set CALLMEBOT_PHONE (country code, no spaces) "
              "and CALLMEBOT_API_KEY in .env.", flush=True)
    # A new recipient starts with independent incident tracking.
    filename = f"callmebot-{phone.lstrip('+')}.json" if enabled else "callmebot-disabled.json"
    state_path = Path(env.get("CALLMEBOT_STATE_DIR", "/app/state")) / filename

    def send(_target, text):
        post_message(phone, api_key, text)

    config = runtime_settings(env)
    return TemperatureAlerts("callmebot" if enabled else "", state_path,
                             sender=send, label="WhatsApp",
                             door_open_seconds=config.door_open_seconds,
                             door_max_gap_seconds=config.door_max_gap_seconds)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Send a WhatsApp integration test.")
    parser.add_argument("--test", action="store_true", required=True)
    parser.parse_args()
    raise SystemExit(0 if create_alerts().send_test() else 1)
