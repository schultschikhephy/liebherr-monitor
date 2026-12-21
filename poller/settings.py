"""Validated operational settings; never print notification credentials."""
import argparse
import hashlib
import math
import os
import re
from dataclasses import dataclass
from urllib.parse import urlparse

from alert_rules import load_limits


def positive_integer(env, name, default):
    value = env.get(name, str(default))
    if not re.fullmatch(r"[0-9]+", str(value)) or int(value) <= 0:
        raise ValueError(f"{name} must be a positive whole number of seconds")
    return int(value)


def positive_number(env, name, default):
    try:
        value = float(env.get(name, str(default)))
    except (ValueError, TypeError):
        raise ValueError(f"{name} must be a positive finite number of seconds") from None
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a positive finite number of seconds")
    return value


@dataclass(frozen=True)
class RuntimeSettings:
    poll_interval: int
    door_open_seconds: int
    door_max_gap_seconds: int
    watchdog_stale_seconds: float
    watchdog_interval_seconds: float


def runtime_settings(env):
    load_limits(env)
    poll = positive_integer(env, "POLL_INTERVAL", 15)
    door = positive_integer(env, "DOOR_OPEN_SECONDS", 60)
    gap_env = dict(env)
    if not gap_env.get("DOOR_MAX_GAP_SECONDS", "").strip():
        gap_env["DOOR_MAX_GAP_SECONDS"] = str(max(60, poll * 4))
    gap = positive_integer(gap_env, "DOOR_MAX_GAP_SECONDS", max(60, poll * 4))
    stale = positive_number(env, "WATCHDOG_STALE_SECONDS", 120)
    interval = positive_number(env, "WATCHDOG_INTERVAL_SECONDS", 15)
    if gap < poll:
        raise ValueError("DOOR_MAX_GAP_SECONDS must be at least POLL_INTERVAL")
    if stale <= poll or stale <= interval:
        raise ValueError("WATCHDOG_STALE_SECONDS must exceed POLL_INTERVAL and WATCHDOG_INTERVAL_SECONDS")
    return RuntimeSettings(poll, door, gap, stale, interval)


def recipient_id(value):
    # Identify a destination without storing its webhook secret in state/logs.
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:24]


def notification_settings(env):
    webhook = env.get("SLACK_WEBHOOK_URL", "").strip()
    phone = env.get("CALLMEBOT_PHONE", "").strip()
    key = env.get("CALLMEBOT_API_KEY", "").strip()
    url = urlparse(webhook)
    try:
        port = url.port
    except ValueError:
        raise ValueError("SLACK_WEBHOOK_URL has an invalid port") from None
    if (url.scheme != "https" or url.hostname not in {"hooks.slack.com", "hooks.slack-gov.com"}
            or not url.path.startswith("/services/") or url.username or url.password
            or port not in (None, 443)):
        raise ValueError("SLACK_WEBHOOK_URL must be an HTTPS Slack Incoming Webhook URL")
    if not re.fullmatch(r"\+?[1-9][0-9]{6,14}", phone):
        raise ValueError("CALLMEBOT_PHONE must contain a country code and digits only (optional leading +)")
    if not key:
        raise ValueError("CALLMEBOT_API_KEY must be configured for the activated phone number")
    return webhook, phone, key


def validate_service_settings(env, mode="poller"):
    settings = runtime_settings(env)
    notification_settings(env)
    if mode == "http":
        urls = ["MONITOR_URL"]
    else:
        urls = ["INFLUX_URL"] + (["LIEBHERR_API_URL"] if mode == "poller" else [])
        for name in ["INFLUX_TOKEN", "INFLUX_ORG", "INFLUX_BUCKET"]:
            if not env.get(name, "").strip():
                raise ValueError(f"{name} must be configured")
    for name in urls:
        parsed = urlparse(env.get(name, ""))
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError(f"{name} must be an HTTP or HTTPS URL")
    return settings


def main():
    parser = argparse.ArgumentParser(description="Validate settings without sending notifications")
    parser.add_argument("--check", action="store_true", required=True)
    parser.add_argument("--mode", choices=["poller", "data", "http"], default="poller")
    args = parser.parse_args()
    try:
        settings = validate_service_settings(os.environ, args.mode)
    except ValueError as exc:
        print(f"Configuration error: {exc}", flush=True)
        return 1
    low, high = load_limits(os.environ)
    print(f"Configuration valid: temperature <= {low}C / >= {high}C; "
          f"door open > {settings.door_open_seconds}s; polling {settings.poll_interval}s; "
          f"door observation gap {settings.door_max_gap_seconds}s; "
          f"missing data {settings.watchdog_stale_seconds:g}s; "
          f"watchdog checks {settings.watchdog_interval_seconds:g}s; "
          "Slack and WhatsApp configured. Credentials hidden.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
