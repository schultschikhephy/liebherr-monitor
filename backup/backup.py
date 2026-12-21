"""Online component snapshots, bounded retention and a persistent daily scheduler."""
import argparse
import contextlib
import csv
import hashlib
import io
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path, PurePosixPath
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

if (Path(__file__).resolve().parents[1] / "poller").is_dir():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "poller"))
from settings import positive_integer, validate_service_settings
from watchdog import notification_senders

OWNER = "liebherr-monitor-backup"
SNAPSHOT = re.compile(r"snapshot-[0-9]{8}T[0-9]{12}Z$")


def atomic_json(path, data):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2), encoding="utf-8")
    temporary.chmod(0o600)
    os.replace(temporary, path)


def safe_relative(name):
    path = PurePosixPath(name)
    if not name or path.is_absolute() or any(p in ("", ".", "..") for p in path.parts) or "\\" in name or ":" in name:
        raise ValueError("Invalid snapshot member path")
    return path


def regular_files(root):
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError("Snapshot sources must not contain symbolic links")
        if path.is_file():
            yield path


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def copy_tree(source, destination, excluded=()):
    if not source.is_dir():
        raise ValueError("Required backup source is missing")
    executables = set()
    for path in regular_files(source):
        relative = path.relative_to(source)
        if relative.as_posix() in excluded:
            continue
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if path.suffix == ".json":
            # Poller state files are atomically replaced; snapshot complete JSON.
            data = path.read_bytes()
            json.loads(data)
            target.write_bytes(data)
        else:
            shutil.copyfile(path, target)
        executable = bool(path.stat().st_mode & 0o111)
        target.chmod(0o700 if executable else 0o600)
        if executable:
            executables.add(relative.as_posix())
    return executables


def sqlite_snapshot(source, destination, timeout=60):
    if not source.is_file():
        raise ValueError("Grafana SQLite database is missing")
    destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    started = time.monotonic()
    def progress(_status, _remaining, _total):
        if time.monotonic() - started > timeout:
            raise TimeoutError("SQLite backup deadline exceeded")
    with contextlib.closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True, timeout=5)) as origin:
        with contextlib.closing(sqlite3.connect(destination)) as target:
            origin.backup(target, pages=128, progress=progress, sleep=0.1)
            target.commit()
            if target.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise ValueError("SQLite snapshot integrity check failed")
    destination.chmod(0o600)


def influx_query(env, query):
    url = env["INFLUX_URL"].rstrip("/") + "/api/v2/query?" + urlencode({"org": env["INFLUX_ORG"]})
    request = Request(url, data=json.dumps({"query": query, "type": "flux"}).encode(),
                      headers={"Authorization": "Token " + env["INFLUX_TOKEN"],
                               "Content-Type": "application/json", "Accept": "application/csv"})
    with urlopen(request, timeout=30) as response:
        text = response.read().decode("utf-8")
    lines = [line for line in text.splitlines() if line and not line.startswith("#")]
    return [row for row in csv.DictReader(lines) if row.get("_time") not in (None, "_time")]


def reference_sample(env):
    query = (f"from(bucket: {json.dumps(env['INFLUX_BUCKET'])}) |> range(start: 0) "
             '|> filter(fn: (r) => r._measurement == "fridge_zone_state" '
             'and r._field == "temp_displayed" and r.zone == "0") |> last()')
    rows = [row for row in influx_query(env, query) if math.isfinite(float(row["_value"]))]
    if not rows:
        return None
    row = max(rows, key=lambda value: datetime.fromisoformat(value["_time"].replace("Z", "+00:00")))
    return {"time": row["_time"], "value": row["_value"]}


def native_backup(env, destination, timeout):
    process_env = dict(os.environ, INFLUX_HOST=env["INFLUX_URL"], INFLUX_TOKEN=env["INFLUX_TOKEN"])
    completed = subprocess.run(["influx", "backup", str(destination)], env=process_env,
                               capture_output=True, timeout=timeout)
    if completed.returncode:
        raise RuntimeError("InfluxDB native backup failed; check operator token and connectivity")


