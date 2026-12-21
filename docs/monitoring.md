# Missing-data monitoring

The `watchdog` container operates independently of the poller. Every 15 seconds by default it queries InfluxDB for the newest finite `temp_displayed` sample in `fridge_zone_state`, zone `0`, using the actual stored timestamp. This deployment assumes one appliance per bucket. The poller refuses to store missing or non-finite temperature values as zero.

## Alarm and recovery

- After 120 seconds without a fresh stored reading, send `MONITORING ALARM` to Slack and WhatsApp.
- After the first successfully stored fresh reading is observed again, send `MONITORING RESTORED` to each channel that accepted an outage alarm.
- Persist incident flags so a watchdog restart does not resend a successfully accepted alarm.
- Retry a failed notification independently; do not resend to a channel that already accepted it.
- Apply no application cooldown and do not send an initial healthy/recovered message.

A newly empty database gets a two-minute startup grace period. A database with already-stale samples can alert immediately. The startup grace and last observed timestamp survive watchdog restarts. A failed database query ages the last known sample rather than treating the check as healthy. Invalid or future-dated samples cannot establish freshness. No fresh sample means temperature and door state cannot be confirmed; the alarm does not claim that the temperature itself crossed a limit.

If the outage resolves before an unaccepted alarm reaches one channel, no stale alarm or unmatched recovery is sent to that channel. Provider acceptance does not prove delivery, and ambiguous network failures can cause duplicates. The watchdog also needs working outbound internet access to notify. It is not a replacement for an independent safety alarm.

Set `.env` values to change the timing:

```dotenv
WATCHDOG_STALE_SECONDS=120
WATCHDOG_INTERVAL_SECONDS=15
```

The stale limit must exceed `POLL_INTERVAL` and `WATCHDOG_INTERVAL_SECONDS`; invalid combinations fail validation. When changing the poll interval, recreate the poller and watchdog together so both use the same timing settings.

Recreate the watchdog to apply changes:

```bash
docker compose up -d --build watchdog
docker compose logs --tail 30 watchdog
docker compose exec watchdog python /app/watchdog.py --check
```

`--check` does not send notifications or modify the saved incident state. It exits successfully only if a fresh valid sample can currently be queried. The poller does not need to be running for the watchdog process to run; InfluxDB can also be unavailable, in which case failure is detected after the configured delay.

## Controlled outage test

This pauses collection and intentionally sends real monitoring messages; choose a suitable maintenance period. No temperature setpoint or appliance settings are changed.

```bash
docker compose stop lh-poller
docker compose logs -f watchdog
```

After the last stored sample is at least 120 seconds old, confirm one monitoring alarm on each channel. Exit log following with Ctrl+C, restart the poller, and confirm one recovery on each channel:

```bash
docker compose start lh-poller
```

For planned maintenance without outage notifications, stop `watchdog` before collection and start it again afterward. Do not remove its volume. Stopping the entire Compose stack also stops the watchdog.

## Monitor a complete server outage

A service on the freezer server cannot send messages while that server is powered off, Docker is stopped, or the host's network is down. Run the included `compose.watchdog.yaml` on a **different always-on machine** with its own outbound internet access.

1. Copy/clone this repository on the second machine and create a private `.env` from `.env.example`.
2. Set Slack and CallMeBot credentials there, plus `MONITOR_URL=http://YOUR_DEBIAN_SERVER:3000/api/health`.
3. Use the external-only Compose file explicitly:

```bash
docker compose -f compose.watchdog.yaml up -d --build
docker compose -f compose.watchdog.yaml logs --tail 30 server-watchdog
docker compose -f compose.watchdog.yaml exec server-watchdog python /app/watchdog.py --mode http --check
```

This external monitor checks HTTP 200 and Grafana's `database: ok` response. It detects an unavailable Grafana/server endpoint and sends a server monitoring alarm/recovery. It does not claim to verify fridge readings or InfluxDB: the internal data watchdog handles that. If the external monitor is newly started while the endpoint is down, its startup grace is 120 seconds.

The external state is in its own `watchdog-state` volume; include it in that machine's backups. Do not run external monitoring on the freezer server itself. Restrict Grafana access to the intended LAN or a private routed connection; do not expose it publicly just for monitoring. An external monitor sharing a failed internet connection cannot deliver messages either.
