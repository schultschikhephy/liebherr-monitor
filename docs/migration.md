# Move the existing Windows deployment to Debian

Copying source does not copy Docker volumes. Choose a fresh database or migrate all four volumes. Existing Windows project volume names normally begin with `liebherr_`; this repository uses `liebherr-monitor_`.

For the newer automatic snapshot format, use [Backups and verified restore](backups.md). The cold-volume archives below remain a separate migration option.

Stop the old deployment before the final backup and keep it stopped after switching to Debian. Running both pollers can duplicate notifications. Never use `down -v` during migration.

## Fresh history

Follow [Debian deployment](debian.md), using the existing `.env` settings copied privately to the server. The new server starts with empty history and incident state, so it may send a new alarm if the fridge is already outside the limits.

## Preserve history and incident state

These steps assume the old Windows Compose project is named `liebherr`, matching the original container names. Verify with `docker compose ps` and `docker volume ls`. If names differ, substitute the actual names. Do not restore into a server already collecting new history: this is a migration to new empty volumes, not a merge.

### 1. Back up on Windows

In PowerShell, open the original directory containing its `compose.yaml`, then:

```powershell
docker compose down
New-Item -ItemType Directory -Path backups -Force | Out-Null
$backupPath = (Resolve-Path backups).Path
$volumeNames = @('influx-data', 'influx-config', 'grafana-data', 'poller-state')
foreach ($name in $volumeNames) {
    docker volume inspect "liebherr_$name" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Missing source volume: liebherr_$name" }
    docker run --rm --mount "type=volume,src=liebherr_$name,dst=/data,readonly" --mount "type=bind,src=$backupPath,dst=/backup" alpine:3.22 tar czpf "/backup/$name.tgz" -C /data .
    if ($LASTEXITCODE -ne 0) { throw "Backup failed: $name" }
}
```

Transfer the four `.tgz` files and the original `.env` privately to the Debian project's directory, placing archives in `backups/`. Use SCP or another approved secure transfer method. Do not commit any of them to Git.

### 2. Restore into new empty Debian volumes

Install Docker and clone this repository first. Stop any containers for this project. The following commands refuse to overwrite existing volumes:

```bash
cd ~/liebherr-monitor
chmod 600 .env
for name in influx-data influx-config grafana-data poller-state; do
  test -s "backups/$name.tgz" || { echo "Missing archive: $name"; exit 1; }
  if sudo docker volume inspect "liebherr-monitor_$name" >/dev/null 2>&1; then
    echo "Destination volume already exists: $name; inspect before restoring."
    exit 1
  fi
done
for name in influx-data influx-config grafana-data poller-state; do
  sudo docker volume create "liebherr-monitor_$name" || exit 1
  sudo docker run --rm \
    --mount "type=volume,src=liebherr-monitor_$name,dst=/data" \
    --mount "type=bind,src=$PWD/backups,dst=/backup,readonly" \
    alpine:3.22 tar xzpf "/backup/$name.tgz" -C /data || exit 1
done
sudo docker compose up -d --build
sudo docker compose ps
sudo docker compose logs --tail 40 lh-poller
```

Use the same CPU architecture and compatible InfluxDB/Grafana versions for this direct filesystem migration. For a different architecture or a database version change, use vendor-supported database backup/restore procedures instead. Preserve numeric ownership in the archives, particularly poller UID 10001.

Confirm historical Grafana data, recent samples and both notification tests before considering the migration complete. Leave the old PC deployment stopped. Its volumes remain available for rollback; any data recorded only on Debian is not automatically copied back.

For future cold backups of this repository, use the same four volume suffixes with source prefix `liebherr-monitor_` instead of `liebherr_`, with all services stopped. See [Docker volume backup guidance](https://docs.docker.com/engine/storage/volumes/#back-up-restore-or-migrate-data-volumes).
