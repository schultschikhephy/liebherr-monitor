# Requested improvements

Work is being delivered in this order:

1. **Missing-data alarms:** implemented with an independent watchdog and per-channel recovery. Optional second-host server monitoring is included; deploying it requires a separate always-on host.
2. **Consistent displayed and notification limits:** implemented. Shared software limits drive Slack/WhatsApp evaluation, dashboard colours, high/low states/counts/timelines and red dashed limit lines. The freezer's own limits remain separately labelled in grey.
3. **Configurable temperature/door/recipient settings:** implemented in `.env`, with validated timing relationships, automatic door-continuity defaults, a credential-safe check command and independent destination tracking.
4. **Automatic rotating backups and a verified restore procedure:** implemented. Daily timezone-aware online snapshots retain 14 verified successes by default, with Slack/WhatsApp failure and recovery notifications. A real isolated restore confirmed the original temperature reference sample, both dashboards, plugin executable permissions and alert-state ownership. See [Backups and restore](backups.md).
5. **Door-open duration, totals and opening counts:** implemented on both dashboards, with persistent sampling state and retry-safe writes. No door-closed message is sent, as requested. See [Door statistics](door-statistics.md).
6. **Visible monitoring-health panels:** implemented on both dashboards: data status, last update, reading age and independent watchdog heartbeat status. Current health ignores the selected history range; stale/empty/invalid data and stopped heartbeats are checked with read-only query fixtures. See [Dashboard health](monitoring.md#dashboard-health-cards).
7. **Persistent event and delivery history:** skipped as requested. Existing incident state remains for deduplication; no event or delivery log is added.
8. **Time outside limits and downloadable monthly reports:** implemented. Both dashboards show sampled high/low/outside durations and observed time. Monthly HTML/CSV reports include daily summaries, coverage/unknown time and door statistics. See [Monthly reports](monthly-reports.md).
