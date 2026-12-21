# Operation and troubleshooting

Run commands in the directory containing `compose.yaml`. On Debian use `sudo docker` if required.

## Common commands

```bash
docker compose ps -a
docker compose logs --tail 80 lh-poller
docker compose logs --tail 80 grafana
docker compose logs --tail 40 watchdog
docker compose logs --tail 40 backup
docker compose logs --tail 40 reports
docker compose logs --tail 40 gateway
docker compose exec lh-poller python /app/settings.py --check
docker compose up -d --build
docker compose stop
```

After updating source with `git pull --ff-only`, run `docker compose up -d --build`. Back up data before upgrades; the stack uses version tags which may receive upstream updates. InfluxDB is kept on the 2.7 line because the dashboards use Flux.

Thresholds, door duration, polling/monitoring intervals and notification destinations can be changed in `.env`. Follow the [validation and recreation steps](configuration.md#change-operating-settings); a plain container restart does not reload new settings. Watchdog settings can be checked with `docker compose exec watchdog python /app/settings.py --check --mode data`. Use `--mode http` for the external watchdog.

Never run `docker compose down -v` unless you intend to delete the database, dashboards and alert state. A normal `docker compose down` preserves named volumes. Do not run volume pruning while retaining backups only in those volumes.

## Grafana is unavailable

- Check `docker compose ps -a`, Grafana logs and gateway logs first. The gateway now owns port 3000.
- On the server use `http://localhost:3000`; from another PC use `http://SERVER_IP:3000`.
- Check for another service occupying port 3000 and inspect network/firewall rules.
- An `exec ... grafana-entrypoint.sh: no such file or directory` error can mean Windows line endings in the script. This repository sets LF in `.gitattributes` and strips CRLF during the Grafana image build. Rebuild with `docker compose build --no-cache grafana` and recreate Grafana.

## No data or no notification

- `Data written` confirms an InfluxDB write, not notification delivery.
- Check the appliance Local API using the server, not just another workstation.
- Startup logs report the fixed alarm limits and which channels have nonempty configuration. No 0.1°C change rule is present.
- Manual tests in the README send real test messages. They do not change temperature or incident state.
- CallMeBot must confirm that a message was queued; HTTP 200 alone is insufficient. Verify the activated number/key and provider availability if it rejects a request.
- A provider's accepted/queued response is not a delivery receipt. Check the recipient app.
- Rebuild and recreate the poller if it sends old alert wording. Check for additional old deployments if that continues.
- A sustained temperature incident does not repeat after a successful notification. A recovery is sent when an observed reading is strictly inside the limits. Invalid/missing temperature readings do not trigger recovery.

Each channel persists its own incident state in `poller-state`. Slack uses `slack.json`; WhatsApp uses a recipient-specific filename. Do not delete these files to test delivery: doing so can generate duplicate alarms. Use the manual test commands instead.

The watchdog saves its independent channel incident flags in `watchdog-data.json` in the same volume. `docker compose exec watchdog python /app/watchdog.py --check` queries freshness without sending messages or changing incident state. Check its logs if data is missing. For planned maintenance, stop `watchdog` before stopping collection; start it again afterward. See [Monitoring](monitoring.md).

There is no application cooldown. Failed sends can retry on subsequent polls while the condition still applies; provider-side rate limits may still apply. If the condition clears before an unsent alarm is accepted, a stale alarm is not sent later. Short openings or brief temperature excursions between polls may not be observed.

## Stored data and backups

| Volume suffix | Contents |
| --- | --- |
| `influx-data` | Temperature and state history, InfluxDB metadata and credentials |
| `influx-config` | InfluxDB configuration |
| `grafana-data` | Grafana users, database and settings |
| `poller-state` | Per-channel incident tracking |

The Compose project name is `liebherr-monitor`, so the default volume names begin with `liebherr-monitor_`. Inspect actual mounts before backing up. Keep backups private: they contain credentials and telemetry. A consistent cold backup and restore procedure is in [Migration](migration.md).

Automatic online backups now run in the separate `backup` service. It writes completed verified snapshots under `BACKUP_DIR` and retains the latest `BACKUP_KEEP` successful snapshots. Use `docker compose exec backup python /app/backup.py --status` for a credential-safe summary, or `--once` for a manual backup using the same lock as the scheduler. Read [Backups and restore](backups.md) before recovery. Never run backup/restore commands from an unrelated Compose project.

## Monthly reports

Use the dashboard link or `/reports/` on the same host/port. Choose a month and download CSV. Report data is reconstructed from retained readings, with unknown time and coverage shown explicitly. A report error should be investigated through `docker compose logs --tail 40 reports`; Grafana data remains served independently through the gateway. See [Monthly reports](monthly-reports.md).
