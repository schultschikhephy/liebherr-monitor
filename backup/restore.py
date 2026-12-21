"""Restore only into empty file targets and the isolated restore-influxdb host."""
import argparse
import json
import os
import shutil
import subprocess
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import urlopen

from backup import influx_query, regular_files, verify_snapshot


def restore_files(snapshot, targets):
    snapshot, targets = Path(snapshot).resolve(), Path(targets).resolve()
    manifest = verify_snapshot(snapshot, allow_mounted_name=True)
    if targets.is_relative_to(snapshot) or snapshot.is_relative_to(targets):
        raise ValueError("Restore target must be separate from the snapshot")
    groups = {"grafana": 472, "poller-state": 10001, "influx-config": 0, "config": 0}
    # Preflight ALL destinations before creating any files. Never overwrite.
    for group in groups:
        path = targets / group
        if path.is_symlink() or (path.exists() and (not path.is_dir() or any(path.iterdir()))):
            raise ValueError("Restore destinations must be empty directories")
    for group, owner in groups.items():
        target = targets / group
        target.mkdir(parents=True, exist_ok=True, mode=0o700)
        source = snapshot / group
        if source.exists():
            for path in regular_files(source):
                result = target / path.relative_to(source)
                result.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                with path.open("rb") as origin, result.open("xb") as destination:
                    shutil.copyfileobj(origin, destination)
                member = path.relative_to(snapshot).as_posix()
                result.chmod(0o700 if manifest["files"][member].get("executable", False) else 0o600)
        if hasattr(os, "chown"):
            for path in [target, *target.rglob("*")]:
                os.chown(path, owner, owner)
    print("Restored Grafana, alert state, Influx configuration and private configuration into empty targets.")


def isolated_host(env):
    url = urlparse(env["INFLUX_URL"])
    if url.scheme != "http" or url.hostname != "restore-influxdb" or url.port != 8086:
        raise ValueError("Database restore is restricted to http://restore-influxdb:8086")


def restore_influx(snapshot, env):
    verify_snapshot(snapshot, allow_mounted_name=True)
    isolated_host(env)
    process_env = dict(os.environ, INFLUX_HOST=env["INFLUX_URL"], INFLUX_TOKEN=env["INFLUX_TOKEN"])
    result = subprocess.run(["influx", "restore", "--full", str(Path(snapshot) / "influx")],
                            env=process_env, capture_output=True, timeout=3600)
    if result.returncode:
        raise RuntimeError("Native restore failed; check the snapshot's original operator token")
    print("Native InfluxDB restore completed on the isolated target.")


def verify_restored(snapshot, env):
    manifest = verify_snapshot(snapshot, allow_mounted_name=True)
    isolated_host(env)
    probe = manifest.get("reference_sample")
    query = (f"from(bucket: {json.dumps(env['INFLUX_BUCKET'])}) |> range(start: 0) "
             '|> filter(fn: (r) => r._measurement == "fridge_zone_state" '
             'and r._field == "temp_displayed" and r.zone == "0"')
    if probe:
        query += f' and r._time == time(v: {json.dumps(probe["time"])})'
    query += ') |> last()'
    rows = influx_query(env, query)
    if probe and not any(row.get("_time") == probe["time"] and
                         Decimal(row["_value"]) == Decimal(probe["value"]) for row in rows):
        raise ValueError("Known source temperature reading missing from restored database")
    with urlopen(env.get("GRAFANA_URL", "http://restore-grafana:3000").rstrip("/") + "/api/health", timeout=10) as response:
        if json.load(response).get("database") != "ok":
            raise ValueError("Restored Grafana database is not healthy")
    for uid in ["liebherr-fridge-overview", "liebherr-fridge-operations"]:
        with urlopen(env.get("GRAFANA_URL", "http://restore-grafana:3000").rstrip("/") + "/api/dashboards/uid/" + uid, timeout=10) as response:
            if not json.load(response).get("dashboard", {}).get("uid") == uid:
                raise ValueError("Restored Grafana dashboard missing")
    print("Restore verified: source reference sample present, Grafana database healthy, both dashboards available.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot", default="/snapshot")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--files", action="store_true")
    mode.add_argument("--influx", action="store_true")
    mode.add_argument("--verify", action="store_true")
    parser.add_argument("--targets", default="/restore")
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if args.files:
            restore_files(args.snapshot, args.targets)
        elif args.influx:
            restore_influx(args.snapshot, os.environ)
        else:
            verify_restored(args.snapshot, os.environ)
    except Exception as exc:
        print(f"Restore/check failed ({type(exc).__name__}). No live services are targeted.", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
