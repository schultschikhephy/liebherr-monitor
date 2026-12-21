FROM influxdb:2.7 AS influx-cli
FROM python:3-slim
RUN apt-get update && apt-get install -y --no-install-recommends tzdata \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY --from=influx-cli /usr/local/bin/influx /usr/local/bin/influx
COPY poller/alert_rules.py poller/settings.py poller/slack_alert.py poller/callmebot_alert.py poller/watchdog.py ./
COPY backup/backup.py backup/restore.py ./
ENV PYTHONUNBUFFERED=1
CMD ["python", "/app/backup.py"]
