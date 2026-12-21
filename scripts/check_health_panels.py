"""Read-only acceptance checks. Run inside watchdog with its Influx environment."""
import json
import os
import re
from urllib.request import urlopen

from influxdb_client import InfluxDBClient


REFERENCE = "2026-01-01T00:10:00Z"
SOURCE = re.compile(r'from\(bucket: "[^"\n]*"\)\s*\|> range\(start: -30d\)\s*\|> filter\(fn: \(r\) => [^\n]+\)')


def fixture(query, age, value):
    # Replace only the storage read; execute the actual dashboard Flux logic.
    delta = int(age * 1_000_000_000)
    row = ('array.from(rows: [{_time: time(v: int(v: time(v: "' + REFERENCE +
           '")) - ' + str(delta) + '), _value: ' + value + '}])')
    result, count = SOURCE.subn(row, query, count=1)
    if count != 1:
        raise ValueError("Health query storage source not found")
    return result.replace("\n\n", '\n\noption now = () => time(v: "' + REFERENCE + '")\n\n', 1)


def main():
    count = 0
    with InfluxDBClient(url=os.environ["INFLUX_URL"], token=os.environ["INFLUX_TOKEN"],
                        org=os.environ["INFLUX_ORG"], timeout=10000) as client:
        def scalar(query):
            nonlocal count
            values = [record.get_value() for table in client.query_api().query(query) for record in table.records]
            if len(values) != 1:
                raise AssertionError("Expected one health value")
            count += 1
            return values[0]

        for uid in ["liebherr-fridge-overview", "liebherr-fridge-operations"]:
            with urlopen(os.getenv("GRAFANA_URL", "http://grafana:3000").rstrip("/") +
                         "/api/dashboards/uid/" + uid, timeout=10) as response:
                dashboard = json.load(response)["dashboard"]
            panels = {p["title"]: p for p in dashboard["panels"] if p["id"] in (30, 31, 32, 33)}
            if len(panels) != 4:
                raise AssertionError("Missing health panels")
            queries = {title: p["targets"][0]["query"] for title, p in panels.items()}
            assert all("v.timeRange" not in query for query in queries.values())
            assert scalar(queries["Data Status"]) == 0, "Live baseline needs fresh data"
            assert scalar(queries["Watchdog Status"]) == 0, "Live baseline needs healthy watchdog"
            assert scalar(queries["Last Data Update"]) > 0
            assert scalar(queries["Reading Age"]) >= -5

            stale_match = re.search(r'age >= float\(v: ([0-9.]+)\)', queries["Data Status"])
            stale = float(stale_match.group(1))
            for age, expected in [(0, 0), (stale - 0.001, 0), (stale, 1), (stale + 30, 1), (-10, 3)]:
                assert scalar(fixture(queries["Data Status"], age, "-20.0")) == expected
            empty = fixture(queries["Data Status"], 0, "-20.0").replace("|> last()", "|> filter(fn: (r) => false) |> last()", 1)
            assert scalar(empty) == 2, "Empty data must never show fresh"
            nan = fixture(queries["Data Status"], 0, 'float(v: "NaN")')
            assert scalar(nan) == 2, "NaN must not establish freshness"
            infinity = fixture(queries["Data Status"], 0, 'float(v: "+Inf")')
            assert scalar(infinity) == 2, "Infinity must not establish freshness"
            empty_age = fixture(queries["Reading Age"], 0, "-20.0").replace("|> last()", "|> filter(fn: (r) => false) |> last()", 1)
            assert scalar(empty_age) == -1
            empty_update = fixture(queries["Last Data Update"], 0, "-20.0").replace("|> last()", "|> filter(fn: (r) => false) |> last()", 1)
            assert scalar(empty_update) == 0

            heartbeat_match = re.search(r'age >= float\(v: ([0-9.]+)\)', queries["Watchdog Status"])
            heartbeat = float(heartbeat_match.group(1))
            for age, value, expected in [(0, "0", 0), (0, "1", 1), (0, "2", 2),
                                         (heartbeat - 0.001, "0", 0), (heartbeat, "0", 3), (-10, "0", 5)]:
                assert scalar(fixture(queries["Watchdog Status"], age, value)) == expected
            empty_watchdog = fixture(queries["Watchdog Status"], 0, "0").replace("|> last()", "|> filter(fn: (r) => false) |> last()", 1)
            assert scalar(empty_watchdog) == 4
            print(uid + ": live health and outage/empty/invalid-data fixtures passed.")
    print(str(count) + " read-only health query checks passed; no data or notification state changed.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("Health acceptance check failed (" + type(exc).__name__ + ").")
        raise SystemExit(1)
