# Liebherr Monitor

Monitor a Liebherr SmartModule Local API with InfluxDB, Grafana, Slack and WhatsApp (CallMeBot). Run the same Docker Compose stack on Windows for testing and on an always-on Debian server for deployment.

The poller reads appliance identity and zone `0` every 15 seconds by default, stores telemetry for 720 days, and evaluates alerts. Grafana provisions **Liebherr Freezer SFFfg 4001 - Overview** and **Liebherr Freezer SFFfg 4001** automatically.

## Alert rules

The values below are defaults. Temperature limits, door duration, polling/monitoring intervals and notification destinations are configured in `.env`; see [Configuration](docs/configuration.md). No source editing is needed.

| Condition | Notification behavior |
| --- | --- |
| Temperature **at least -18°C** or **at most -22°C** | One temperature alarm per incident |
| Temperature returns **strictly between -22°C and -18°C** | One returned-to-normal message after an alarm accepted by that channel |
| Door observed continuously open for **more than 60 seconds** | One door alert per opening; closing resets it |
| No fresh stored temperature reading for **120 seconds** | Independent watchdog sends one monitoring alarm per channel |
| Fresh readings resume after a monitoring alarm | One monitoring-restored message per notified channel |

Each event is evaluated independently for Slack and WhatsApp, with persistent per-channel incident state. There is **no 10-minute cooldown** and **no 0.1°C change alert**. A failed channel retries on subsequent observations while its condition remains applicable; the successful channel does not resend. Acceptance by a provider does not prove delivery to the phone. Network timeouts can make delivery ambiguous, so exactly-once delivery cannot be guaranteed.

The first out-of-range reading can raise an alarm. The first normal reading does not send a recovery. Door timing starts at the first observed open reading; polling and API latency affect when the alert arrives. Restarting or a gap beyond the configured door observation window restarts observation of an unconfirmed opening. An already notified opening stays suppressed until a close is observed (or continuity is lost).

Grafana and notification delivery share `TEMP_ALERT_LOW_C` / `TEMP_ALERT_HIGH_C` from the same Compose settings. Temperature cards turn red at the inclusive limits; high/low alert cards, reading counts and timelines derive from those same conditions. Red dashed history lines show notification limits. Grey dotted **Freezer Upper/Lower Limit** lines show the appliance's own configured limits separately; no appliance settings are changed. Historical panels apply the currently configured software policy, and reading counts are not counts of sent messages.

## Quick start

Install [Docker Desktop with Linux containers on Windows](https://docs.docker.com/desktop/setup/install/windows-install/) or [Docker Engine and Compose on Debian](docs/debian.md).

```bash
git clone https://github.com/schultschikhephy/liebherr-monitor.git
cd liebherr-monitor
cp .env.example .env
```

In Windows PowerShell, use `Copy-Item .env.example .env` instead of `cp` if preferred. Fill in `.env` using [Configuration](docs/configuration.md). Both Slack and CallMeBot must be configured. The example values are placeholders, not usable credentials.

```bash
docker compose up -d --build
docker compose ps
docker compose logs --tail 40 lh-poller
```

On Debian, prefix Docker commands with `sudo` unless your account already has Docker access. Logs should show `Data written` and `Notification channels: Slack=enabled, WhatsApp=enabled`. Enabled indicates settings are present; use the tests below to check provider acceptance and confirm receipt yourself.

Open `http://localhost:3000` on the host or `http://SERVER_IP:3000` from another LAN PC. Dashboards are available without signing in through anonymous **Viewer** access. To edit or administer Grafana, open `/login` and sign in as `admin` using `GRAFANA_PASSWORD` in `.env`. Anyone who can reach port 3000 can read the organization's dashboards and query its data sources; keep it accessible only to the intended network. InfluxDB is not published to the host.

## Test notifications

These commands send real messages labelled `TEST`, including a Slack `@channel` mention, without altering alarm state:

```bash
docker compose exec lh-poller python /app/slack_alert.py --test
docker compose exec lh-poller python /app/callmebot_alert.py --test
```

The host must reach the fridge API and have outbound HTTPS access to Slack and CallMeBot. Do not run the Windows and Debian pollers against the same recipients simultaneously unless duplicate alerts are intended.

## Documentation

- [Debian installation and deployment](docs/debian.md)
- [Settings, Slack and CallMeBot activation](docs/configuration.md)
- [Operation, updates and troubleshooting](docs/operations.md)
- [Move existing Windows data to Debian](docs/migration.md)
- [Dashboard health, missing-data watchdog and optional external server monitoring](docs/monitoring.md)
- [Automatic backups, retention and isolated restore](docs/backups.md)
- [Door duration, total open time and opening counts](docs/door-statistics.md)
- [Time outside limits and downloadable monthly reports](docs/monthly-reports.md)
- [Apache reverse proxy at /grafana/](docs/reverse-proxy.md)
- [Requested improvements and implementation status](docs/roadmap.md)

Run the unit tests locally with Python 3.11 or newer; these tests use mocked notification services and do not send messages:

```bash
python -m unittest discover -s poller -p "test_*.py"
python -m unittest discover -s backup -p "test_*.py"
python -m unittest discover -s reports -p "test_*.py"
```

## Source and license

Adapted from [start-the-fire/lh-fridge-grafana](https://github.com/start-the-fire/lh-fridge-grafana), upstream snapshot `0863c12`, under the [MIT license](LICENSE). Changes include local Compose deployment, Windows line-ending handling, persistent incident alerts, Slack delivery and CallMeBot delivery with tests and documentation.

This repository contains the poller, Grafana dashboards and a self-contained InfluxDB service. It does not include the upstream TempVerity application or email-report exporter. Credentials, live databases and deployment-specific appliance identity are excluded.
