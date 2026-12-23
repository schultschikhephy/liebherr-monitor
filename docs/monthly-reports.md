# Temperature durations and monthly reports

Open **Monthly reports / CSV** at the top of the dashboard, or go to `http://SERVER_IP:3000/reports/` (`http://localhost:3000/reports/` on the host). Choose a calendar month and click **Download CSV**. The report page can also be printed from the browser. Reports have the same intended LAN audience as the anonymous Grafana dashboards.

With the configured Apache subpath, the report URL is `http://heros3.mbi.oeaw.ac.at/grafana/reports/`. Set `GRAFANA_ROOT_URL` so the dashboard link and report navigation include that prefix; see [Reverse proxy](reverse-proxy.md).

## Dashboard statistics

The dashboard shows **Time Outside Limits**, **High Temperature Time**, and **Low Temperature Time** for the selected history range. High includes the upper boundary (`>= -18°C` by default); low includes the lower boundary (`<= -22°C`). These are durations, not counts of samples or sent messages.

Durations are reconstructed from existing `fridge_zone_state` readings, including readings collected before this feature. For consecutive finite readings within `REPORT_MAX_GAP_SECONDS`, the previous reading's temperature is held until the next sample. Intervals are clipped to the selected range. A neighboring sample just outside the range can establish the boundary interval. Intervals without two valid endpoints, invalid samples, and gaps beyond the configured bound are unknown and do not count as normal time. The last reading is not extended indefinitely to the present.

Classification happens before interval differencing, so exact inclusive temperature boundaries are preserved without subtracting floating-point temperatures. Dashboard values apply the currently configured software limits to historical data.

## Monthly CSV contents

Reports provide one row per local calendar day and a total row, including:

- Reading count, sample-based mean, minimum and maximum temperature in Celsius.
- Estimated observed time, time inside the limits, high/low/outside durations, and unknown time, in seconds.
- Observed coverage as a percentage of the requested period; outside percentage uses observed time as its denominator.
- Observed door time, door-open time, and closed-to-open transition count.
- Month, report timezone, generation time, current temperature policy and maximum accepted observation gap.

All recorded fields are sampled estimates. Short excursions/openings between polls can be missed. Unknown time is never treated as normal. An empty month has zero coverage, unknown time, and no temperature mean or outside percentage. Current-month reports stop at generation time and are marked partial; days later in the month are not included. Complete months follow the local calendar, including 23/25-hour daylight-saving days and leap years.

Door report statistics are reconstructed from the older raw door field where available, whereas the separate dashboard door counters introduced in item 5 begin at that feature's deployment. A report can therefore contain older door observations than those dashboard counters. Neither source records every physical movement between polls.

The report assumes one appliance per bucket and Celsius temperature history, matching this deployment. A range containing multiple appliance serial numbers is refused rather than silently combining them. Existing retention is 720 days: deleted readings cannot be reconstructed, and older ranges may have no coverage. Reports do not add event or notification delivery history (item 7 is skipped).

## Settings

```dotenv
REPORT_TIMEZONE=Europe/Vienna
# Blank follows DOOR_MAX_GAP_SECONDS; that defaults to max(60, 4 * POLL_INTERVAL).
REPORT_MAX_GAP_SECONDS=
```

The gap must be a positive whole number of seconds. Use a bound appropriate to polling latency; increasing it does not restore missing observations. Recreate `reports` and `grafana` after changes so calculations and displayed limits remain aligned:

```bash
docker compose up -d --build reports grafana gateway
```

Reports are generated on demand with read-only InfluxDB queries. No CSV or report state is stored in a Docker volume. Recent current-month results are cached in memory for up to 60 seconds, and completed months for five minutes. Each request is limited to 500,000 returned readings. The default 15-second polling interval fits a month within that limit. The generation timestamp identifies the cached snapshot of the data/policy; regenerating later can differ as data or settings change.

The `gateway` service now owns host port 3000. It forwards `/reports/` to the reporting service and other requests, including Grafana Live connections, to Grafana. Grafana and reports are private services on the Compose network. Existing dashboard URLs, anonymous viewing and administrator login retain their addresses. A failed reporting service does not prevent the gateway from forwarding Grafana requests.

The existing backup still includes the four application volumes and private deployment configuration. Reports are regenerated from restored InfluxDB data; no new data volume needs migration. The isolated restore drill continues to publish its Grafana clone directly on localhost:3100; it does not run reports or the gateway.

## Verification

```bash
python -m unittest discover -s reports -p "test_*.py"
docker compose exec -T watchdog python - < scripts/check_duration_panels.py
```

PowerShell equivalent for the read-only duration fixtures:

```powershell
Get-Content -Raw scripts/check_duration_panels.py | docker compose exec -T watchdog python -
```

The fixture checks use synthetic in-memory query inputs. They do not change stored readings, stop collection or send notifications.
