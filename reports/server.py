"""Read-only monthly CSV/HTML reports on the private monitoring network."""
import csv
import html
import io
import json
import os
import threading
import time
import sys
from pathlib import Path
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

if (Path(__file__).resolve().parents[1] / "poller").is_dir():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "poller"))

from analysis import analyze, csv_report, month_window
from alert_rules import load_limits
from settings import positive_integer, runtime_settings

UTC = timezone.utc


class Reports:
    def __init__(self, env):
        self.env = env
        self.lower, self.upper = load_limits(env)
        config = runtime_settings(env)
        values = dict(env)
        if not values.get("REPORT_MAX_GAP_SECONDS", "").strip():
            values["REPORT_MAX_GAP_SECONDS"] = str(config.door_max_gap_seconds)
        self.gap = positive_integer(values, "REPORT_MAX_GAP_SECONDS", config.door_max_gap_seconds)
        self.zone = ZoneInfo(env.get("REPORT_TIMEZONE", "Europe/Vienna"))
        self.home_path = urlsplit(env.get("GRAFANA_ROOT_URL", "http://localhost:3000/")).path.rstrip("/") + "/"
        self.cache = {}
        self.lock = threading.Lock()

    def records(self, start, end):
        query = ('from(bucket: ' + json.dumps(self.env["INFLUX_BUCKET"]) + ') '
                 '|> range(start: time(v: ' + json.dumps((start - timedelta(seconds=self.gap)).isoformat()) + '), '
                 'stop: time(v: ' + json.dumps(min(end + timedelta(seconds=self.gap), datetime.now(UTC)).isoformat()) + ')) '
                 '|> filter(fn: (r) => r._measurement == "fridge_zone_state" and r.zone == "0" '
                 'and (r._field == "temp_displayed" or r._field == "door")) '
                 '|> pivot(rowKey: ["_time"], columnKey: ["_field"], valueColumn: "_value") '
                 '|> keep(columns: ["_time", "device_serial", "temp_displayed", "door"]) '
                 '|> group() |> sort(columns: ["_time"])')
        request = Request(self.env["INFLUX_URL"].rstrip("/") + "/api/v2/query?" +
                          urlencode({"org": self.env["INFLUX_ORG"]}),
                          data=json.dumps({"query": query, "type": "flux"}).encode(),
                          headers={"Authorization": "Token " + self.env["INFLUX_TOKEN"],
                                   "Content-Type": "application/json", "Accept": "application/csv"})
        with urlopen(request, timeout=120) as response:
            stream = io.TextIOWrapper(response, encoding="utf-8")
            rows = csv.DictReader(line for line in stream if line.strip() and not line.startswith("#"))
            for count, row in enumerate(rows):
                if count >= 500000:
                    raise ValueError("Report exceeds the 500000-reading limit")
                if "error" in row or row.get("") == "error":
                    raise RuntimeError("InfluxDB report query failed")
                if not row.get("_time") or row["_time"] == "_time":
                    continue
                door = row.get("door", "")
                yield {"time": datetime.fromisoformat(row["_time"].replace("Z", "+00:00")),
                       "serial": row.get("device_serial", "unknown"),
                       "temperature": row.get("temp_displayed"),
                       "door": int(door) if door in ("0", "1") else None}

    def get(self, month):
        now = datetime.now(UTC)
        start, end, calendar_end = month_window(month, self.zone, now)
        with self.lock:
            cached = self.cache.get(month)
            if cached and time.monotonic() - cached[0] < (60 if end < calendar_end else 300):
                return cached[1]
            result = analyze(self.records(start, end), start, end, self.zone, self.lower, self.upper, self.gap)
            result.update(month=month, timezone=self.zone.key, generated_utc=now.isoformat(),
                          lower_limit_c=str(self.lower), upper_limit_c=str(self.upper), maximum_gap_seconds=self.gap,
                          period_start=start.isoformat(), period_end=end.isoformat(), partial=end < calendar_end)
            if len(self.cache) >= 4:
                self.cache.pop(next(iter(self.cache)))
            self.cache[month] = (time.monotonic(), result)
            return result


def duration(seconds):
    hours, remainder = divmod(int(round(seconds)), 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours}h {minutes:02d}m {seconds:02d}s"


