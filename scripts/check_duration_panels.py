"""Read-only duration acceptance checks against actual InfluxDB Flux evaluation."""
import json
import os
import re
from urllib.request import urlopen

from influxdb_client import InfluxDBClient


SOURCE = re.compile(r'from\(bucket: "[^"\n]*"\)\s*\|> range\([^\n]+\)\s*\|> filter\(fn: \(r\) => [^\n]+\)')
OPTION = ('option now = () => time(v: "2027-01-01T00:00:00Z")\n'
          'option v = {timeRangeStart: time(v: "2026-01-01T00:01:40Z"), timeRangeStop: time(v: "2026-01-01T00:02:40Z")}\n')


def fixture(query, records):
    rows = ','.join('{_time: time(v: "2026-01-01T00:' + f"{t//60:02d}:{t%60:02d}" + 'Z"), _value: ' + value + '}' for t,value in records)
    source = 'array.from(rows: [' + rows + '])'
    result,count = SOURCE.subn(source,query,count=1)
    if count != 1:
        raise ValueError("Duration query source not found")
    return 'import "array"\n' + result.replace('import "math"', 'import "math"\n'+OPTION,1)


def main():
    scenarios = [
        ([(95,'-18.0'),(110,'-20.0'),(125,'-22.0'),(140,'-19.0'),(170,'-20.0')],[25,10,15,60]),
        ([(100,'-18.0'),(161,'-18.0')],[0,0,0,0]),
        ([(100,'-18.0'),(115,'float(v: "NaN")'),(130,'-18.0'),(145,'-20.0'),(175,'-20.0')],[15,15,0,30]),
        ([(100,'-18.0'),(115,'-22.0'),(130,'-18.0'),(145,'-22.0'),(160,'-20.0')],[60,30,30,60]),
    ]
    count=0
    with InfluxDBClient(url=os.environ['INFLUX_URL'],token=os.environ['INFLUX_TOKEN'],org=os.environ['INFLUX_ORG']) as client:
        for uid in ['liebherr-fridge-overview','liebherr-fridge-operations']:
            with urlopen('http://grafana:3000/api/dashboards/uid/'+uid,timeout=10) as response:
                dashboard=json.load(response)['dashboard']
            panels=sorted([p for p in dashboard['panels'] if p['id'] in (40,41,42,43)],key=lambda p:p['id'])
            assert len(panels)==4
            for records,expected in scenarios:
                for panel,value in zip(panels,expected):
                    # Fixtures deliberately use the default limits and a 60s continuity window.
                    query=panel['targets'][0]['query']
                    query=re.sub(r'r\._value <= float\(v: -?[0-9.]+\)','r._value <= float(v: -22)',query)
                    query=re.sub(r'r\._value >= float\(v: -?[0-9.]+\)','r._value >= float(v: -18)',query)
                    query=re.sub(r'r.elapsed <= int\(v: float\(v: [0-9.]+\)', 'r.elapsed <= int(v: float(v: 60)',query)
                    values=[r.get_value() for t in client.query_api().query(fixture(query,records)) for r in t.records]
                    actual=values[0] if values else 0
                    assert len(values)<=1 and abs(actual-value)<0.000001,(panel['title'],value,actual)
                    count+=1
            print(uid+': clipped/inclusive/gap/invalid-reading duration checks passed.')
    print(str(count)+' read-only duration checks passed; no readings or notification state changed.')


if __name__=='__main__':
    try:
        main()
    except Exception as exc:
        print('Duration acceptance check failed ('+type(exc).__name__+').')
        raise SystemExit(1)
