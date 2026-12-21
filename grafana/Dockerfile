FROM grafana/grafana:13.2.1

USER root

RUN apk add --no-cache gettext jq

COPY templates /etc/grafana-templates
COPY entrypoint.sh /usr/local/bin/grafana-entrypoint.sh
RUN sed -i 's/\r$//' /usr/local/bin/grafana-entrypoint.sh \
    && chmod 755 /usr/local/bin/grafana-entrypoint.sh

ENTRYPOINT ["/usr/local/bin/grafana-entrypoint.sh"]
