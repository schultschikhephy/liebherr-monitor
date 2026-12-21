"""Independent missing-data and optional remote-server monitoring."""
import json
import math
import os
import time
from pathlib import Path
from urllib.request import urlopen

from callmebot_alert import post_message
from slack_alert import post_webhook
from settings import notification_settings, recipient_id, validate_service_settings


def positive_seconds(value):
    result = float(value)
    if not math.isfinite(result) or result <= 0:
        raise ValueError("Monitoring intervals must be finite positive seconds")
    return result


class InfluxSource:
    def __init__(self, client, bucket):
        self.client = client
        self.query = (f"from(bucket: {json.dumps(bucket)}) |> range(start: -30d) "
                      '|> filter(fn: (r) => r._measurement == "fridge_zone_state" '
                      'and r._field == "temp_displayed" and r.zone == "0") |> last()')

    def __call__(self):
        samples = []
        for table in self.client.query_api().query(self.query):
            for record in table.records:
                try:
                    if math.isfinite(float(record.get_value())):
                        samples.append(record.get_time().timestamp())
                except (TypeError, ValueError, AttributeError):
                    continue
        return max(samples) if samples else None


def http_source(url, clock=time.time):
    """Use on ANOTHER host to detect that the monitored server is unavailable."""
    def check():
        with urlopen(url, timeout=5) as response:
            if response.status != 200:
                return None
            data = json.loads(response.read(65536))
            return clock() if data.get("database") == "ok" else None
    return check


def notification_senders(env):
    webhook, phone, key = notification_settings(env)
    return {
        "Slack-" + recipient_id(webhook): lambda text: post_webhook(webhook, text),
        "WhatsApp-" + phone.lstrip("+"): lambda text: post_message(phone, key, text),
    }


def influx_health_reporter(write_api, bucket, org):
    """Publish current check health, without credentials or recipient state."""
    from influxdb_client import Point

    def report(sample):
        point = (Point("monitoring_health").tag("monitor", "data")
                 .field("status", {"healthy": 0, "waiting": 1, "unavailable": 2}[sample["status"]])
                 .field("source_ok", sample["source_ok"])
                 .field("sample_age_seconds", sample["sample_age_seconds"])
                 .time(int(sample["checked_at"] * 1_000_000_000)))
        write_api.write(bucket=bucket, org=org, record=point)
    return report