def verify_snapshot(path, allow_mounted_name=False):
    path = Path(path).resolve()
    manifest_path = path / "manifest.json"
    if manifest_path.is_symlink():
        raise ValueError("Invalid snapshot manifest")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("managed_by") != OWNER or manifest.get("format_version") != 1:
        raise ValueError("Unknown backup format")
    snapshot_id = manifest.get("snapshot_id", "")
    if not SNAPSHOT.fullmatch(snapshot_id) or (not allow_mounted_name and snapshot_id != path.name):
        raise ValueError("Snapshot identity mismatch")
    expected = manifest.get("files", {})
    if not isinstance(expected, dict) or not expected:
        raise ValueError("Snapshot inventory is missing")
    for name, metadata in expected.items():
        relative = safe_relative(name)
        target = path.joinpath(*relative.parts)
        if target.resolve().is_relative_to(path) is False or target.is_symlink():
            raise ValueError("Snapshot file escapes its directory")
        if not target.is_file() or target.stat().st_size != metadata["size"] or digest(target) != metadata["sha256"]:
            raise ValueError("Snapshot file integrity check failed")
        if "executable" in metadata and not isinstance(metadata["executable"], bool):
            raise ValueError("Invalid snapshot file permissions")
    actual = {file.relative_to(path).as_posix() for file in regular_files(path)} - {"manifest.json"}
    if actual != set(expected):
        raise ValueError("Snapshot contains unlisted files")
    required = {"config/.env", "config/compose.yaml", "grafana/grafana.db"}
    if not required.issubset(expected) or not any(name.startswith("influx/") for name in expected):
        raise ValueError("Snapshot is incomplete")
    with contextlib.closing(sqlite3.connect((path / "grafana/grafana.db").as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise ValueError("Grafana SQLite integrity check failed")
    for name in expected:
        if name.startswith("poller-state/") and name.endswith(".json"):
            json.loads((path / name).read_bytes())
    return manifest


class BackupBusy(RuntimeError):
    pass


@contextlib.contextmanager
def backup_lock(root):
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (root / ".backup.lock").open("a+b") as stream:
        if os.name == "nt":
            import msvcrt
            if os.fstat(stream.fileno()).st_size == 0:
                stream.write(b"0"); stream.flush()
            stream.seek(0)
            try:
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                raise BackupBusy("Another backup is running") from None
            try:
                yield
            finally:
                stream.seek(0); msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            try:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise BackupBusy("Another backup is running") from None
            try:
                yield
            finally:
                fcntl.flock(stream, fcntl.LOCK_UN)


class BackupManager:
    def __init__(self, env, root=Path("/backups"), sources=Path("/sources"),
                 runner=native_backup, probe=reference_sample, clock=time.time, senders=None):
        self.env = env
        self.root = Path(root).resolve()
        self.sources = Path(sources).resolve()
        self.runner, self.probe, self.clock = runner, probe, clock
        self.keep = positive_integer(env, "BACKUP_KEEP", 14)
        self.timeout = positive_integer(env, "BACKUP_TIMEOUT_SECONDS", 3600)
        self.retry = positive_integer(env, "BACKUP_RETRY_SECONDS", 300)
        self.minimum_free = positive_integer(env, "BACKUP_MIN_FREE_MB", 256) * 1024 * 1024
        self.zone = ZoneInfo(env.get("BACKUP_TIMEZONE", "Europe/Vienna"))
        self.daily = env.get("BACKUP_TIME", "03:00")
        if not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", self.daily):
            raise ValueError("BACKUP_TIME must be HH:MM in 24-hour format")
        self.senders = notification_senders(env) if senders is None else senders
        self.state_path = self.root / ".scheduler-state.json"

    def load_state(self):
        try:
            state = json.loads(self.state_path.read_text(encoding="utf-8"))
            if not isinstance(state, dict) or not isinstance(state.get("notified", {}), dict):
                raise ValueError()
            return state
        except FileNotFoundError:
            return {"notified": {}}

    def due(self, state):
        now = self.clock()
        if now - state.get("last_attempt", 0) < self.retry:
            return False
        if not state.get("last_success_date"):
            return True
        local = datetime.fromtimestamp(now, self.zone)
        return local.date().isoformat() > state["last_success_date"] and local.strftime("%H:%M") >= self.daily

    def notify(self, state):
        failed = state.get("failed", False)
        flags = state.setdefault("notified", {})
        for channel, send in self.senders.items():
            if failed and not flags.get(channel, False):
                text = "BACKUP ALARM: Liebherr freezer backup failed. Check the backup service logs and available disk space."
            elif not failed and flags.get(channel, False):
                text = "BACKUP RESTORED: A new verified Liebherr freezer backup has completed successfully."
            else:
                continue
            try:
                send(text)
            except Exception as exc:
                print(f"Backup {channel.split('-')[0]} notification failed ({type(exc).__name__}).", flush=True)
            else:
                flags[channel] = failed
                atomic_json(self.state_path, state)

    def create_snapshot(self):
        if shutil.disk_usage(self.root).free < self.minimum_free:
            raise OSError("Insufficient backup disk space")
        snapshot_id = "snapshot-" + datetime.fromtimestamp(self.clock(), ZoneInfo("UTC")).strftime("%Y%m%dT%H%M%S%fZ")
        pending = self.root / (".incomplete-" + uuid.uuid4().hex)
        final = self.root / snapshot_id
        if final.exists():
            raise ValueError("Snapshot already exists")
        pending.mkdir(mode=0o700)
        try:
            print("Backup stage: reference sample and native InfluxDB snapshot.", flush=True)
            probe = self.probe(self.env)
            self.runner(self.env, pending / "influx", self.timeout)
            if not any((pending / "influx").rglob("*")):
                raise ValueError("InfluxDB backup is empty")
            print("Backup stage: Grafana files and online SQLite snapshot.", flush=True)
            grafana_executables = copy_tree(self.sources / "grafana", pending / "grafana",
                                           excluded=("grafana.db", "grafana.db-wal", "grafana.db-shm"))
            sqlite_snapshot(self.sources / "grafana/grafana.db", pending / "grafana/grafana.db")
            print("Backup stage: alert state, private configuration and checksums.", flush=True)
            copy_tree(self.sources / "poller-state", pending / "poller-state")
            copy_tree(self.sources / "influx-config", pending / "influx-config")
            copy_tree(self.sources / "config", pending / "config")
            executable_members = {"grafana/" + name for name in grafana_executables}
            files = {path.relative_to(pending).as_posix(): {"size": path.stat().st_size, "sha256": digest(path),
                                                        "executable": path.relative_to(pending).as_posix() in executable_members}
                     for path in regular_files(pending)}
            manifest = {"managed_by": OWNER, "format_version": 1, "snapshot_id": snapshot_id,
                        "created_utc": datetime.fromtimestamp(self.clock(), ZoneInfo("UTC")).isoformat(),
                        "influx_image": "influxdb:2.7", "grafana_image": "grafana/grafana:13.2.1",
                        "reference_sample": probe, "files": files}
            atomic_json(pending / "manifest.json", manifest)
            os.replace(pending, final)
            try:
                print("Backup stage: integrity verification.", flush=True)
                verify_snapshot(final)
            except Exception:
                os.replace(final, pending)
                raise
            return final
        finally:
            if pending.exists() and pending.parent.resolve() == self.root and not pending.is_symlink():
                shutil.rmtree(pending)

    def rotate(self):
        snapshots = []
        for path in self.root.iterdir():
            if path.is_symlink() or not path.is_dir() or not SNAPSHOT.fullmatch(path.name):
                continue
            try:
                verify_snapshot(path)
            except Exception:
                # Never delete unknown, incomplete or unverifiable data automatically.
                continue
            snapshots.append(path)
        for path in sorted(snapshots, key=lambda value: value.name, reverse=True)[self.keep:]:
            if path.parent.resolve() != self.root or path.is_symlink():
                raise ValueError("Unsafe retention target")
            shutil.rmtree(path)

    def tick(self, force=False, notify=True):
        with backup_lock(self.root):
            state = self.load_state()
            if force or self.due(state):
                state["last_attempt"] = self.clock()
                atomic_json(self.state_path, state)
                try:
                    snapshot = self.create_snapshot()
                    self.rotate()
                except Exception as exc:
                    state["failed"] = True
                    state["last_error_type"] = type(exc).__name__
                    print(f"Backup failed ({type(exc).__name__}); sources unchanged.", flush=True)
                else:
                    state.update(failed=False, last_success_date=datetime.fromtimestamp(self.clock(), self.zone).date().isoformat(),
                                 last_snapshot=snapshot.name, last_success_utc=datetime.fromtimestamp(self.clock(), ZoneInfo("UTC")).isoformat())
                    state.pop("last_error_type", None)
                    print(f"Verified backup completed: {snapshot.name}", flush=True)
                atomic_json(self.state_path, state)
            if notify:
                self.notify(state)
            return not state.get("failed", False)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--no-notify", action="store_true", help="Suppress notifications for a controlled backup check")
    parser.add_argument("--verify", metavar="SNAPSHOT")
    parser.add_argument("--status", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    root = Path(os.getenv("BACKUP_ROOT", "/backups"))
    if args.verify:
        manifest = verify_snapshot(Path(args.verify))
        print(f"Snapshot verified: {manifest['snapshot_id']}; {len(manifest['files'])} files.")
        return 0
    if args.status:
        state = json.loads((root / ".scheduler-state.json").read_text())
        summary = {key: value for key, value in state.items() if key != "notified"}
        summary["notification_state"] = {key.split('-')[0]: value for key, value in state.get("notified", {}).items()}
        print(json.dumps(summary, indent=2))
        return 0
    validate_service_settings(os.environ, "data")
    manager = BackupManager(os.environ, root=root)
    print(f"Backups scheduled daily at {manager.daily} {manager.zone.key}; keep {manager.keep} verified snapshots.", flush=True)
    while True:
        try:
            success = manager.tick(force=args.once, notify=not args.no_notify)
        except BackupBusy:
            print("Another backup is running; skipped.", flush=True)
            success = False
        if args.once:
            return 0 if success else 1
        time.sleep(30)


if __name__ == "__main__":
    raise SystemExit(main())
