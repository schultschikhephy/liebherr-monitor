FROM python:3-slim
RUN apt-get update && apt-get install -y --no-install-recommends tzdata \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 10002 --create-home reports
WORKDIR /app
COPY poller/alert_rules.py poller/settings.py ./
COPY reports/analysis.py reports/server.py ./
USER reports
ENV PYTHONUNBUFFERED=1
CMD ["python", "/app/server.py"]
