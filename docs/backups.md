# Automatic backups and verified restore

## Schedule and retention

The `backup` service makes the first backup on its first start, then runs daily at **03:00 Europe/Vienna**. The IANA timezone follows daylight saving changes. It saves the local date of the last successful job, so restarting does not cause a second daily backup. If the machine misses its scheduled time, it catches up after startup. A failed job retries after 300 seconds by default.

The default retention is the latest **14 successful verified snapshots**, not 14 arbitrary directories. Old snapshots are rotated only after a new successful snapshot. Unknown folders, incomplete work, symlinks and unverifiable snapshots are not automatically deleted. This means corrupt/unknown folders can consume extra space and require review. Minimum free space is checked before starting, but a growing backup can still exhaust storage and fail safely.

Set these in `.env`, then recreate the backup service:

```dotenv
BACKUP_DIR=./backups
BACKUP_TIME=03:00
BACKUP_TIMEZONE=Europe/Vienna
BACKUP_KEEP=14
BACKUP_RETRY_SECONDS=300
BACKUP_MIN_FREE_MB=256
BACKUP_TIMEOUT_SECONDS=3600
```

```bash
docker compose up -d --build backup
docker compose logs --tail 40 backup
docker compose exec backup python /app/backup.py --status
docker compose exec backup python /app/backup.py --once
```

Scheduled and manual jobs share a file lock, so they cannot overlap. Routine successful backups are logged; a failed backup sends one `BACKUP ALARM` per channel to Slack and WhatsApp. After a successful retry, previously notified channels receive one `BACKUP RESTORED`. Failed notifications retry independently. If the entire host or its internet connection is unavailable, the backup service cannot notify; use the separate external watchdog for host availability.

## Contents and consistency

Each completed `snapshot-...` directory contains:

- `influx/`: native InfluxDB 2.7 backup of data and metadata, using the original operator token.
- `grafana/grafana.db`: a SQLite online-backup snapshot, checked with `PRAGMA quick_check`.
- Other Grafana volume files, including installed plugins and rendered dashboards.
- `poller-state/`: complete JSON incident state, including watchdog state and recipient tracking.
- `influx-config/`: saved Influx CLI/server configuration files.
- `config/.env` and `config/compose.yaml`: the private deployment configuration.
- `manifest.json`: inventory, file sizes, executable permissions, SHA-256 integrity checks and a known source temperature reference sample for the restore drill.