class Watchdog:
    def __init__(self, source, senders, path, stale_seconds=120,
                 clock=time.time, mode="data", name="Liebherr Freezer SFFfg 4001", reporter=None):
        self.source = source
        self.senders = senders
        self.path = Path(path)
        self.stale_seconds = positive_seconds(stale_seconds)
        self.clock = clock
        self.mode = mode
        self.name = name
        self.reporter = reporter
        try:
            self.state = json.loads(self.path.read_text(encoding="utf-8"))
            assert isinstance(self.state, dict)
            assert isinstance(self.state["notified"], dict)
            assert all(isinstance(value, bool) for value in self.state["notified"].values())
            assert math.isfinite(float(self.state["first_started"]))
            if self.state.get("last_sample") is not None:
                assert math.isfinite(float(self.state["last_sample"]))
        except FileNotFoundError:
            self.state = {"first_started": clock(), "last_sample": None, "notified": {}}
        except (OSError, ValueError, KeyError, TypeError, AssertionError):
            raise RuntimeError("Cannot read watchdog incident state; refusing to reset it") from None
        # Preserve existing Slack incident flags during the first routing upgrade.
        slack_routes = [channel for channel in senders if channel.startswith("Slack-")]
        if "Slack" in self.state["notified"] and len(slack_routes) == 1:
            self.state["notified"].setdefault(slack_routes[0], self.state["notified"].pop("Slack"))

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.state), encoding="utf-8")
        os.replace(temporary, self.path)

    def step(self, notify=True):
        now = self.clock()
        observation_ok = False
        try:
            timestamp = self.source()
            if timestamp is not None:
                timestamp = float(timestamp)
                if math.isfinite(timestamp) and timestamp <= now + 5:
                    self.state["last_sample"] = timestamp
                    observation_ok = True
        except Exception as exc:
            # API errors can include URLs or credentials. Log only the type.
            print(f"Watchdog check failed ({type(exc).__name__}).", flush=True)
        reference = self.state.get("last_sample")
        if reference is None:
            reference = self.state["first_started"]
        # A backward clock jump cannot establish freshness.
        age = now - reference
        unavailable = age >= self.stale_seconds or age < -5
        healthy = observation_ok and not unavailable
        status = "unavailable" if unavailable else ("healthy" if healthy else "waiting")
        print(f"Watchdog {self.mode}: {status}; last observation age={max(0, int(age))}s.", flush=True)
        if not notify:
            return status
        if self.reporter is not None:
            try:
                self.reporter({"checked_at": now, "status": status, "source_ok": observation_ok,
                               "sample_age_seconds": float(age) if self.state.get("last_sample") is not None else -1.0})
            except Exception as exc:
                # Reporting must never prevent outage/recovery notification.
                print(f"Watchdog health reporting failed ({type(exc).__name__}).", flush=True)
        self.save()  # No notification unless durable incident state is writable.
        for channel, send in self.senders.items():
            was_notified = self.state["notified"].get(channel, False)
            if unavailable and not was_notified:
                if self.mode == "http":
                    text = f"MONITORING ALARM: {self.name}\nServer health checks have failed for at least {int(self.stale_seconds)} seconds."
                else:
                    text = (f"MONITORING ALARM: {self.name}\nNo fresh stored temperature reading for at least "
                            f"{int(self.stale_seconds)} seconds. Check the fridge connection, poller and InfluxDB. "
                            "Current temperature and door state cannot be confirmed.")
            elif healthy and was_notified:
                text = (f"MONITORING RESTORED: {self.name}\n" +
                        ("The server health endpoint is responding again." if self.mode == "http"
                         else "Fresh temperature readings are being stored again."))
            else:
                continue
            try:
                send(text)
            except Exception as exc:
                print(f"Watchdog {channel.split('-')[0]} delivery failed ({type(exc).__name__}); will retry.", flush=True)
            else:
                self.state["notified"][channel] = unavailable
                self.save()
                print(f"Watchdog {channel.split('-')[0]} notification accepted by service.", flush=True)
        return status


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["data", "http"], default="data")
    parser.add_argument("--check", action="store_true", help="Check once without sending or changing saved state")
    args = parser.parse_args()
    config = validate_service_settings(os.environ, args.mode)
    interval = config.watchdog_interval_seconds
    stale = config.watchdog_stale_seconds
    senders = notification_senders(os.environ)
    client = None
    reporter = None
    if args.mode == "data":
        from influxdb_client import InfluxDBClient
        from influxdb_client.client.write_api import SYNCHRONOUS
        client = InfluxDBClient(url=os.environ["INFLUX_URL"], token=os.environ["INFLUX_TOKEN"],
                                org=os.environ["INFLUX_ORG"], timeout=5000)
        source = InfluxSource(client, os.environ["INFLUX_BUCKET"])
        if not args.check:
            reporter = influx_health_reporter(client.write_api(write_options=SYNCHRONOUS),
                                              os.environ["INFLUX_BUCKET"], os.environ["INFLUX_ORG"])
    else:
        source = http_source(os.environ["MONITOR_URL"])
    try:
        watcher = Watchdog(source, senders,
                           os.getenv("WATCHDOG_STATE_PATH", "/app/state/watchdog-data.json"),
                           stale_seconds=stale, mode=args.mode,
                           name=os.getenv("MONITOR_NAME", "Liebherr Freezer SFFfg 4001"), reporter=reporter)
        while True:
            status = watcher.step(notify=not args.check)
            if args.check:
                return 0 if status == "healthy" else 1
            time.sleep(interval)
    finally:
        if client:
            client.close()


if __name__ == "__main__":
    raise SystemExit(main())
