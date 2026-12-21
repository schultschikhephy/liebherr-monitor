# Door statistics

Both dashboards show **Current Door Open Duration**, **Total Door Open Time** and **Door Openings**. The operations dashboard replaces the old count of open readings with actual observed openings.

- Current duration is the latest continuously observed open interval, in seconds; it returns to zero on a valid closed reading. It ignores the selected historical time range and becomes unavailable when there are no fresh door samples within `DOOR_MAX_GAP_SECONDS`.
- Total time sums estimated open seconds whose interval-ending observations fall inside the selected dashboard range. A closed observation ends the preceding open interval. Range boundaries can differ from actual open time by up to one accepted sampling interval.
- Opening count counts an observed **closed-to-open transition**, once per opening. Starting with an already open door does not prove a new opening and therefore adds no opening count.

These are sampled estimates. Short openings between polls can be missed. Unknown/invalid readings, an appliance change, a backward clock change, or a gap longer than `DOOR_MAX_GAP_SECONDS` break continuity. Unknown time is excluded; opening counts are not inferred across gaps. A restart can preserve metrics continuity only if saved observations remain within that window. The notification timer still restarts on process startup as documented for alerts.

The new statistics start accumulating on deployment. Older raw door history remains available, but is not backfilled into these counters. An old historical range without new metric samples shows **No observations**, rather than a misleading zero. A range with observed closed samples shows zero.

The poller writes a separate `fridge_door_metrics` measurement, tagged with serial/model/zone, containing:

| Field | Meaning |
| --- | --- |
| `current_open_seconds` | Duration of the current observed open segment; zero when closed |
| `open_seconds_delta` | Seconds credited to the preceding open interval |
| `openings_delta` | One on a confirmed closed-to-open transition; otherwise zero |
| `observed_open_seconds` | Segment duration including its final closed observation |

`poller-state/door-metrics.json` preserves the previous observation and one pending database write. The pending point is saved before submission and retried with the same timestamp and tags, so an ambiguous response or restart does not double-count it in InfluxDB. During a database outage the pending observation is retained; later unobserved gaps are excluded. State read/write errors stop metric collection safely and are logged, independently of temperature collection and notification processing. Automatic backups include this state file.

Door-open alerts continue through Slack and WhatsApp after more than the configured door delay (default 60 seconds). **There is no door-closed message on either channel.** Temperature recovery messages remain enabled.

After an update, rebuild/recreate the poller and Grafana:

```bash
docker compose up -d --build lh-poller grafana
docker compose logs --tail 30 lh-poller
```
