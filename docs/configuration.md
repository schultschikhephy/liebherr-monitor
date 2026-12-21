# Configuration

Copy `.env.example` to `.env`. Keep `.env` outside version control and copy it separately when moving deployments. On Debian set `chmod 600 .env`.

| Setting | Purpose |
| --- | --- |
| `LIEBHERR_API_URL` | Fridge Local API base URL, e.g. `http://FRIDGE_IP:8080` |
| `LIEBHERR_API_TOKEN` | Optional bearer token; leave empty if the API does not require one |
| `TEMP_ALERT_LOW_C` | Shared lower temperature boundary, inclusive alarm; default `-22` |
| `TEMP_ALERT_HIGH_C` | Shared upper temperature boundary, inclusive alarm; default `-18` |
| `INFLUX_PASSWORD` | Initial InfluxDB admin password; at least eight characters |
| `INFLUX_TOKEN` | Initial InfluxDB token shared by poller and Grafana |
| `GRAFANA_PASSWORD` | Initial password for Grafana user `admin` |
| `SLACK_WEBHOOK_URL` | Incoming Webhook for the intended Slack channel |
| `CALLMEBOT_PHONE` | Activated recipient with country code, no spaces, e.g. `+43...` |
| `CALLMEBOT_API_KEY` | API key issued for that specific phone number |
| `WATCHDOG_STALE_SECONDS` | Missing-data alarm delay; default `120` seconds |
| `WATCHDOG_INTERVAL_SECONDS` | Independent health check interval; default `15` seconds |

The Compose file fixes organization `lh`, bucket `fridge`, retention `720d`, and polling interval `15` seconds. It requires settings for both notification channels. Nonempty placeholder or invalid values can still pass Compose validation; replace all example values and test both channels.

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

## WhatsApp through CallMeBot

1. Follow the [current CallMeBot activation instructions](https://www.callmebot.com/blog/free-api-whatsapp-messages/); use the current bot contact number shown there.
2. From the receiving WhatsApp number, send `I allow callmebot to send me messages`.
3. Put that number and the issued key into `CALLMEBOT_PHONE` and `CALLMEBOT_API_KEY`.
4. Recreate the poller after editing `.env`:

```bash
docker compose up -d --build --force-recreate lh-poller
docker compose exec lh-poller python /app/callmebot_alert.py --test
```

CallMeBot's free API is restricted to personal use and messages to the activated recipient. Confirm suitability with the provider for workplace use. There is no guarantee that a free hosted service remains available or free indefinitely. [Provider FAQ](https://www.callmebot.com/faq/)

To switch recipients, activate the new number and replace both settings. Incident state is stored per phone number, so a newly configured recipient can receive an alarm for an existing out-of-range condition. CallMeBot receives the message text, which includes appliance model, serial number and alert information.

## Rule changes

Temperature thresholds are shared by the poller and Grafana through the same Compose anchor. Set `TEMP_ALERT_LOW_C` / `TEMP_ALERT_HIGH_C` in `.env`, then recreate both services with `docker compose up -d --build lh-poller grafana`. The lower value must be less than the upper value; values must be finite numbers. Alarms include the boundary itself; recovery is strictly inside. Temperatures reported in Fahrenheit are converted to Celsius before notification evaluation.

Grafana's current/summary temperature cards use inclusive range colour mappings: red at/beyond either software boundary, green inside. High/low alert cards and timelines derive from displayed temperature using the same inclusive comparisons. Appliance-reported upper/lower limits are shown separately in grey; they are not changed by the software policy. The freezer emergency row is appliance-reported status, not a notification delivery record. Historical summaries use today's configured software limits, not the policy that might have been in force at each historical instant.

Door timing remains in `poller/slack_alert.py`; broader settings configuration is tracked separately in the roadmap. Dashboard templates contain numeric environment placeholders and must be rendered with the shared limits before JSON parsing. The Grafana entrypoint does this automatically.

The separate `watchdog` service checks the most recent valid stored sample in the bucket for zone `0`. Its intervals must be positive finite numbers; keep the stale limit longer than the ordinary polling and expected API/network delays. See [Monitoring](monitoring.md) for behavior and planned-maintenance instructions.
