# Deploy on Debian

Run directly on an always-on Debian host or an always-on Debian VM. No Docker Desktop is needed on the server. The server must have a stable LAN address, reach the fridge API and reach notification providers through outbound HTTPS.

## Install Docker

Follow the [official Debian instructions](https://docs.docker.com/engine/install/debian/) to configure Docker's APT repository and install:

```bash
sudo apt install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
sudo docker compose version
```

The `apt install` command assumes Docker's official repository is already configured. On a server with existing containers, review conflicting package changes before changing the Docker installation.

## Prepare the project

```bash
sudo apt install git curl
git clone https://github.com/schultschikhephy/liebherr-monitor.git
cd liebherr-monitor
cp .env.example .env
chmod 600 .env
nano .env
```

This repository may be private; authenticate Git using an account with repository access. Do not put an access token into the repository URL.

Complete every placeholder using [Configuration](configuration.md). Check the configured fridge URL, for example:

```bash
curl --max-time 10 http://FRIDGE_IP:8080/appliance/info
curl --max-time 10 http://FRIDGE_IP:8080/zones/0/state
```

If retaining Windows history, follow [Migration](migration.md) before the first startup. Otherwise the server creates an empty database.

## Start and verify

Stop the old Windows poller before starting this one. From its project directory on Windows: `docker compose stop lh-poller`.

```bash
sudo docker compose up -d --build
sudo docker compose ps
sudo docker compose logs --tail 40 lh-poller
sudo docker compose logs --tail 20 watchdog
sudo docker compose exec watchdog python /app/watchdog.py --check
curl --fail http://localhost:3000/api/health
docker compose exec -T grafana sh < scripts/set_home_dashboard.sh
sudo docker compose exec lh-poller python /app/slack_alert.py --test
sudo docker compose exec lh-poller python /app/callmebot_alert.py --test
```

Confirm receipt on Slack and WhatsApp, then open `http://SERVER_IP:3000` from another PC. Anonymous Viewer access allows viewing dashboards without signing in. The freezer dashboard should show recent samples. Administration still requires signing in at `http://SERVER_IP:3000/login` using `admin` and the configured Grafana password.

Port 3000 is published on all host interfaces. Restrict access to the intended LAN using appropriate Docker-aware network/firewall controls; Docker-published ports can bypass ordinary UFW rules. Do not forward the port from the public internet. See [Docker's Debian firewall notes](https://docs.docker.com/engine/install/debian/#firewall-limitations).

All seven services use `restart: unless-stopped`. They resume after host reboots when Docker starts; containers explicitly stopped remain stopped. The Docker volumes retain data across container recreation. The independent watchdog detects missing samples if the poller, fridge connection or database fails. It cannot notify while this whole host is down; use the [optional external watchdog](monitoring.md#monitor-a-complete-server-outage) on a second machine for that.

The backup service creates an initial online snapshot and then runs daily at 03:00 Europe/Vienna, keeping 14 successful verified snapshots by default. Check `sudo docker compose logs --tail 30 backup` after startup. Set a private `BACKUP_DIR` with sufficient space, and arrange a separate protected copy if host/disk failure must also be covered. See [Backup and restore instructions](backups.md).

Monthly reports are available at `http://SERVER_IP:3000/reports/`. The gateway now publishes port 3000 and forwards dashboards to the internal Grafana service. See [Monthly reports](monthly-reports.md).

When using the existing Apache proxy, set `GRAFANA_ROOT_URL=http://heros3.mbi.oeaw.ac.at/grafana/` and use that public URL instead of accessing port 3000 from user PCs. See [Reverse proxy setup and prebuilt image updates](reverse-proxy.md).
