# Apache reverse proxy at /grafana/

The supported public address for the Debian installation is:

```dotenv
GRAFANA_ROOT_URL=http://heros3.mbi.oeaw.ac.at/grafana/
```

Set this in the private `.env` on Debian. It sets Grafana's `GF_SERVER_ROOT_URL`, the dashboard's monthly-report link and the report page's link back to Grafana. Keep the trailing slash. Without a reverse proxy, leave the default `http://localhost:3000/` for the direct-root installation, or set the appropriate public root URL.

The gateway accepts requests with `/grafana/` preserved and requests where Apache has already removed it. It normalizes the prefix before forwarding to Grafana or reports. Thus `GF_SERVER_SERVE_FROM_SUB_PATH` stays **false**: the proxy/gateway handles the subpath and Grafana uses `root_url` to build its public links. Enabling Grafana's own subpath redirect in this setup can create a redirect loop when Apache strips the prefix. See [Grafana's proxy guidance](https://grafana.com/tutorials/run-grafana-behind-a-proxy/).

Apache must forward the whole `/grafana/` tree, including assets, API requests, `/grafana/reports/` and `/grafana/api/live/` WebSocket upgrades, to the existing host port 3000. Existing Apache routes outside `/grafana/` remain under Apache's control. Port 3000 does not need to be reachable from user PCs when Apache proxies locally.

After updating `.env` and the images:

```bash
cd ~/liebherr-monitor
docker compose up -d --no-build --pull never grafana reports gateway
curl --noproxy '*' http://heros3.mbi.oeaw.ac.at/grafana/api/health
```

The Debian server previously could not fetch Alpine packages during Docker builds. For that server, load the updated prebuilt image archive first; do not use `--build` unless package-network access has been fixed. The proxy update archive contains the three changed images: Grafana, reports and gateway. The other four images stay installed from the initial bundle. Keep using the `liebherr-monitor` project name so the imported image tags match.

Public URLs:

- Dashboard: `http://heros3.mbi.oeaw.ac.at/grafana/`
- Reports: `http://heros3.mbi.oeaw.ac.at/grafana/reports/`
- Admin login: `http://heros3.mbi.oeaw.ac.at/grafana/login`

An empty Grafana Home page does not mean the provisioned dashboard is missing. Open `/grafana/d/liebherr-fridge-operations/liebherr-freezer-sfffg-4001` directly. To make it the organization home dashboard, run `docker compose exec -T grafana sh < scripts/set_home_dashboard.sh` on Debian. The helper uses the administrator environment inside the container and sends credentials only to its loopback interface. It changes no other preferences and needs no image rebuild. Individual users can still override the organization home dashboard in their personal preferences.

The external HTTP watchdog can use `/grafana/api/health`. Internal watchdog checks continue to use InfluxDB directly and do not depend on the public proxy URL.

## Isolated acceptance check

The included fixture starts separate Grafana/InfluxDB/report/gateway containers using fake credentials, with no poller or notifications. Port 3103 preserves the prefix; port 3104 emulates an outer proxy which strips it. It uses separate named test volumes and binds both ports to localhost.

```bash
docker compose -f compose.proxy-test.yaml up -d --no-build --pull never
python scripts/check_proxy_paths.py
docker compose -f compose.proxy-test.yaml stop
```

The check covers HTML base paths, JavaScript/CSS, login, health, dashboard links, report navigation, CSV, trailing-slash redirects and WebSocket upgrades for both modes. Normal root-path access is also exercised during development. Test volumes are retained for inspection; no production volume is used or deleted.
