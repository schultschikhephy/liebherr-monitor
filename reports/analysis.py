"""Bounded sampled-interval estimates, split at local calendar boundaries."""
import csv
import io
import math
import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal

UTC = timezone.utc


def month_window(month, zone, now):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}", month):
        raise ValueError("Month must be YYYY-MM")
    year, number = map(int, month.split("-"))
    if not 2000 <= year <= 2100 or not 1 <= number <= 12:
        raise ValueError("Invalid month")
    start = datetime(year, number, 1, tzinfo=zone).astimezone(UTC)
    end = datetime(year + (number == 12), 1 if number == 12 else number + 1, 1, tzinfo=zone).astimezone(UTC)
    if start >= now:
        raise ValueError("Future months are not available")
    return start, min(end, now), end


def blank(day, seconds):
    return dict(day=day, period_seconds=seconds, observed_seconds=0.0, high_seconds=0.0,
                low_seconds=0.0, inside_seconds=0.0, door_observed_seconds=0.0,
                door_open_seconds=0.0, door_openings=0, readings=0, total_temperature=0.0,
                minimum_temperature=None, maximum_temperature=None)


def finite(value):
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def analyze(records, start, end, zone, lower, upper, max_gap):
    days = {}
    cursor = start.astimezone(zone).date()
    while True:
        a = datetime.combine(cursor, datetime.min.time(), zone).astimezone(UTC)
        b = datetime.combine(cursor + timedelta(days=1), datetime.min.time(), zone).astimezone(UTC)
        seconds = max(0.0, (min(b, end) - max(a, start)).total_seconds())
        if a >= end:
            break
        if seconds > 0:
            days[cursor.isoformat()] = blank(cursor.isoformat(), seconds)
        cursor += timedelta(days=1)

    def allocate(a, b, field):
        a, b = max(a, start), min(b, end)
        while a < b:
            local_day = a.astimezone(zone).date()
            midnight = datetime.combine(local_day + timedelta(days=1), datetime.min.time(), zone).astimezone(UTC)
            stop = min(b, midnight)
            days[local_day.isoformat()][field] += (stop - a).total_seconds()
            a = stop

    previous = None
    device = None
    for record in records:
        timestamp = record["time"]
        serial = record.get("serial", "unknown")
        if device is not None and device != serial:
            raise ValueError("Multiple appliances in report range are not supported")
        device = serial
        value = finite(record.get("temperature"))
        door = record.get("door")
        door = door if type(door) is int and door in (0, 1) else None
        if start <= timestamp < end:
            day = days[timestamp.astimezone(zone).date().isoformat()]
            if value is not None:
                day["readings"] += 1
                day["total_temperature"] += value
                for field, function in [("minimum_temperature", min), ("maximum_temperature", max)]:
                    day[field] = value if day[field] is None else function(day[field], value)
        if previous is not None:
            gap = (timestamp - previous["time"]).total_seconds()
            if gap < 0:
                raise ValueError("Report records must be ordered")
            if 0 < gap <= max_gap:
                a, b = previous["time"], timestamp
                old = finite(previous.get("temperature"))
                if old is not None and value is not None:
                    allocate(a, b, "observed_seconds")
                    state = "low_seconds" if Decimal(str(old)) <= lower else ("high_seconds" if Decimal(str(old)) >= upper else "inside_seconds")
                    allocate(a, b, state)
                prior_door = previous.get("door")
                if type(prior_door) is int and prior_door in (0, 1) and door is not None:
                    allocate(a, b, "door_observed_seconds")
                    if prior_door == 1:
                        allocate(a, b, "door_open_seconds")
                    if prior_door == 0 and door == 1 and start <= timestamp < end:
                        days[timestamp.astimezone(zone).date().isoformat()]["door_openings"] += 1
        previous = record
    totals = blank("TOTAL", sum(d["period_seconds"] for d in days.values()))
    for day in days.values():
        for field in ["observed_seconds", "high_seconds", "low_seconds", "inside_seconds", "door_observed_seconds",
                      "door_open_seconds", "door_openings", "readings", "total_temperature"]:
            totals[field] += day[field]
        if day["minimum_temperature"] is not None:
            totals["minimum_temperature"] = day["minimum_temperature"] if totals["minimum_temperature"] is None else min(totals["minimum_temperature"], day["minimum_temperature"])
            totals["maximum_temperature"] = day["maximum_temperature"] if totals["maximum_temperature"] is None else max(totals["maximum_temperature"], day["maximum_temperature"])
    for day in [*days.values(), totals]:
        day["outside_seconds"] = day["high_seconds"] + day["low_seconds"]
        day["unknown_seconds"] = max(0.0, day["period_seconds"] - day["observed_seconds"])
        day["coverage_percent"] = 100 * day["observed_seconds"] / day["period_seconds"] if day["period_seconds"] else 0.0
        day["outside_percent"] = 100 * day["outside_seconds"] / day["observed_seconds"] if day["observed_seconds"] else None
        day["average_temperature"] = day["total_temperature"] / day["readings"] if day["readings"] else None
    return {"days": list(days.values()), "totals": totals, "serial": device}


def csv_report(report):
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["month", "timezone", "generated_utc", "lower_limit_c", "upper_limit_c", "maximum_gap_seconds"])
    writer.writerow([report[k] for k in ["month", "timezone", "generated_utc", "lower_limit_c", "upper_limit_c", "maximum_gap_seconds"]])
    writer.writerow([])
    fields = ["day", "period_seconds", "readings", "average_temperature", "minimum_temperature", "maximum_temperature",
              "observed_seconds", "inside_seconds", "high_seconds", "low_seconds", "outside_seconds",
              "unknown_seconds", "coverage_percent", "outside_percent", "door_observed_seconds", "door_open_seconds", "door_openings"]
    writer.writerow(fields)
    for day in [*report["days"], report["totals"]]:
        writer.writerow(["" if day[k] is None else (round(day[k], 3) if isinstance(day[k], float) else day[k]) for k in fields])
    return output.getvalue().encode("utf-8-sig")
