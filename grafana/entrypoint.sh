#!/bin/sh
set -eu

: "${TEMP_ALERT_LOW_C:=-22}"
: "${TEMP_ALERT_HIGH_C:=-18}"
: "${DOOR_OPEN_SECONDS:=60}"
: "${POLL_INTERVAL:=15}"
: "${WATCHDOG_STALE_SECONDS:=120}"
: "${WATCHDOG_INTERVAL_SECONDS:=15}"
jq -en --arg stale "$WATCHDOG_STALE_SECONDS" --arg interval "$WATCHDOG_INTERVAL_SECONDS" \
  '($stale | tonumber) as $s | ($interval | tonumber) as $i | ($i > 0 and $s > $i and $s < 1e100)' >/dev/null
WATCHDOG_HEARTBEAT_SECONDS=$(jq -nr --arg interval "$WATCHDOG_INTERVAL_SECONDS" \
  '($interval | tonumber) as $i | [60, ($i * 4)] | max')
if [ -z "${DOOR_MAX_GAP_SECONDS:-}" ]; then
  DOOR_MAX_GAP_SECONDS=$((POLL_INTERVAL * 4))
  if [ "$DOOR_MAX_GAP_SECONDS" -lt 60 ]; then DOOR_MAX_GAP_SECONDS=60; fi
fi
: "${REPORT_MAX_GAP_SECONDS:=$DOOR_MAX_GAP_SECONDS}"
export TEMP_ALERT_LOW_C TEMP_ALERT_HIGH_C DOOR_OPEN_SECONDS DOOR_MAX_GAP_SECONDS
export REPORT_MAX_GAP_SECONDS
export WATCHDOG_STALE_SECONDS WATCHDOG_HEARTBEAT_SECONDS
: "${GF_SERVER_ROOT_URL:=http://localhost:3000/}"
GRAFANA_SUB_PATH=$(jq -ner --arg url "$GF_SERVER_ROOT_URL" \
  '$url | capture("^https?://[^/?#]+(?<path>/[A-Za-z0-9_/-]*)?$") | (.path // "") | sub("/+$"; "")')
export GRAFANA_SUB_PATH
# Validate before inserting numeric limits into dashboard JSON and Flux queries.
jq -en --arg low "$TEMP_ALERT_LOW_C" --arg high "$TEMP_ALERT_HIGH_C" \
  '($low | tonumber) as $l | ($high | tonumber) as $h | ($l > -1e100 and $h < 1e100 and $l < $h)' >/dev/null
jq -en --arg door "$DOOR_OPEN_SECONDS" '($door | tonumber) as $d | ($d > 0 and ($d | floor) == $d)' >/dev/null
jq -en --arg gap "$DOOR_MAX_GAP_SECONDS" '($gap | tonumber) as $d | ($d > 0 and ($d | floor) == $d)' >/dev/null
jq -en --arg gap "$REPORT_MAX_GAP_SECONDS" '($gap | tonumber) as $d | ($d > 0 and ($d | floor) == $d)' >/dev/null

TEMPLATE_ROOT="/etc/grafana-templates"
PROVISIONING_ROOT="/etc/grafana/provisioning"
DASHBOARD_ROOT="/var/lib/grafana/dashboards"

mkdir -p "$PROVISIONING_ROOT/datasources" "$PROVISIONING_ROOT/dashboards" "$DASHBOARD_ROOT"

render() {
  envsubst '$INFLUX_URL $INFLUX_TOKEN $INFLUX_ORG $INFLUX_BUCKET $TEMP_ALERT_LOW_C $TEMP_ALERT_HIGH_C $DOOR_OPEN_SECONDS $DOOR_MAX_GAP_SECONDS $WATCHDOG_STALE_SECONDS $WATCHDOG_HEARTBEAT_SECONDS $REPORT_MAX_GAP_SECONDS $GRAFANA_SUB_PATH' < "$1" > "$2"
  # Manual imports use Grafana's datasource input token; provisioning uses our stable UID.
  sed -i 's/\${DS_INFLUXDB}/influxdb/g' "$2"
  case "$2" in
    *.json) jq empty "$2" ;;
  esac
}

render "$TEMPLATE_ROOT/provisioning/datasources/influxdb.yml.tpl" \
  "$PROVISIONING_ROOT/datasources/influxdb.yml"
cp "$TEMPLATE_ROOT/provisioning/dashboards/dashboards.yml" \
  "$PROVISIONING_ROOT/dashboards/dashboards.yml"
# Remove the retired provisioned file from existing/restored persistent volumes.
rm -f "$DASHBOARD_ROOT/fridge-overview.json"
render "$TEMPLATE_ROOT/dashboards/fridge-operations.json.tpl" \
  "$DASHBOARD_ROOT/fridge-operations.json"

exec /run.sh "$@"
