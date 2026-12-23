# Configuration

Copy `.env.example` to `.env`. Keep `.env` outside version control and copy it separately when moving deployments. On Debian set `chmod 600 .env`.

| Setting | Purpose |
| --- | --- |
| `LIEBHERR_API_URL` | Fridge Local API base URL, e.g. `http://FRIDGE_IP:8080` |
| `LIEBHERR_API_TOKEN` | Optional bearer token; leave empty if the API does not require one |
| `TEMP_ALERT_LOW_C` | Shared lower temperature boundary, inclusive alarm; default `-22` |
| `TEMP_ALERT_HIGH_C` | Shared upper temperature boundary, inclusive alarm; default `-18` |
| `POLL_INTERVAL` | Fridge polling delay in positive whole seconds; default `15` |
| `DOOR_OPEN_SECONDS` | Notify after MORE than this many observed-open seconds; default `60` |
| `DOOR_MAX_GAP_SECONDS` | Largest permitted gap between door observations; blank defaults to `max(60, 4 × POLL_INTERVAL)` |
| `INFLUX_PASSWORD` | Initial InfluxDB admin password; at least eight characters |
| `INFLUX_TOKEN` | Initial InfluxDB token shared by poller and Grafana |
| `GRAFANA_PASSWORD` | Initial password for Grafana user `admin` |
| `SLACK_WEBHOOK_URL` | Incoming Webhook for the intended Slack channel |
| `CALLMEBOT_PHONE` | Activated recipient with country code, no spaces, e.g. `+43...` |
| `CALLMEBOT_API_KEY` | API key issued for that specific phone number |
| `WATCHDOG_STALE_SECONDS` | Missing-data alarm delay; default `120` seconds |
| `WATCHDOG_INTERVAL_SECONDS` | Independent health check interval; default `15` seconds |
| `BACKUP_DIR` | Host backup directory, default `./backups`; keep private and outside Git |
| `BACKUP_TIME` | Daily local backup time, `HH:MM`; default `03:00` |
| `BACKUP_TIMEZONE` | IANA timezone; default `Europe/Vienna`, including daylight saving |
| `BACKUP_KEEP` | Number of successful verified snapshots to retain; default `14` |
| `BACKUP_RETRY_SECONDS` | Delay before retrying a failed backup job; default `300` |
| `BACKUP_MIN_FREE_MB` | Required free space before starting a snapshot; default `256` MB |
| `BACKUP_TIMEOUT_SECONDS` | Native InfluxDB backup deadline; default `3600` seconds |
| `REPORT_TIMEZONE` | Calendar timezone for monthly/daily reports; default `Europe/Vienna` |
| `REPORT_MAX_GAP_SECONDS` | Maximum accepted interval for temperature durations/reports; blank follows `DOOR_MAX_GAP_SECONDS` |
| `GRAFANA_ROOT_URL` | Public URL including trailing slash; use `http://heros3.mbi.oeaw.ac.at/grafana/` for the Debian proxy |

The Compose file fixes organization `lh`, bucket `fridge`, and retention `720d`. It requires settings for both notification channels. Operational timings and temperature limits come from `.env`. Nonempty placeholder credentials can still pass syntax validation; replace all example values and test both channels.

## Change operating settings

For example, the current default policy is:

```dotenv
TEMP_ALERT_LOW_C=-22
TEMP_ALERT_HIGH_C=-18
POLL_INTERVAL=15
DOOR_OPEN_SECONDS=60
DOOR_MAX_GAP_SECONDS=
WATCHDOG_STALE_SECONDS=120
WATCHDOG_INTERVAL_SECONDS=15
```

Use positive whole seconds for polling, door duration and an explicit door gap. The watchdog intervals can also be fractional positive seconds. `DOOR_MAX_GAP_SECONDS` must be at least `POLL_INTERVAL`; leaving it empty adjusts it automatically when polling changes. `WATCHDOG_STALE_SECONDS` must exceed both the polling and watchdog check intervals. Keep additional margin for API delays. A longer polling interval also means slower door detection; the configured duration does not remove that sampling delay.

After editing `.env`, validate without sending notifications, then recreate the services:

```bash
docker compose config --quiet
docker compose run --rm --no-deps lh-poller python /app/settings.py --check
docker compose up -d lh-poller watchdog grafana backup reports gateway
```

On Debian, use `sudo docker` if required. The check command prints effective thresholds/timings and channel configuration status, never phone numbers, webhook URLs or API keys. For a newly pulled code version, build the images first with `docker compose build lh-poller watchdog grafana backup reports gateway`. Settings take effect after container recreation; `docker compose restart` alone does not reload environment variables.

Generate a different random hex value for each database/Grafana secret. On Debian, `openssl rand -hex 32` produces one value. In Windows PowerShell:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Initial database and Grafana credentials apply only when their data volumes are empty. Editing `.env` alone does not reset existing users or tokens. During migration, preserve the original credentials together with the original database volumes.

## Grafana access

Anonymous access is enabled with role `Viewer` in organization `Main Org.`. Anyone who can reach Grafana on port 3000 can view the organization's accessible dashboards and query its data sources without credentials. Editing and administration still require a signed-in account; the login form remains available at `/login`.

To require authentication for viewing again, change `GF_AUTH_ANONYMOUS_ENABLED` to `"false"` under the Grafana service in `compose.yaml`, then run `docker compose up -d --no-deps grafana`. If the Grafana organization is renamed, update `GF_AUTH_ANONYMOUS_ORG_NAME` accordingly.

## Slack

