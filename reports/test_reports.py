import csv
import io
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch
from zoneinfo import ZoneInfo

from analysis import analyze, csv_report, month_window
from server import Reports, report_html

UTC = timezone.utc


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.start = datetime(2026, 12, 1, tzinfo=UTC)
        self.lower, self.upper = Decimal("-22"), Decimal("-18")

    def rows(self, items):
        return [{"time": self.start + timedelta(seconds=t), "temperature": v, "door": d, "serial": "test"}
                for t, v, d in items]

    def calculate(self, items, seconds=60):
        return analyze(self.rows(items), self.start, self.start + timedelta(seconds=seconds),
                       ZoneInfo("UTC"), self.lower, self.upper, 60)

    def test_inclusive_limits_and_duration_not_reading_count(self):
        report = self.calculate([(0,-18,0),(15,-20,1),(30,-22,1),(45,-19,0),(60,-20,0)])
        total = report["totals"]
        self.assertEqual(total["observed_seconds"], 60)
        self.assertEqual(total["high_seconds"], 15)
        self.assertEqual(total["low_seconds"], 15)
        self.assertEqual(total["inside_seconds"], 30)
        self.assertEqual(total["outside_seconds"], 30)
        self.assertEqual(total["outside_percent"], 50)
        self.assertEqual(total["readings"], 4)
        self.assertEqual(total["door_open_seconds"], 30)
        self.assertEqual(total["door_openings"], 1)

    def test_gap_and_invalid_values_are_unknown(self):
        total = self.calculate([(0,-18,1),(61,-18,1),(76,float("nan"),1),(91,-18,1)], 91)["totals"]
        self.assertEqual(total["observed_seconds"], 0)
        self.assertEqual(total["outside_seconds"], 0)
        self.assertEqual(total["unknown_seconds"], 91)
        self.assertIsNone(total["outside_percent"])
        self.assertEqual(total["door_open_seconds"], 30)
        self.assertEqual(total["door_openings"], 0)

    def test_empty_month_is_unknown_not_normal(self):
        total = self.calculate([])["totals"]
        self.assertEqual(total["unknown_seconds"], 60)
        self.assertEqual(total["coverage_percent"], 0)
        self.assertIsNone(total["average_temperature"])

    def test_interval_clipping_and_midnight_split(self):
        self.start = datetime(2026,12,1,23,59,50,tzinfo=UTC)
        report = self.calculate([(-10,-18,0),(20,-22,1),(50,-20,0)], 30)
        self.assertEqual(len(report["days"]), 2)
        self.assertEqual(report["days"][0]["high_seconds"], 10)
        self.assertEqual(report["days"][1]["high_seconds"], 10)
        self.assertEqual(report["days"][1]["low_seconds"], 10)
        self.assertEqual(report["totals"]["coverage_percent"], 100)

    def test_last_reading_is_not_extrapolated(self):
        total = self.calculate([(0,-18,1),(15,-18,1)])["totals"]
        self.assertEqual(total["high_seconds"], 15)
        self.assertEqual(total["unknown_seconds"], 45)

    def test_multiple_appliances_and_unordered_data_refused(self):
        rows = self.rows([(0,-20,0),(15,-20,0)])
        rows[1]["serial"] = "other"
        with self.assertRaises(ValueError):
            analyze(rows,self.start,self.start+timedelta(seconds=60),ZoneInfo("UTC"),self.lower,self.upper,60)
        with self.assertRaises(ValueError):
            self.calculate([(15,-20,0),(0,-20,0)])

    def test_calendar_month_windows_handle_dst_and_leap_year(self):
        now = datetime(2027,1,1,tzinfo=UTC)
        zone = ZoneInfo("Europe/Vienna")
        for month, hours in [("2026-03",31*24-1),("2026-10",31*24+1),("2024-02",29*24)]:
            start,end,_ = month_window(month,zone,now)
            self.assertEqual((end-start).total_seconds(),hours*3600)

    def test_day_lengths_follow_dst(self):
        for month, day, hours in [("2026-03","2026-03-29",23),("2026-10","2026-10-25",25)]:
            zone = ZoneInfo("Europe/Vienna")
            start,end,_ = month_window(month,zone,datetime(2027,1,1,tzinfo=UTC))
            result = analyze([],start,end,zone,self.lower,self.upper,60)
            entry = next(row for row in result["days"] if row["day"]==day)
            self.assertEqual(entry["period_seconds"],hours*3600)

    def test_invalid_future_months_and_partial_current_month(self):
        now = self.start + timedelta(hours=5)
        start,end,calendar_end = month_window("2026-12",ZoneInfo("UTC"),now)
        self.assertEqual(end,now)
        self.assertGreater(calendar_end,end)
        for month in ["../../etc/passwd","2026-13","bad","2027-01"]:
            with self.assertRaises(ValueError):
                month_window(month,ZoneInfo("UTC"),now)

    def test_csv_and_html_include_coverage_and_no_secret(self):
        report = self.calculate([(0,-18,0),(15,-20,1),(30,-20,0)])
        report.update(month="2026-12",timezone="UTC",generated_utc=self.start.isoformat(),
                      lower_limit_c="-22",upper_limit_c="-18",maximum_gap_seconds=60,partial=True)
        raw = csv_report(report)
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
        self.assertIn("unknown_seconds",rows[3])
        self.assertEqual(rows[-1][0],"TOTAL")
        page = report_html(report).decode()
        self.assertIn("Download CSV",page)
        self.assertIn("Unknown time",page)
        self.assertIn("report.csv?month=2026-12",page)
        self.assertNotIn("INFLUX_TOKEN",page)

    def test_report_cache_avoids_requery(self):
        env = {"REPORT_TIMEZONE":"UTC"}
        service = Reports(env)
        with patch.object(service,"records",return_value=[]) as records:
            first = service.get("2020-01")
            second = service.get("2020-01")
        self.assertIs(first,second)
        records.assert_called_once()

    def test_reverse_proxy_prefix_is_used_in_report_navigation(self):
        service = Reports({"GRAFANA_ROOT_URL": "http://heros3.mbi.oeaw.ac.at/grafana/"})
        self.assertEqual(service.home_path, "/grafana/")
        report = self.calculate([])
        report.update(month="2026-12", timezone="UTC", generated_utc=self.start.isoformat(),
                      lower_limit_c="-22", upper_limit_c="-18", maximum_gap_seconds=60, partial=True)
        page = report_html(report, service.home_path).decode()
        self.assertIn('href="/grafana/"', page)
        self.assertIn('href="report.csv?month=2026-12"', page)

    def test_streamed_database_error_is_not_an_empty_successful_report(self):
        service = Reports({"INFLUX_URL": "http://database.invalid", "INFLUX_TOKEN": "fake-secret",
                           "INFLUX_ORG": "test", "INFLUX_BUCKET": "test"})
        with patch("server.urlopen", return_value=io.BytesIO(b"error,reference\nquery failed,test\n")):
            with self.assertRaises(RuntimeError):
                list(service.records(self.start, self.start + timedelta(seconds=60)))