def report_html(report, home_path="/"):
    escape = html.escape
    totals = report["totals"]
    month = report["month"]
    maximum = datetime.now(UTC).astimezone(ZoneInfo(report["timezone"])).strftime("%Y-%m")
    rows = []
    for day in [*report["days"], totals]:
        mean = "—" if day["average_temperature"] is None else f'{day["average_temperature"]:.2f} °C'
        rows.append("<tr>" + "".join("<td>" + escape(str(value)) + "</td>" for value in [day["day"], mean,
                    duration(day["high_seconds"]), duration(day["low_seconds"]), duration(day["outside_seconds"]),
                    duration(day["unknown_seconds"]), f'{day["coverage_percent"]:.2f}%',
                    duration(day["door_open_seconds"]), day["door_openings"]]) + "</tr>")
    return ("""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Liebherr monthly report</title><style>
body{font:16px system-ui,sans-serif;background:#111719;color:#e8eef0;margin:0;padding:32px;max-width:1280px;margin:auto}
a{color:#8cd3ff}h1{font-size:28px}form{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:24px 0}
input,button,.download{font:inherit;padding:10px 14px;border:1px solid #53656c;border-radius:6px;background:#20313a;color:white}
.cards{display:flex;gap:16px;flex-wrap:wrap}.card{padding:18px;background:#20313a;border-radius:8px;min-width:180px}.card strong{display:block;font-size:26px;margin-top:8px}
.note{color:#c3d0d5;line-height:1.55}.table{overflow:auto}table{width:100%;border-collapse:collapse;font-size:14px}th,td{text-align:right;padding:10px;border-bottom:1px solid #34454c}th:first-child,td:first-child{text-align:left}tr:last-child{font-weight:bold}
@media print{body{background:white;color:black;padding:0}.nav,form,.download{display:none}.card{background:#eee}.note{color:#333}th,td{padding:5px;font-size:10px}}
</style>""" + '<div class="nav"><a href="' + escape(home_path, quote=True) + '">← Grafana dashboard</a></div><h1>Liebherr Freezer SFFfg 4001 — Monthly report</h1>' +
        '<form method="get"><label>Month <input type="month" name="month" value="' + month + '" max="' + maximum +
        '" required></label><button>Show report</button><a class="download" href="report.csv?month=' + month + '">Download CSV</a></form>' +
        '<p>' + escape(report["timezone"]) + ' · ' + ('Partial month to generation time' if report["partial"] else 'Complete calendar month') + '</p>' +
        '<div class="cards">' + ''.join('<div class="card">' + label + '<strong>' + escape(value) + '</strong></div>' for label, value in [
            ('Outside limits', duration(totals['outside_seconds']) if totals['observed_seconds'] else 'No observations'), ('Observed coverage', f"{totals['coverage_percent']:.2f}%"),
            ('Unknown time', duration(totals['unknown_seconds'])), ('Door openings', str(totals['door_openings']))]) + '</div>' +
        '<p class="note">Alarm boundaries: ' + escape(report['lower_limit_c']) + ' °C or colder / ' + escape(report['upper_limit_c']) +
        ' °C or warmer (inclusive). Durations are sampled estimates; gaps over ' + str(report['maximum_gap_seconds']) +
        ' s and missing/invalid readings are excluded. Outside time uses observed intervals only; unknown time is never treated as normal. '
        'Historical readings use today’s limits. A low coverage value makes this report incomplete. Door counts are reconstructed from observed closed-to-open transitions, not sent notifications.</p>' +
        '<div class="table"><table><thead><tr>' + ''.join('<th>'+v+'</th>' for v in ['Day','Mean reading','High','Low','Outside','Unknown','Coverage','Door open','Openings']) +
        '</tr></thead><tbody>' + ''.join(rows) + '</tbody></table></div><p class="note">Generated ' + escape(report['generated_utc']) +
        '. CSV includes seconds, daily reading counts and minimum/maximum temperatures. No notification delivery history is collected.</p></html>').encode('utf-8')


def make_handler(reports):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, _format, *args):
            pass

        def reply(self, status, body, content_type="text/plain; charset=utf-8", filename=None):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'")
            if filename:
                self.send_header("Content-Disposition", 'attachment; filename="' + filename + '"')
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            try:
                parsed = urlsplit(self.path)
                if parsed.path == "/reports/health":
                    self.reply(200, b"ok")
                    return
                if parsed.path not in ("/reports/", "/reports/report.csv"):
                    self.reply(404, b"Not found")
                    return
                values = parse_qs(parsed.query, max_num_fields=4)
                month = values.get("month", [datetime.now(UTC).astimezone(reports.zone).strftime("%Y-%m")])[0]
                report = reports.get(month)
                if parsed.path.endswith(".csv"):
                    self.reply(200, csv_report(report), "text/csv; charset=utf-8", "liebherr-" + month + ".csv")
                else:
                    self.reply(200, report_html(report, reports.home_path), "text/html; charset=utf-8")
            except ValueError:
                self.reply(400, b"Report unavailable: use a valid non-future YYYY-MM month; reports require one appliance and at most 500000 readings.")
            except Exception as exc:
                print(f"Report request failed ({type(exc).__name__}).", flush=True)
                self.reply(503, b"Report unavailable. Check reporting service logs and database connectivity.")
    return Handler


if __name__ == "__main__":
    reports = Reports(os.environ)
    print("Monthly reporting service started; read-only queries, no notification history.", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8080), make_handler(reports)).serve_forever()