Sources are mounted read-only. The backup service does not receive the Docker socket and does not stop or change the live services. InfluxDB uses its [native backup API](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/); Grafana's main SQLite database uses [SQLite's online backup API](https://www.sqlite.org/backup.html), rather than copying an active database file directly. Component snapshots occur at slightly different times; this is not a single globally frozen instant. Plugins with their own active databases need their own backup method.

Snapshots are written to a temporary directory, published only once complete, then verified before being counted successful. Checksums detect accidental corruption; they do not authenticate an untrusted backup. Keep the directory private: backups contain credentials and telemetry **without additional encryption**. Linux files are restricted to the owner; on Windows, protection depends on the host folder ACLs. The directory is excluded from Git and Docker build contexts.

Local backups do not protect against loss of the same host/disk. Set `BACKUP_DIR` to an appropriate protected mounted destination, or separately copy completed snapshots to another protected device. No off-site destination is configured automatically.

## Verify a snapshot without restoring

```bash
docker compose exec backup python /app/backup.py --verify /backups/SNAPSHOT_NAME
```

Use the full completed snapshot name from `--status` or the backup directory. Verification checks the file inventory, checksums, Grafana SQLite and JSON incident state. It does not by itself prove a successful database restore; use the drill below for that.

## Isolated restore drill

Use this before relying on backups and after material database upgrades. It creates a separate `liebherr-restore-check` project and fresh volumes. It never mounts production volumes, starts no poller/watchdog, and disables Grafana's notification scheduler. The restored UI is bound to **localhost:3100**, not exposed to the LAN. Source snapshots are mounted read-only.

The restore helper refuses non-empty file destinations. Its native database restore is restricted to the hostname `restore-influxdb:8086`. Never attach production volumes to this stack or change that host guard.

Use the **original snapshot's operator token** for both target initialization and restore, as required by [InfluxDB full restore](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/). The commands below load the snapshot's `.env`, so credentials never appear in command arguments. Use compatible database versions and source code when restoring an older snapshot; this format currently targets InfluxDB 2.7 and Grafana 13.2.1.

On Debian, in the repository directory (prefix Docker commands with `sudo` if required):

```bash
export RESTORE_SNAPSHOT="$(realpath backups/SNAPSHOT_NAME)"
snapshot_env="$RESTORE_SNAPSHOT/config/.env"
docker compose --env-file "$snapshot_env" -f compose.restore-test.yaml build restore-files restore-db verify-restore restore-grafana
docker compose --env-file "$snapshot_env" -f compose.restore-test.yaml run --rm --no-deps restore-files
docker compose --env-file "$snapshot_env" -f compose.restore-test.yaml up -d restore-influxdb
docker compose --env-file "$snapshot_env" -f compose.restore-test.yaml run --rm restore-db
docker compose --env-file "$snapshot_env" -f compose.restore-test.yaml up -d restore-grafana
# Wait until http://localhost:3100/api/health reports database: ok, then:
docker compose --env-file "$snapshot_env" -f compose.restore-test.yaml run --rm --no-deps verify-restore
```

On Windows PowerShell, set the path this way, then use the same Docker commands:

```powershell
$env:RESTORE_SNAPSHOT = (Resolve-Path .\backups\SNAPSHOT_NAME).Path
$snapshot_env = Join-Path $env:RESTORE_SNAPSHOT 'config\.env'
```

Run the drill from this repository's directory. If migrating an original Windows deployment, its backup directory may be outside the new checkout; set the absolute snapshot path accordingly. A second drill refuses the populated destination volumes. Use a fresh project name and inspect the resulting volume names, or deliberately remove only the old isolated test volumes after confirming they are no longer needed. Do not remove live volumes.

Verification confirms a known pre-backup sample exists in restored InfluxDB, checks Grafana database health, and confirms the dashboard loads. Also inspect historical data at `http://localhost:3100`. The snapshot's incident-state JSON is checked and restored with poller ownership preserved. A source database with no telemetry cannot provide a sample comparison; inspect that case explicitly.

This procedure was exercised against the live Windows deployment using InfluxDB 2.7 and Grafana 13.2.1. The original two-dashboard restore drill matched the original temperature reference sample, loaded both then-existing dashboards, preserved 24 plugin executables and retained poller-state UID 10001. The automated suite includes 14 backup tests on Linux and 61 poller/alert tests. Repeat the drill on the Debian server after migration. If you choose a different test project name, update the external volume names in the cutover override before using it.

Stop the isolated services afterward without deleting the restored volumes:

```bash
docker compose --env-file "$snapshot_env" -f compose.restore-test.yaml stop
```

## Recovery cutover after a real failure

Perform the successful drill first on the target server. The isolated restored volumes can then be attached to a production stack through `compose.restore-volumes.yaml`, which explicitly maps the four application volumes to those `liebherr-restore-check_...` volumes. It uses the freshly initialized Influx CLI config volume; the saved original config files remain separately available for comparison. Review and reapply custom server settings if they existed.

1. Keep the original application stopped, preserving its volumes for rollback.
2. Stop the isolated restore services so the restored databases are not opened by two servers.
3. Use a fresh checkout of the compatible project version and privately copy the snapshot's `.env` into it. Confirm the current fridge address and notification destinations.
4. Start the recovered stack with the override:

```bash
docker compose -p liebherr-recovered -f compose.yaml -f compose.restore-volumes.yaml up -d --build
docker compose -p liebherr-recovered -f compose.yaml -f compose.restore-volumes.yaml ps
```

Port 3000 must be free. Keep using both Compose files and the same project name for subsequent management. Do not run both the original and recovered pollers; that duplicates monitoring and notifications. Review current alarm state and fresh samples after recovery. Keep the original deployment stopped and do not delete any original volumes until recovery is accepted. Data collected after the snapshot is not in that backup.
