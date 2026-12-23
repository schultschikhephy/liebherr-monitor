"""Read-only acceptance checks for compose.proxy-test.yaml (ports 3103/3104)."""
import http.client
import json
import re
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, build_opener


def main():
    opener = build_opener(ProxyHandler({}))
    count = 0
    for origin in ["http://localhost:3103", "http://localhost:3104"]:
        base = origin + "/grafana"
        def read(path):
            with opener.open(base + path, timeout=30) as response:
                return response.read(), response.headers, response.geturl()
        page, _, _ = read("/")
        assert b'<base href="/grafana/"' in page
        count += 1
        for suffix in ["js", "css"]:
            match = re.search(rb'(?:src|href)="(public/[^"?]+\.' + suffix.encode() + rb'(?:\?[^"]*)?)"', page)
            assert match is not None, suffix
            _, headers, _ = read("/" + match.group(1).decode())
            assert "text/html" not in headers.get("Content-Type", "")
            count += 1
        data, _, _ = read("/api/health")
        assert json.loads(data)["database"] == "ok"
        count += 1
        data, _, _ = read("/api/dashboards/uid/liebherr-fridge-operations")
        dashboard = json.loads(data)["dashboard"]
        assert any(link["url"] == "/grafana/reports/" for link in dashboard["links"])
        count += 1
        login, _, _ = read("/login")
        assert b'<base href="/grafana/"' in login
        count += 1
        report, _, _ = read("/reports/")
        assert b'href="/grafana/"' in report and b'href="report.csv?month=' in report
        count += 1
        data, headers, _ = read("/reports/report.csv?month=2000-01")
        assert "attachment" in headers.get("Content-Disposition", "") and b"unknown_seconds" in data
        count += 1
        _, _, final = read("/reports")
        assert urlsplit(final).path == "/grafana/reports/"
        count += 1
        url = urlsplit(origin)
        connection = http.client.HTTPConnection(url.hostname, url.port, timeout=10)
        connection.request("GET", "/grafana/api/live/ws", headers={
            "Connection": "Upgrade", "Upgrade": "websocket", "Sec-WebSocket-Version": "13",
            "Sec-WebSocket-Key": "dGhlIHNhbXBsZSBub25jZQ==", "Origin": "http://localhost:3104"})
        response = connection.getresponse()
        status = response.status
        connection.close()
        assert status == 101, status
        count += 1
        print(origin + ": prefix, JavaScript/CSS, login, health, dashboard, reports, CSV, redirect and WebSocket passed.")
    print(str(count) + " reverse-proxy checks passed for preserved and stripped prefixes.")


if __name__ == "__main__":
    main()
