#!/bin/sh
set -eu

: "${TEMP_ALERT_LOW_C:=-22}"
: "${TEMP_ALERT_HIGH_C:=-18}"
: "${DOOR_OPEN_SECONDS:=60}"
export TEMP_ALERT_LOW_C TEMP_ALERT_HIGH_C DOOR_OPEN_SECONDS
# Validate before inserting numeric limits into dashboard JSON and Flux queries.
jq -en --arg low "$TEMP_ALERT_LOW_C" --arg high "$TEMP_ALERT_HIGH_C" \
  '($low | tonumber) as $l | ($high | tonumber) as $h | ($l > -1e100 and $h < 1e100 and $l < $h)' >/dev/null
jq -en --arg door "$DOOR_OPEN_SECONDS" '($door | tonumber) as $d | ($d > 0 and ($d | floor) == $d)' >/dev/null

TEMPLATE_ROOT="/etc/grafana-templates"
PROVISIONING_ROOT="/etc/grafana/provisioning"
DASHBOARD_ROOT="/var/lib/grafana/dashboards"

mkdir -p "$PROVISIONING_ROOT/datasources" "$PROVISIONING_ROOT/dashboards" "$DASHBOARD_ROOT"

render() {
  envsubst '$INFLUX_URL $INFLUX_TOKEN $INFLUX_ORG $INFLUX_BUCKET $TEMP_ALERT_LOW_C $TEMP_ALERT_HIGH_C $DOOR_OPEN_SECONDS' < "$1" > "$2"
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
render "$TEMPLATE_ROOT/dashboards/fridge-overview.json.tpl" \
  "$DASHBOARD_ROOT/fridge-overview.json"
render "$TEMPLATE_ROOT/dashboards/fridge-operations.json.tpl" \
  "$DASHBOARD_ROOT/fridge-operations.json"

exec /run.sh "$@"
