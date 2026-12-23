#!/bin/sh
# Run INSIDE Grafana: credentials go only to its loopback interface.
set -eu
: "${GF_SECURITY_ADMIN_USER:=admin}"
: "${GF_SECURITY_ADMIN_PASSWORD:?Grafana admin password environment is missing}"
auth=$(printf '%s:%s' "$GF_SECURITY_ADMIN_USER" "$GF_SECURITY_ADMIN_PASSWORD" | base64 | tr -d '\n')
printf 'header = "Authorization: Basic %s"\n' "$auth" |
  curl --config - --fail --silent --show-error --request PATCH \
    --header 'Content-Type: application/json' \
    --data '{"homeDashboardUID":"liebherr-fridge-operations"}' \
    http://127.0.0.1:3000/api/org/preferences
unset auth
printf '\n'
curl --fail --silent --show-error http://127.0.0.1:3000/api/dashboards/home |
  jq -e '.redirectUri | contains("liebherr-fridge-operations")' >/dev/null
printf 'Liebherr dashboard is now the organization home dashboard.\n'