1. Open your app in [Slack app settings](https://api.slack.com/apps).
2. Enable **Incoming Webhooks**.
3. Select **Add New Webhook to Workspace**, choose the receiving channel, and authorize.
4. Put the resulting URL in `SLACK_WEBHOOK_URL`.

See [Slack's webhook documentation](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/). Treat the URL as a password. Do not paste it into logs, issues or commits.

Every Slack message sent through this project now starts with the actual `<!channel>` mention (displayed as `@channel`), including temperature/door alerts, recoveries, monitoring/backup messages and manual tests. Appliance text is escaped so it cannot inject another mention. WhatsApp text is unchanged. Slack channel/workspace permissions and recipient notification settings still apply: this cannot force a notification through a muted conversation or paused notifications. To receive channel mentions, recipients must allow them in Slack. See [Slack channel mentions](https://slack.com/help/articles/202009646-Notify-a-channel-or-workspace) and [muted conversations](https://slack.com/help/articles/204411433-Mute-channels-and-direct-messages).

## WhatsApp through CallMeBot

1. Follow the [current CallMeBot activation instructions](https://www.callmebot.com/blog/free-api-whatsapp-messages/); use the current bot contact number shown there.
2. From the receiving WhatsApp number, send `I allow callmebot to send me messages`.
3. Put that number and the issued key into `CALLMEBOT_PHONE` and `CALLMEBOT_API_KEY`.
4. Recreate the poller after editing `.env`:

```bash
docker compose up -d --build --force-recreate lh-poller watchdog backup
docker compose exec lh-poller python /app/callmebot_alert.py --test
```

CallMeBot's free API is restricted to personal use and messages to the activated recipient. Confirm suitability with the provider for workplace use. There is no guarantee that a free hosted service remains available or free indefinitely. [Provider FAQ](https://www.callmebot.com/faq/)

To switch recipients, activate the new number and replace both settings, then recreate `lh-poller`, `watchdog` and `backup`. Incident state is stored per phone number, so a newly configured recipient can receive an alarm for an existing out-of-range condition. CallMeBot receives the message text, which includes appliance model, serial number and alert information.

To change the Slack channel, create a webhook for that channel and replace `SLACK_WEBHOOK_URL`, then recreate `lh-poller`, `watchdog` and `backup`. Recipient changes start independent tracking of a current incident. Existing incident state is preserved on the first upgrade to destination tracking; rotating only the CallMeBot key for the same phone number does not create a new recipient. Slack destination identifiers are hashed before being stored, so its secret webhook is not written into state files. Older, inactive watchdog destination flags may remain stored but are not used to send messages.

## Rule changes

Temperature thresholds are shared by the poller and Grafana through the same Compose anchor. Set `TEMP_ALERT_LOW_C` / `TEMP_ALERT_HIGH_C` in `.env`, then recreate the poller, Grafana and reports with `docker compose up -d --build lh-poller grafana reports`. The lower value must be less than the upper value; values must be finite numbers. Alarms include the boundary itself; recovery is strictly inside. Temperatures reported in Fahrenheit are converted to Celsius before notification evaluation.

Grafana's current/summary temperature cards use inclusive range colour mappings: red at/beyond either software boundary, green inside. High/low alert cards and timelines derive from displayed temperature using the same inclusive comparisons. Appliance-reported upper/lower limits are shown separately in grey; they are not changed by the software policy. The freezer emergency row is appliance-reported status, not a notification delivery record. Historical summaries use today's configured software limits, not the policy that might have been in force at each historical instant.

Door timing is configured with `DOOR_OPEN_SECONDS`, and both channels use the same value. Grafana's door-panel descriptions show that configured delay; the timeline itself still displays the observed open/closed state immediately. Dashboard templates contain numeric environment placeholders and must be rendered with the shared limits before JSON parsing. The Grafana entrypoint does this automatically.

The dashboard also show [door duration, total open time and opening counts](door-statistics.md). `DOOR_MAX_GAP_SECONDS` bounds continuity for these statistics and freshness for the current-duration card; recreate the poller and Grafana after changing it. No door-closed messages are sent.

The separate `watchdog` service checks the most recent valid stored sample in the bucket for zone `0`. Its intervals must be positive finite numbers; keep the stale limit longer than the ordinary polling and expected API/network delays. See [Monitoring](monitoring.md) for behavior and planned-maintenance instructions.

The dashboard shows current monitoring health independent of the historical time picker. Grafana uses `WATCHDOG_STALE_SECONDS` for reading freshness, and detects an old watchdog heartbeat after `max(60, 4 * WATCHDOG_INTERVAL_SECONDS)` seconds. Recreate Grafana together with the watchdog after timing changes. These cards confirm data/check freshness, not notification delivery.

Backup settings apply to the `backup` service. After changing them, recreate it with `docker compose up -d --build backup`. The backup destination stores database credentials, phone-related alert state and telemetry; do not share or commit it. See [Backups and restore](backups.md).

Reports use the shared temperature limits and `REPORT_MAX_GAP_SECONDS`; rebuild/recreate `reports` and `grafana` after changes. See [Monthly reports](monthly-reports.md). The `gateway` serves the dashboard and reports on the existing port 3000.

For Apache's `/grafana/` mapping, set `GRAFANA_ROOT_URL` and update/recreate `grafana`, `reports` and `gateway`. The gateway handles the prefix, so Grafana's own `serve_from_sub_path` redirect stays disabled. Dashboard, report, CSV and login links then use the public prefix. See [Reverse proxy](reverse-proxy.md).
