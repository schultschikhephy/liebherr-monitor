"""Door and temperature notifications with persistent incident tracking."""
import json
import os
import time
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from alert_rules import LOWER_LIMIT_C, UPPER_LIMIT_C, outside_limits


def post_webhook(url, text):
    request = Request(url, data=json.dumps({"text": text, "mrkdwn": False}).encode(),
                      headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urlopen(request, timeout=10) as response:
            if response.status != 200 or response.read().strip() != b"ok":
                raise RuntimeError("Slack returned an unexpected response")
    except HTTPError as exc:
        # Do not log exceptions containing the secret webhook URL.
        raise RuntimeError(f"Slack HTTP {exc.code}") from None
    except (URLError, TimeoutError, OSError):
        raise RuntimeError("Slack connection failed") from None


class TemperatureAlerts:
    def __init__(self, webhook, state_path, clock=time.time, sender=post_webhook, label="Slack"):
        self.webhook = webhook
        self.path = Path(state_path)
        self.clock = clock
        self.sender = sender
        self.label = label
        self.state = {}
        self.blocked = False
        if webhook:
            try:
                self.state = json.loads(self.path.read_text())
                if not isinstance(self.state, dict):
                    raise ValueError("Invalid state")
                Decimal(str(self.state.get("previous", 0)))
            except FileNotFoundError:
                pass
            except (OSError, ValueError, InvalidOperation):
                self.blocked = True
                print(f"{self.label} alerts disabled: cannot read saved alert state.", flush=True)
        # Discard obsolete change-based rules and the former shared cooldown.
        self.state.pop("pending_from", None)
        self.state.pop("pending_temperature", None)
        self.state.pop("last_attempt", None)
        # Downtime cannot establish that the door stayed open continuously.
        self.door_since = None
        self.door_last_seen = None

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.state), encoding="utf-8")
        os.replace(temporary, self.path)

    def send_test(self):
        """Send a labelled test without changing incident state."""
        if not self.webhook:
            print(f"{self.label} is not configured; add its settings to .env first.", flush=True)
            return False
        if self.blocked:
            return False
        try:
            self.sender(self.webhook,
                        f"TEST: Liebherr fridge {self.label} integration works. "
                        "This is a manual test, not a temperature alarm.")
            print(f"{self.label} test message accepted by service.", flush=True)
            return True
        except RuntimeError as exc:
            print(str(exc), flush=True)
            return False

    def observe(self, value, model, serial, unit=0, door=None):
        if not self.webhook or self.blocked:
            return
        current = None
        try:
            current = Decimal(str(value))
            if not current.is_finite() or unit not in (0, 1):
                current = None
            elif unit == 1:
                current = (current - 32) * 5 / 9
        except (InvalidOperation, ValueError, TypeError):
            current = None
        try:
            if self.state.get("serial") != serial:
                self.state = {"serial": serial}
                self.door_since = self.door_last_seen = None
            now = self.clock()
            temperature_event = None
            if current is not None:
                self.state["previous"] = str(current)
                outside = outside_limits(current)
                alarm_sent = self.state.get("temperature_alarm_sent", False)
                if outside and not alarm_sent:
                    temperature_event = "alarm"
                elif not outside and alarm_sent:
                    temperature_event = "recovery"

            # With 15-second polling, a gap over 60 seconds means continuity
            # is unknown. A new open interval must then be observed.
            if door != 1 or (self.door_last_seen is not None and
                             (now - self.door_last_seen > 60 or now < self.door_last_seen)):
                self.door_since = None
                self.state.pop("door_notified", None)
            if door == 1:
                if self.door_since is None:
                    self.door_since = now
                self.door_last_seen = now
            else:
                self.door_last_seen = None
            door_due = (door == 1 and self.door_since is not None and
                        now - self.door_since > 60 and not self.state.get("door_notified"))

            if not (door_due or temperature_event):
                self.save()
                return
            reasons = []
            if door_due:
                reasons.append(f"Door has been observed open for {int(now - self.door_since)} seconds.")
            if temperature_event == "alarm":
                reasons.append(f"TEMPERATURE ALARM: {current:.2f}°C. "
                               f"Alarm limits: {UPPER_LIMIT_C}°C or warmer / {LOWER_LIMIT_C}°C or colder.")
            elif temperature_event == "recovery":
                reasons.append(f"Temperature returned to normal: {current:.2f}°C "
                               f"(strictly between {LOWER_LIMIT_C}°C and {UPPER_LIMIT_C}°C).")
            # Verify state can be saved before attempting delivery.
            self.save()
            text = f"Liebherr alert: {model} ({serial})\n" + "\n".join(reasons)
            try:
                self.sender(self.webhook, text)
            except RuntimeError as exc:
                print(str(exc), flush=True)
            else:
                if temperature_event:
                    self.state["temperature_alarm_sent"] = temperature_event == "alarm"
                if door_due:
                    self.state["door_notified"] = True
                print(f"{self.label} fridge alert accepted by service.", flush=True)
            finally:
                self.save()
        except (OSError, ValueError, InvalidOperation):
            self.blocked = True
            print(f"{self.label} alerts disabled: cannot persist alert state safely.", flush=True)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Test Slack with the poller stopped.")
    parser.add_argument("--test", action="store_true", required=True)
    parser.parse_args()
    alerts = TemperatureAlerts(os.getenv("SLACK_WEBHOOK_URL", ""),
                               os.getenv("SLACK_STATE_PATH", "/app/state/slack.json"))
    raise SystemExit(0 if alerts.send_test() else 1)
