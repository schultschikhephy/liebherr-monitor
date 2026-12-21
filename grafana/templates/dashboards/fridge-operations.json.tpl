{
  "annotations": {
    "list": []
  },
  "editable": true,
  "fiscalYearStartMonth": 0,
  "graphTooltip": 1,
  "id": null,
  "__inputs": [
    {
      "name": "DS_INFLUXDB",
      "label": "InfluxDB",
      "type": "datasource",
      "pluginId": "influxdb",
      "pluginName": "InfluxDB"
    }
  ],
  "links": [
    {
      "title": "Monthly reports / CSV",
      "type": "link",
      "url": "/reports/",
      "targetBlank": true,
      "icon": "external link",
      "tooltip": "Calendar-month summaries, coverage and CSV downloads"
    }
  ],
  "panels": [
    {
      "datasource": {
        "type": "influxdb",
        "uid": "${DS_INFLUXDB}"
      },
      "fieldConfig": {
        "defaults": {
          "color": {
            "mode": "fixed",
            "fixedColor": "green"
          },
          "decimals": 1,
          "mappings": [
            {
              "type": "range",
              "options": {
                "from": -1e+100,
                "to": ${TEMP_ALERT_LOW_C},
                "result": {
                  "color": "red"
                }
              }
            },
            {
              "type": "range",
              "options": {
                "from": ${TEMP_ALERT_HIGH_C},
                "to": 1e+100,
                "result": {
                  "color": "red"
                }
              }
            }
          ],
          "unit": "celsius",
          "displayName": "Average Temperature"
        },
        "overrides": []
      },
      "gridPos": {
        "h": 4,
        "w": 6,
        "x": 0,
        "y": 0
      },
      "id": 1,
      "options": {
        "colorMode": "value",
        "graphMode": "none",
        "justifyMode": "auto",
        "orientation": "horizontal",
        "reduceOptions": {
          "calcs": [
            "lastNotNull"
          ],
          "fields": "",
          "values": false
        },
        "textMode": "auto",
        "wideLayout": true
      },
      "targets": [
        {
          "datasource": {
            "type": "influxdb",
            "uid": "${DS_INFLUXDB}"
          },
          "query": "from(bucket: \"${INFLUX_BUCKET}\")\n  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)\n  |> filter(fn: (r) => r._measurement == \"fridge_zone_state\" and r._field == \"temp_displayed\")\n  |> mean()",
          "refId": "A"
        }
      ],
      "title": "Average Temperature",
      "type": "stat",
      "description": "Red at or below ${TEMP_ALERT_LOW_C}°C or at or above ${TEMP_ALERT_HIGH_C}°C, matching Slack/WhatsApp limits. Green strictly inside. This card shows the selected-period statistic, not the current alarm state."
    },
    {
      "datasource": {
        "type": "influxdb",
        "uid": "${DS_INFLUXDB}"
      },
      "fieldConfig": {
        "defaults": {
          "color": {
            "mode": "fixed",
            "fixedColor": "green"
          },
          "decimals": 1,
          "mappings": [
            {
              "type": "range",
              "options": {
                "from": -1e+100,
                "to": ${TEMP_ALERT_LOW_C},
                "result": {
                  "color": "red"
                }
              }
            },
            {
              "type": "range",
              "options": {
                "from": ${TEMP_ALERT_HIGH_C},
                "to": 1e+100,
                "result": {
                  "color": "red"
                }
              }
            }
          ],
          "unit": "celsius",
          "displayName": "Minimum Temperature"
        },
        "overrides": []
      },
      "gridPos": {
        "h": 4,
        "w": 6,
        "x": 6,
        "y": 0
      },
      "id": 2,
      "options": {
        "colorMode": "value",
        "graphMode": "none",
        "justifyMode": "auto",
        "orientation": "horizontal",
        "reduceOptions": {
          "calcs": [
            "lastNotNull"
          ],
          "fields": "",
          "values": false
        },
        "textMode": "auto",
        "wideLayout": true
      },
      "targets": [
        {
          "datasource": {
            "type": "influxdb",
            "uid": "${DS_INFLUXDB}"
          },
          "query": "from(bucket: \"${INFLUX_BUCKET}\")\n  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)\n  |> filter(fn: (r) => r._measurement == \"fridge_zone_state\" and r._field == \"temp_displayed\")\n  |> min()",
          "refId": "A"
        }
      ],
      "title": "Minimum Temperature",
      "type": "stat",
      "description": "Red at or below ${TEMP_ALERT_LOW_C}°C or at or above ${TEMP_ALERT_HIGH_C}°C, matching Slack/WhatsApp limits. Green strictly inside. This card shows the selected-period statistic, not the current alarm state."
    },
    {
      "datasource": {
        "type": "influxdb",
        "uid": "${DS_INFLUXDB}"
      },
      "fieldConfig": {
        "defaults": {
          "color": {
            "mode": "fixed",
            "fixedColor": "green"
          },
          "decimals": 1,
          "mappings": [
            {
              "type": "range",
              "options": {
                "from": -1e+100,
                "to": ${TEMP_ALERT_LOW_C},
                "result": {
                  "color": "red"
                }
              }
            },
            {
              "type": "range",
              "options": {
                "from": ${TEMP_ALERT_HIGH_C},
                "to": 1e+100,
                "result": {
                  "color": "red"
                }
              }
            }
          ],
          "unit": "celsius",
          "displayName": "Maximum Temperature"
        },
        "overrides": []
      },
      "gridPos": {
        "h": 4,
        "w": 6,
        "x": 12,
        "y": 0
      },
      "id": 3,
      "options": {
        "colorMode": "value",
        "graphMode": "none",
        "justifyMode": "auto",
        "orientation": "horizontal",
        "reduceOptions": {
          "calcs": [
            "lastNotNull"
          ],
          "fields": "",
          "values": false
        },
        "textMode": "auto",
        "wideLayout": true
      },
      "targets": [
        {
          "datasource": {
            "type": "influxdb",
            "uid": "${DS_INFLUXDB}"
          },
          "query": "from(bucket: \"${INFLUX_BUCKET}\")\n  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)\n  |> filter(fn: (r) => r._measurement == \"fridge_zone_state\" and r._field == \"temp_displayed\")\n  |> max()",
          "refId": "A"
        }
      ],
      "title": "Maximum Temperature",
      "type": "stat",
      "description": "Red at or below ${TEMP_ALERT_LOW_C}°C or at or above ${TEMP_ALERT_HIGH_C}°C, matching Slack/WhatsApp limits. Green strictly inside. This card shows the selected-period statistic, not the current alarm state."
    },
    {
      "datasource": {
        "type": "influxdb",
        "uid": "${DS_INFLUXDB}"
      },
      "fieldConfig": {
        "defaults": {
          "color": {
            "mode": "palette-classic"
          },
          "decimals": 0,
          "mappings": [],
          "unit": "none",
          "displayName": "Temperature Readings"
        },
        "overrides": []
      },
      "gridPos": {
        "h": 4,
        "w": 6,
        "x": 18,
        "y": 0
      },
      "id": 4,
      "options": {
        "colorMode": "value",
        "graphMode": "none",
        "justifyMode": "auto",
        "orientation": "horizontal",
        "reduceOptions": {
          "calcs": [
            "lastNotNull"
          ],
          "fields": "",
          "values": false
        },
        "textMode": "auto",
        "wideLayout": true
      },
      "targets": [
        {
          "datasource": {
            "type": "influxdb",
            "uid": "${DS_INFLUXDB}"
          },
          "query": "from(bucket: \"${INFLUX_BUCKET}\")\n  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)\n  |> filter(fn: (r) => r._measurement == \"fridge_zone_state\" and r._field == \"temp_displayed\")\n  |> count()",
          "refId": "A"
        }
      ],
      "title": "Temperature Readings",
      "type": "stat"
    },
    {
      "datasource": {
        "type": "influxdb",
        "uid": "${DS_INFLUXDB}"
      },
      "fieldConfig": {
        "defaults": {
          "unit": "short",
          "decimals": 0,
          "displayName": "Data Status",
          "noValue": "Unknown",
          "color": {
            "mode": "fixed",
            "fixedColor": "blue"
          },
          "mappings": [
            {
              "type": "value",
              "options": {
                "0": {
                  "text": "Fresh",
                  "color": "green",
                  "index": 0
                },
                "1": {
                  "text": "Stale",
                  "color": "red",
                  "index": 1
                },
                "2": {
                  "text": "No data",
                  "color": "orange",
                  "index": 2
                },
                "3": {
                  "text": "Clock error",
                  "color": "red",
                  "index": 3
                }
              }
            }
          ]
        },
        "overrides": []
      },
      "gridPos": {
        "x": 0,
        "y": 4,
        "w": 6,
        "h": 4
      },
      "id": 30,
      "options": {
        "colorMode": "background",
        "graphMode": "none",
        "justifyMode": "auto",
        "orientation": "horizontal",
        "reduceOptions": {
          "calcs": [
            "lastNotNull"
          ],
          "fields": "",
          "values": false
        },
        "textMode": "auto",
        "wideLayout": true
      },
      "targets": [
        {
          "datasource": {
            "type": "influxdb",
            "uid": "${DS_INFLUXDB}"
          },
          "query": "import \"array\"\nimport \"math\"\n\nsample = from(bucket: \"${INFLUX_BUCKET}\")\n  |> range(start: -30d)\n  |> filter(fn: (r) => r._measurement == \"fridge_zone_state\" and r._field == \"temp_displayed\" and r.zone == \"0\")\n  |> last()\n  |> filter(fn: (r) => not math.isNaN(f: float(v: r._value)) and not math.isInf(f: float(v: r._value), sign: 0))\n  |> group()\n  |> sort(columns: [\"_time\"], desc: true)\n  |> limit(n: 1)\n  |> findRecord(fn: (key) => true, idx: 0)\nhasSample = exists sample._time\nage = if hasSample then float(v: int(v: now()) - int(v: sample._time)) / 1000000000.0 else -1.0\narray.from(rows: [{_time: now(), _value: if not hasSample then 2 else if age < -5.0 then 3 else if age >= float(v: ${WATCHDOG_STALE_SECONDS}) then 1 else 0}])",
          "refId": "A"
        }
      ],
      "title": "Data Status",
      "type": "stat",
      "description": "Current stored temperature freshness, independent of the selected history range. Stale at ${WATCHDOG_STALE_SECONDS}s, matching the missing-data alarm. No data and clock errors never show healthy."
    },
    {
      "datasource": {
        "type": "influxdb",
        "uid": "${DS_INFLUXDB}"
      },
      "fieldConfig": {
        "defaults": {
          "unit": "dateTimeAsIso",
          "decimals": 0,
          "displayName": "Last Data Update",
          "noValue": "Unknown",
          "color": {
            "mode": "fixed",
            "fixedColor": "blue"
          },
          "mappings": [
            {
              "type": "value",
              "options": {
                "0": {
                  "text": "No data",
                  "color": "orange",
                  "index": 0
                }
              }
            }
          ]
        },
        "overrides": []
      },
      "gridPos": {
        "x": 6,
        "y": 4,
        "w": 6,
        "h": 4
      },
      "id": 31,
      "options": {
        "colorMode": "value",
        "graphMode": "none",
        "justifyMode": "auto",
        "orientation": "horizontal",
        "reduceOptions": {
          "calcs": [
            "lastNotNull"
          ],
          "fields": "",
          "values": false
        },
        "textMode": "auto",
        "wideLayout": true
      },
      "targets": [
        {
          "datasource": {
            "type": "influxdb",
            "uid": "${DS_INFLUXDB}"
          },
          "query": "import \"array\"\nimport \"math\"\n\nsample = from(bucket: \"${INFLUX_BUCKET}\")\n  |> range(start: -30d)\n  |> filter(fn: (r) => r._measurement == \"fridge_zone_state\" and r._field == \"temp_displayed\" and r.zone == \"0\")\n  |> last()\n  |> filter(fn: (r) => not math.isNaN(f: float(v: r._value)) and not math.isInf(f: float(v: r._value), sign: 0))\n  |> group()\n  |> sort(columns: [\"_time\"], desc: true)\n  |> limit(n: 1)\n  |> findRecord(fn: (key) => true, idx: 0)\nhasSample = exists sample._time\nage = if hasSample then float(v: int(v: now()) - int(v: sample._time)) / 1000000000.0 else -1.0\narray.from(rows: [{_time: now(), _value: if hasSample then float(v: int(v: sample._time)) / 1000000.0 else 0.0}])",
          "refId": "A"
        }
      ],
      "title": "Last Data Update",
      "type": "stat",
      "description": "Timestamp of the latest finite stored temperature sample in the last 30 days. Independent of the selected history range. A timestamp alone does not establish freshness."
    },
    {
      "datasource": {
        "type": "influxdb",
        "uid": "${DS_INFLUXDB}"
      },
      "fieldConfig": {
        "defaults": {
          "unit": "s",
          "decimals": 0,
          "displayName": "Reading Age",
          "noValue": "Unknown",
          "color": {
            "mode": "thresholds"
          },
          "mappings": [
            {
              "type": "range",
              "options": {
                "from": -1e+100,
                "to": -1e-06,
                "result": {
                  "text": "No valid timestamp",
                  "color": "orange"
                }
              }
            }
          ],
          "thresholds": {
            "mode": "absolute",
            "steps": [
              {
                "color": "green",
                "value": null
              },
              {
                "color": "red",
                "value": ${WATCHDOG_STALE_SECONDS}
              }
            ]
          }
        },
        "overrides": []
      },
      "gridPos": {
        "x": 12,
        "y": 4,
        "w": 6,
        "h": 4
      },
      "id": 32,
      "options": {
        "colorMode": "value",
        "graphMode": "none",
        "justifyMode": "auto",
        "orientation": "horizontal",
        "reduceOptions": {
          "calcs": [
            "lastNotNull"
          ],
          "fields": "",
          "values": false
        },
        "textMode": "auto",
        "wideLayout": true
      },
      "targets": [
        {
          "datasource": {
            "type": "influxdb",
            "uid": "${DS_INFLUXDB}"
          },
          "query": "import \"array\"\nimport \"math\"\n\nsample = from(bucket: \"${INFLUX_BUCKET}\")\n  |> range(start: -30d)\n  |> filter(fn: (r) => r._measurement == \"fridge_zone_state\" and r._field == \"temp_displayed\" and r.zone == \"0\")\n  |> last()\n  |> filter(fn: (r) => not math.isNaN(f: float(v: r._value)) and not math.isInf(f: float(v: r._value), sign: 0))\n  |> group()\n  |> sort(columns: [\"_time\"], desc: true)\n  |> limit(n: 1)\n  |> findRecord(fn: (key) => true, idx: 0)\nhasSample = exists sample._time\nage = if hasSample then float(v: int(v: now()) - int(v: sample._time)) / 1000000000.0 else -1.0\narray.from(rows: [{_time: now(), _value: age}])",
          "refId": "A"
        }
      ],
      "title": "Reading Age",
      "type": "stat",
      "description": "Age of the latest finite stored temperature sample, recalculated on dashboard refresh. Red at ${WATCHDOG_STALE_SECONDS}s. Independent of the selected history range."
    },
    {
      "datasource": {
        "type": "influxdb",
        "uid": "${DS_INFLUXDB}"
      },
      "fieldConfig": {
        "defaults": {
          "unit": "short",
          "decimals": 0,
          "displayName": "Watchdog Status",
          "noValue": "Unknown",
          "color": {
            "mode": "fixed",
            "fixedColor": "blue"
          },
          "mappings": [
            {
              "type": "value",
              "options": {
                "0": {
                  "text": "Healthy",
                  "color": "green",
                  "index": 0
                },
                "1": {
                  "text": "Check not confirmed",
                  "color": "orange",
                  "index": 1
                },
                "2": {
                  "text": "Data unavailable",
                  "color": "red",
                  "index": 2
                },
                "3": {
                  "text": "Not reporting",
                  "color": "red",
                  "index": 3
                },
                "4": {
                  "text": "No heartbeat",
                  "color": "orange",
                  "index": 4
                },
                "5": {
                  "text": "Clock error",
                  "color": "red",
                  "index": 5
                }
              }
            }
          ]
        },
        "overrides": []
      },
      "gridPos": {
        "x": 18,
        "y": 4,
        "w": 6,
        "h": 4
      },
      "id": 33,
      "options": {
        "colorMode": "background",
        "graphMode": "none",
        "justifyMode": "auto",
        "orientation": "horizontal",
        "reduceOptions": {
          "calcs": [
            "lastNotNull"
          ],
          "fields": "",
          "values": false
        },
        "textMode": "auto",
        "wideLayout": true
      },
      "targets": [
        {
          "datasource": {
            "type": "influxdb",
            "uid": "${DS_INFLUXDB}"
          },
          "query": "import \"array\"\n\nheartbeat = from(bucket: \"${INFLUX_BUCKET}\")\n  |> range(start: -30d)\n  |> filter(fn: (r) => r._measurement == \"monitoring_health\" and r.monitor == \"data\" and r._field == \"status\")\n  |> last()\n  |> group()\n  |> sort(columns: [\"_time\"], desc: true)\n  |> limit(n: 1)\n  |> findRecord(fn: (key) => true, idx: 0)\nhasHeartbeat = exists heartbeat._time\nage = if hasHeartbeat then float(v: int(v: now()) - int(v: heartbeat._time)) / 1000000000.0 else -1.0\narray.from(rows: [{_time: now(), _value: if not hasHeartbeat then 4 else if age < -5.0 then 5 else if age >= float(v: ${WATCHDOG_HEARTBEAT_SECONDS}) then 3 else int(v: heartbeat._value)}])",
          "refId": "A"
        }
      ],
      "title": "Watchdog Status",
      "type": "stat",
      "description": "Latest independent watchdog check. Not reporting when its heartbeat is ${WATCHDOG_HEARTBEAT_SECONDS}s old. A healthy check does not prove Slack/WhatsApp delivery. Independent of the selected history range."
    },
    {
      "datasource": {
        "type": "influxdb",
        "uid": "${DS_INFLUXDB}"
      },
      "fieldConfig": {
        "defaults": {
          "color": {
            "mode": "fixed",
            "fixedColor": "orange"
          },
          "decimals": 0,
          "unit": "s",
          "displayName": "Time Outside Limits",
          "noValue": "No observed intervals"
        },
        "overrides": []
      },
      "gridPos": {
        "x": 0,
        "y": 8,
        "w": 6,
        "h": 4
      },
      "id": 40,
      "options": {
        "colorMode": "value",
        "graphMode": "none",
        "justifyMode": "auto",
        "orientation": "horizontal",
        "reduceOptions": {
          "calcs": [
            "lastNotNull"
          ],
          "fields": "",
          "values": false
        },
        "textMode": "auto",
        "wideLayout": true
      },
      "targets": [
        {
          "datasource": {
            "type": "influxdb",
            "uid": "${DS_INFLUXDB}"
          },
          "query": "import \"date\"\nimport \"math\"\n\nfrom(bucket: \"${INFLUX_BUCKET}\")\n  |> range(start: date.sub(d: duration(v: \"${REPORT_MAX_GAP_SECONDS}s\"), from: v.timeRangeStart), stop: date.add(d: duration(v: \"${REPORT_MAX_GAP_SECONDS}s\"), to: v.timeRangeStop))\n  |> filter(fn: (r) => r._measurement == \"fridge_zone_state\" and r.zone == \"0\" and r._field == \"temp_displayed\")\n  |> filter(fn: (r) => r._time <= now())\n  |> sort(columns: [\"_time\"])\n  |> map(fn: (r) => ({r with _value: if math.isNaN(f: float(v: r._value)) or math.isInf(f: float(v: r._value), sign: 0) then 3 else if r._value <= float(v: ${TEMP_ALERT_LOW_C}) then 2 else if r._value >= float(v: ${TEMP_ALERT_HIGH_C}) then 1 else 0}))\n  |> duplicate(column: \"_value\", as: \"current_state\")\n  |> difference(keepFirst: true)\n  |> elapsed(unit: 1ns)\n  |> filter(fn: (r) => exists r._value and r.elapsed > 0 and r.elapsed <= int(v: float(v: ${REPORT_MAX_GAP_SECONDS}) * 1000000000.0) and r.current_state != 3 and r.current_state - r._value != 3)\n  |> map(fn: (r) => {\n      previous = r.current_state - r._value\n      begin = time(v: int(v: r._time) - r.elapsed)\n      a = if begin < v.timeRangeStart then v.timeRangeStart else begin\n      b = if r._time > v.timeRangeStop then v.timeRangeStop else r._time\n      seconds = float(v: int(v: b) - int(v: a)) / 1000000000.0\n      return {r with _value: if seconds > 0.0 and previous != 0 then seconds else 0.0}\n  })\n  |> group()\n  |> sum()",
          "refId": "A"
        }
      ],
      "title": "Time Outside Limits",
      "type": "stat",
      "description": "Estimated seconds in the selected range, classified by the previous reading. Inclusive software limits. Only finite endpoint pairs within ${REPORT_MAX_GAP_SECONDS}s count; unknown gaps are excluded. Data predating this update is supported. Download calendar-month details from Monthly reports."
    },
    {
      "datasource": {
        "type": "influxdb",
        "uid": "${DS_INFLUXDB}"
      },
      "fieldConfig": {
        "defaults": {
          "color": {
            "mode": "fixed",
            "fixedColor": "orange"
          },
          "decimals": 0,
          "unit": "s",
          "displayName": "High Temperature Time",
          "noValue": "No observed intervals"
        },
        "overrides": []
      },
      "gridPos": {
        "x": 6,
        "y": 8,
        "w": 6,
        "h": 4
      },
      "id": 41,
      "options": {
        "colorMode": "value",
        "graphMode": "none",
        "justifyMode": "auto",
        "orientation": "horizontal",
        "reduceOptions": {
          "calcs": [
            "lastNotNull"
          ],
          "fields": "",
          "values": false
        },
        "textMode": "auto",
        "wideLayout": true
      },
      "targets": [
        {
          "datasource": {
            "type": "influxdb",
            "uid": "${DS_INFLUXDB}"
          },
          "query": "import \"date\"\nimport \"math\"\n\nfrom(bucket: \"${INFLUX_BUCKET}\")\n  |> range(start: date.sub(d: duration(v: \"${REPORT_MAX_GAP_SECONDS}s\"), from: v.timeRangeStart), stop: date.add(d: duration(v: \"${REPORT_MAX_GAP_SECONDS}s\"), to: v.timeRangeStop))\n  |> filter(fn: (r) => r._measurement == \"fridge_zone_state\" and r.zone == \"0\" and r._field == \"temp_displayed\")\n  |> filter(fn: (r) => r._time <= now())\n  |> sort(columns: [\"_time\"])\n  |> map(fn: (r) => ({r with _value: if math.isNaN(f: float(v: r._value)) or math.isInf(f: float(v: r._value), sign: 0) then 3 else if r._value <= float(v: ${TEMP_ALERT_LOW_C}) then 2 else if r._value >= float(v: ${TEMP_ALERT_HIGH_C}) then 1 else 0}))\n  |> duplicate(column: \"_value\", as: \"current_state\")\n  |> difference(keepFirst: true)\n  |> elapsed(unit: 1ns)\n  |> filter(fn: (r) => exists r._value and r.elapsed > 0 and r.elapsed <= int(v: float(v: ${REPORT_MAX_GAP_SECONDS}) * 1000000000.0) and r.current_state != 3 and r.current_state - r._value != 3)\n  |> map(fn: (r) => {\n      previous = r.current_state - r._value\n      begin = time(v: int(v: r._time) - r.elapsed)\n      a = if begin < v.timeRangeStart then v.timeRangeStart else begin\n      b = if r._time > v.timeRangeStop then v.timeRangeStop else r._time\n      seconds = float(v: int(v: b) - int(v: a)) / 1000000000.0\n      return {r with _value: if seconds > 0.0 and previous == 1 then seconds else 0.0}\n  })\n  |> group()\n  |> sum()",
          "refId": "A"
        }
      ],
      "title": "High Temperature Time",
      "type": "stat",
      "description": "Estimated seconds in the selected range, classified by the previous reading. Inclusive software limits. Only finite endpoint pairs within ${REPORT_MAX_GAP_SECONDS}s count; unknown gaps are excluded. Data predating this update is supported. Download calendar-month details from Monthly reports."
    },
    {
      "datasource": {
        "type": "influxdb",
        "uid": "${DS_INFLUXDB}"
      },
      "fieldConfig": {
        "defaults": {
          "color": {
            "mode": "fixed",
            "fixedColor": "orange"
          },
          "decimals": 0,
          "unit": "s",
          "displayName": "Low Temperature Time",
          "noValue": "No observed intervals"
        },
        "overrides": []
      },
      "gridPos": {
        "x": 12,
        "y": 8,
        "w": 6,
        "h": 4
      },
      "id": 42,
      "options": {
        "colorMode": "value",
        "graphMode": "none",
        "justifyMode": "auto",
        "orientation": "horizontal",
        "reduceOptions": {
          "calcs": [
            "lastNotNull"
          ],
          "fields": "",
          "values": false
        },
        "textMode": "auto",
        "wideLayout": true
      },
      "targets": [
        {
          "datasource": {
            "type": "influxdb",
            "uid": "${DS_INFLUXDB}"
          },
          "query": "import \"date\"\nimport \"math\"\n\nfrom(bucket: \"${INFLUX_BUCKET}\")\n  |> range(start: date.sub(d: duration(v: \"${REPORT_MAX_GAP_SECONDS}s\"), from: v.timeRangeStart), stop: date.add(d: duration(v: \"${REPORT_MAX_GAP_SECONDS}s\"), to: v.timeRangeStop))\n  |> filter(fn: (r) => r._measurement == \"fridge_zone_state\" and r.zone == \"0\" and r._field == \"temp_displayed\")\n  |> filter(fn: (r) => r._time <= now())\n  |> sort(columns: [\"_time\"])\n  |> map(fn: (r) => ({r with _value: if math.isNaN(f: float(v: r._value)) or math.isInf(f: float(v: r._value), sign: 0) then 3 else if r._value <= float(v: ${TEMP_ALERT_LOW_C}) then 2 else if r._value >= float(v: ${TEMP_ALERT_HIGH_C}) then 1 else 0}))\n  |> duplicate(column: \"_value\", as: \"current_state\")\n  |> difference(keepFirst: true)\n  |> elapsed(unit: 1ns)\n  |> filter(fn: (r) => exists r._value and r.elapsed > 0 and r.elapsed <= int(v: float(v: ${REPORT_MAX_GAP_SECONDS}) * 1000000000.0) and r.current_state != 3 and r.current_state - r._value != 3)\n  |> map(fn: (r) => {\n      previous = r.current_state - r._value\n      begin = time(v: int(v: r._time) - r.elapsed)\n      a = if begin < v.timeRangeStart then v.timeRangeStart else begin\n      b = if r._time > v.timeRangeStop then v.timeRangeStop else r._time\n      seconds = float(v: int(v: b) - int(v: a)) / 1000000000.0\n      return {r with _value: if seconds > 0.0 and previous == 2 then seconds else 0.0}\n  })\n  |> group()\n  |> sum()",
          "refId": "A"
        }
      ],
      "title": "Low Temperature Time",
      "type": "stat",
      "description": "Estimated seconds in the selected range, classified by the previous reading. Inclusive software limits. Only finite endpoint pairs within ${REPORT_MAX_GAP_SECONDS}s count; unknown gaps are excluded. Data predating this update is supported. Download calendar-month details from Monthly reports."
    },
    {
      "datasource": {
        "type": "influxdb",
        "uid": "${DS_INFLUXDB}"
      },
      "fieldConfig": {
        "defaults": {
          "color": {
            "mode": "fixed",
            "fixedColor": "blue"
          },
          "decimals": 0,
          "unit": "s",
          "displayName": "Observed Temperature Time",
          "noValue": "No observed intervals"
        },
        "overrides": []
      },
      "gridPos": {
        "x": 18,
        "y": 8,
        "w": 6,
        "h": 4
      },
      "id": 43,
      "options": {
        "colorMode": "value",
        "graphMode": "none",
        "justifyMode": "auto",
        "orientation": "horizontal",
        "reduceOptions": {
          "calcs": [
            "lastNotNull"
          ],
          "fields": "",
          "values": false
        },
        "textMode": "auto",
        "wideLayout": true
      },
      "targets": [
        {
          "datasource": {
            "type": "influxdb",
            "uid": "${DS_INFLUXDB}"
          },
          "query": "import \"date\"\nimport \"math\"\n\nfrom(bucket: \"${INFLUX_BUCKET}\")\n  |> range(start: date.sub(d: duration(v: \"${REPORT_MAX_GAP_SECONDS}s\"), from: v.timeRangeStart), stop: date.add(d: duration(v: \"${REPORT_MAX_GAP_SECONDS}s\"), to: v.timeRangeStop))\n  |> filter(fn: (r) => r._measurement == \"fridge_zone_state\" and r.zone == \"0\" and r._field == \"temp_displayed\")\n  |> filter(fn: (r) => r._time <= now())\n  |> sort(columns: [\"_time\"])\n  |> map(fn: (r) => ({r with _value: if math.isNaN(f: float(v: r._value)) or math.isInf(f: float(v: r._value), sign: 0) then 3 else if r._value <= float(v: ${TEMP_ALERT_LOW_C}) then 2 else if r._value >= float(v: ${TEMP_ALERT_HIGH_C}) then 1 else 0}))\n  |> duplicate(column: \"_value\", as: \"current_state\")\n  |> difference(keepFirst: true)\n  |> elapsed(unit: 1ns)\n  |> filter(fn: (r) => exists r._value and r.elapsed > 0 and r.elapsed <= int(v: float(v: ${REPORT_MAX_GAP_SECONDS}) * 1000000000.0) and r.current_state != 3 and r.current_state - r._value != 3)\n  |> map(fn: (r) => {\n      previous = r.current_state - r._value\n      begin = time(v: int(v: r._time) - r.elapsed)\n      a = if begin < v.timeRangeStart then v.timeRangeStart else begin\n      b = if r._time > v.timeRangeStop then v.timeRangeStop else r._time\n      seconds = float(v: int(v: b) - int(v: a)) / 1000000000.0\n      return {r with _value: if seconds > 0.0 and true then seconds else 0.0}\n  })\n  |> group()\n  |> sum()",
          "refId": "A"
        }
      ],
      "title": "Observed Temperature Time",
      "type": "stat",
      "description": "Estimated seconds in the selected range, classified by the previous reading. Inclusive software limits. Only finite endpoint pairs within ${REPORT_MAX_GAP_SECONDS}s count; unknown gaps are excluded. Data predating this update is supported. Download calendar-month details from Monthly reports."
    },
    {
      "datasource": {
        "type": "influxdb",
        "uid": "${DS_INFLUXDB}"
      },
      "fieldConfig": {
        "defaults": {
          "color": {
            "mode": "fixed",
            "fixedColor": "blue"
          },
          "decimals": 0,
          "unit": "short",
          "displayName": "Door Openings",
          "noValue": "No observations"
        },
        "overrides": []
      },
      "gridPos": {
        "h": 4,
        "w": 6,
        "x": 0,
        "y": 12
      },
      "id": 5,
      "options": {
        "colorMode": "value",
        "graphMode": "none",
        "justifyMode": "auto",
        "orientation": "horizontal",
        "reduceOptions": {
          "calcs": [
            "lastNotNull"
          ],
          "fields": "",
          "values": false
        },
        "textMode": "auto",
        "wideLayout": true
      },
      "targets": [
        {
          "datasource": {
            "type": "influxdb",
            "uid": "${DS_INFLUXDB}"
          },
          "query": "from(bucket: \"${INFLUX_BUCKET}\")\n  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)\n  |> filter(fn: (r) => r._measurement == \"fridge_door_metrics\" and r.zone == \"0\" and r._field == \"openings_delta\")\n  |> group()\n  |> sum()",
          "refId": "A"
        }
      ],
      "title": "Door Openings",
      "type": "stat",
      "description": "Observed closed-to-open transitions in the selected time range; startup in an open state and gaps do not count as an opening. Statistics start with this feature; no historical backfill. No door-closed notification is sent."
    },
    {
      "datasource": {
        "type": "influxdb",
        "uid": "${DS_INFLUXDB}"
      },
      "fieldConfig": {
        "defaults": {
          "color": {
            "mode": "thresholds"
          },
          "decimals": 0,
          "mappings": [],
          "thresholds": {
            "mode": "absolute",
            "steps": [
              {
                "color": "green",
                "value": 0
              },
              {
                "color": "yellow",
                "value": 1
              }
            ]
          },
          "unit": "none",
          "displayName": "High Temperature Alert Readings"
        },
        "overrides": []
      },
      "gridPos": {
        "h": 4,
        "w": 6,
        "x": 6,
        "y": 12
      },
      "id": 6,
      "options": {
        "colorMode": "value",
        "graphMode": "none",
        "justifyMode": "auto",
        "orientation": "horizontal",
        "reduceOptions": {
          "calcs": [
            "lastNotNull"
          ],
          "fields": "",
          "values": false
        },
        "textMode": "auto",
        "wideLayout": true
      },
      "targets": [
        {
          "datasource": {
            "type": "influxdb",
            "uid": "${DS_INFLUXDB}"
          },
          "query": "from(bucket: \"${INFLUX_BUCKET}\")\n  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)\n  |> filter(fn: (r) => r._measurement == \"fridge_zone_state\" and r._field == \"temp_displayed\")\n  |> map(fn: (r) => ({r with _value: if r._value >= float(v: ${TEMP_ALERT_HIGH_C}) then 1 else 0}))\n  |> sum()",
          "refId": "A"
        }
      ],
      "title": "High Temperature Alert Readings",
      "type": "stat",
      "description": "Uses displayed temperature >= ${TEMP_ALERT_HIGH_C}°C, the same condition used for Slack and WhatsApp. Number of qualifying stored readings, not number of notifications. Historical readings use the current policy."
    },
    {
      "datasource": {
        "type": "influxdb",
        "uid": "${DS_INFLUXDB}"
      },
      "fieldConfig": {
        "defaults": {
          "color": {
            "mode": "thresholds"
          },
          "decimals": 0,
          "mappings": [],
          "thresholds": {
            "mode": "absolute",
            "steps": [
              {
                "color": "green",
                "value": 0
              },
              {
                "color": "yellow",
                "value": 1
              }
            ]
          },
          "unit": "none",
          "displayName": "Low Temperature Alert Readings"
        },
        "overrides": []
      },
      "gridPos": {
        "h": 4,
        "w": 6,
        "x": 12,
        "y": 12
      },
      "id": 7,
      "options": {
        "colorMode": "value",
        "graphMode": "none",
        "justifyMode": "auto",
        "orientation": "horizontal",
        "reduceOptions": {
          "calcs": [
            "lastNotNull"
          ],
          "fields": "",
          "values": false
        },
        "textMode": "auto",
        "wideLayout": true
      },
      "targets": [
        {
          "datasource": {
            "type": "influxdb",
            "uid": "${DS_INFLUXDB}"
          },
          "query": "from(bucket: \"${INFLUX_BUCKET}\")\n  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)\n  |> filter(fn: (r) => r._measurement == \"fridge_zone_state\" and r._field == \"temp_displayed\")\n  |> map(fn: (r) => ({r with _value: if r._value <= float(v: ${TEMP_ALERT_LOW_C}) then 1 else 0}))\n  |> sum()",
          "refId": "A"
        }
      ],
      "title": "Low Temperature Alert Readings",
      "type": "stat",
      "description": "Uses displayed temperature <= ${TEMP_ALERT_LOW_C}°C, the same condition used for Slack and WhatsApp. Number of qualifying stored readings, not number of notifications. Historical readings use the current policy."
    },
    {
      "datasource": {
        "type": "influxdb",
        "uid": "${DS_INFLUXDB}"
      },
      "fieldConfig": {
        "defaults": {
          "color": {
            "mode": "thresholds"
          },
          "decimals": 0,
          "mappings": [],
          "thresholds": {
            "mode": "absolute",
            "steps": [
              {
                "color": "green",
                "value": 0
              },
              {
                "color": "yellow",
                "value": 1
              }
            ]
          },
          "unit": "none",
          "displayName": "Freezer Emergency Readings"
        },
        "overrides": []
      },
      "gridPos": {
        "h": 4,
        "w": 6,
        "x": 18,
        "y": 12
      },
      "id": 8,
      "options": {
        "colorMode": "value",
        "graphMode": "none",
        "justifyMode": "auto",
        "orientation": "horizontal",
        "reduceOptions": {
          "calcs": [
            "lastNotNull"
          ],
          "fields": "",
          "values": false
        },
        "textMode": "auto",
        "wideLayout": true
      },
      "targets": [
        {
          "datasource": {
            "type": "influxdb",
            "uid": "${DS_INFLUXDB}"
          },
          "query": "from(bucket: \"${INFLUX_BUCKET}\")\n  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)\n  |> filter(fn: (r) => r._measurement == \"fridge_zone_state\" and r._field == \"emergency_alarm\")\n  |> sum()",
          "refId": "A"
        }
      ],
      "title": "Freezer Emergency Readings",
      "type": "stat",
      "description": "Emergency state reported by the freezer itself; separate from the software temperature alarm policy."
    },
    {
      "datasource": {
        "type": "influxdb",
        "uid": "${DS_INFLUXDB}"
      },
      "fieldConfig": {
        "defaults": {
          "color": {
            "mode": "fixed",
            "fixedColor": "blue"
          },
          "decimals": 0,
          "unit": "s",
          "displayName": "Current Door Open Duration",
          "noValue": "No observations"
        },
        "overrides": []
      },
      "gridPos": {
        "h": 4,
        "w": 12,
        "x": 0,
        "y": 16
      },
      "id": 20,
      "options": {
        "colorMode": "value",
        "graphMode": "none",
        "justifyMode": "auto",
        "orientation": "horizontal",
        "reduceOptions": {
          "calcs": [
            "lastNotNull"
          ],
          "fields": "",
          "values": false
        },
        "textMode": "auto",
        "wideLayout": true
      },
      "targets": [
        {
          "datasource": {
            "type": "influxdb",
            "uid": "${DS_INFLUXDB}"
          },
          "query": "from(bucket: \"${INFLUX_BUCKET}\")\n  |> range(start: -${DOOR_MAX_GAP_SECONDS}s)\n  |> filter(fn: (r) => r._measurement == \"fridge_door_metrics\" and r.zone == \"0\" and r._field == \"current_open_seconds\")\n  |> group()\n  |> last()",
          "refId": "A"
        }
      ],
      "title": "Current Door Open Duration",
      "type": "stat",
      "description": "Latest continuously observed opening; zero when closed. Independent of the selected history range. No value when the last door observation is older than ${DOOR_MAX_GAP_SECONDS}s. Statistics start with this feature; no historical backfill. No door-closed notification is sent."
    },
    {
      "datasource": {
        "type": "influxdb",
        "uid": "${DS_INFLUXDB}"
      },
      "fieldConfig": {
        "defaults": {
          "color": {
            "mode": "fixed",
            "fixedColor": "blue"
          },
          "decimals": 0,
          "unit": "s",
          "displayName": "Total Door Open Time",
          "noValue": "No observations"
        },
        "overrides": []
      },
      "gridPos": {
        "h": 4,
        "w": 12,
        "x": 12,
        "y": 16
      },
      "id": 21,
      "options": {
        "colorMode": "value",
        "graphMode": "none",
        "justifyMode": "auto",
        "orientation": "horizontal",
        "reduceOptions": {
          "calcs": [
            "lastNotNull"
          ],
          "fields": "",
          "values": false
        },
        "textMode": "auto",
        "wideLayout": true
      },
      "targets": [
        {
          "datasource": {
            "type": "influxdb",
            "uid": "${DS_INFLUXDB}"
          },
          "query": "from(bucket: \"${INFLUX_BUCKET}\")\n  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)\n  |> filter(fn: (r) => r._measurement == \"fridge_door_metrics\" and r.zone == \"0\" and r._field == \"open_seconds_delta\")\n  |> group()\n  |> sum()",
          "refId": "A"
        }
      ],
      "title": "Total Door Open Time",
      "type": "stat",
      "description": "Estimated open time in the selected range. Only intervals between known readings within the configured observation gap are counted. Intervals are attributed to their ending timestamp. Statistics start with this feature; no historical backfill. No door-closed notification is sent."
    },
    {
      "datasource": {
        "type": "influxdb",
        "uid": "${DS_INFLUXDB}"
      },
      "fieldConfig": {
        "defaults": {
          "color": {
            "mode": "palette-classic"
          },
          "custom": {
            "drawStyle": "line",
            "fillOpacity": 0,
            "lineInterpolation": "linear",
            "lineWidth": 2,
            "pointSize": 4,
            "showPoints": "never",
            "spanNulls": false
          },
          "mappings": [],
          "unit": "celsius"
        },
        "overrides": [
          {
            "matcher": {
              "id": "byFrameRefID",
              "options": "A"
            },
            "properties": [
              {
                "id": "displayName",
                "value": "Temperature"
              }
            ]
          },
          {
            "matcher": {
              "id": "byFrameRefID",
              "options": "B"
            },
            "properties": [
              {
                "id": "displayName",
                "value": "Target Temperature"
              }
            ]
          },
          {
            "matcher": {
              "id": "byFrameRefID",
              "options": "C"
            },
            "properties": [
              {
                "id": "displayName",
                "value": "Alert Upper Limit (${TEMP_ALERT_HIGH_C}°C)"
              },
              {
                "id": "color",
                "value": {
                  "mode": "fixed",
                  "fixedColor": "red"
                }
              },
              {
                "id": "custom.lineStyle",
                "value": {
                  "fill": "dash",
                  "dash": [
                    8,
                    4
                  ]
                }
              }
            ]
          },
          {
            "matcher": {
              "id": "byFrameRefID",
              "options": "D"
            },
            "properties": [
              {
                "id": "displayName",
                "value": "Alert Lower Limit (${TEMP_ALERT_LOW_C}°C)"
              },
              {
                "id": "color",
                "value": {
                  "mode": "fixed",
                  "fixedColor": "red"
                }
              },
              {
                "id": "custom.lineStyle",
                "value": {
                  "fill": "dash",
                  "dash": [
                    8,
                    4
                  ]
                }
              }
            ]
          },
          {
            "matcher": {
              "id": "byFrameRefID",
              "options": "E"
            },
            "properties": [
              {
                "id": "displayName",
                "value": "Freezer Upper Limit"
              },
              {
                "id": "color",
                "value": {
                  "mode": "fixed",
                  "fixedColor": "#8e8e8e"
                }
              },
              {
                "id": "custom.lineStyle",
                "value": {
                  "fill": "dash",
                  "dash": [
                    2,
                    4
                  ]
                }
              }
            ]
          },
          {
            "matcher": {
              "id": "byFrameRefID",
              "options": "F"
            },
            "properties": [
              {
                "id": "displayName",
                "value": "Freezer Lower Limit"
              },
              {
                "id": "color",
                "value": {
                  "mode": "fixed",
                  "fixedColor": "#8e8e8e"
                }
              },
              {
                "id": "custom.lineStyle",
                "value": {
                  "fill": "dash",
                  "dash": [
                    2,
                    4
                  ]
                }
              }
            ]
          }
        ]
      },
      "gridPos": {
        "h": 10,
        "w": 24,
        "x": 0,
        "y": 20
      },
      "id": 9,
      "options": {
        "legend": {
          "calcs": [
            "lastNotNull"
          ],
          "displayMode": "list",
          "placement": "bottom",
          "showLegend": true
        },
        "tooltip": {
          "mode": "single",
          "sort": "none"
        }
      },
      "targets": [
        {
          "datasource": {
            "type": "influxdb",
            "uid": "${DS_INFLUXDB}"
          },
          "query": "from(bucket: \"${INFLUX_BUCKET}\")\n  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)\n  |> filter(fn: (r) => r._measurement == \"fridge_zone_state\" and r._field == \"temp_displayed\")\n  |> aggregateWindow(every: v.windowPeriod, fn: last, createEmpty: false)",
          "refId": "A"
        },
        {
          "datasource": {
            "type": "influxdb",
            "uid": "${DS_INFLUXDB}"
          },
          "query": "from(bucket: \"${INFLUX_BUCKET}\")\n  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)\n  |> filter(fn: (r) => r._measurement == \"fridge_zone_state\" and r._field == \"temp_setpoint\")\n  |> aggregateWindow(every: v.windowPeriod, fn: last, createEmpty: false)",
          "refId": "B"
        },
        {
          "datasource": {
            "type": "influxdb",
            "uid": "${DS_INFLUXDB}"
          },
          "query": "from(bucket: \"${INFLUX_BUCKET}\")\n  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)\n  |> filter(fn: (r) => r._measurement == \"fridge_zone_state\" and r._field == \"temp_displayed\")\n  |> aggregateWindow(every: v.windowPeriod, fn: last, createEmpty: false)\n  |> map(fn: (r) => ({r with _value: float(v: ${TEMP_ALERT_HIGH_C})}))",
          "refId": "C"
        },
        {
          "datasource": {
            "type": "influxdb",
            "uid": "${DS_INFLUXDB}"
          },
          "query": "from(bucket: \"${INFLUX_BUCKET}\")\n  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)\n  |> filter(fn: (r) => r._measurement == \"fridge_zone_state\" and r._field == \"temp_displayed\")\n  |> aggregateWindow(every: v.windowPeriod, fn: last, createEmpty: false)\n  |> map(fn: (r) => ({r with _value: float(v: ${TEMP_ALERT_LOW_C})}))",
          "refId": "D"
        },
        {
          "datasource": {
            "type": "influxdb",
            "uid": "${DS_INFLUXDB}"
          },
          "query": "from(bucket: \"${INFLUX_BUCKET}\")\n  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)\n  |> filter(fn: (r) => r._measurement == \"fridge_zone_state\" and r._field == \"upper_alarm_limit\")\n  |> aggregateWindow(every: v.windowPeriod, fn: last, createEmpty: false)",
          "refId": "E"
        },
        {
          "datasource": {
            "type": "influxdb",
            "uid": "${DS_INFLUXDB}"
          },
          "query": "from(bucket: \"${INFLUX_BUCKET}\")\n  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)\n  |> filter(fn: (r) => r._measurement == \"fridge_zone_state\" and r._field == \"lower_alarm_limit\")\n  |> aggregateWindow(every: v.windowPeriod, fn: last, createEmpty: false)",
          "refId": "F"
        }
      ],
      "title": "Temperature History",
      "type": "timeseries",
      "description": "Red dashed lines are the Slack/WhatsApp limits (${TEMP_ALERT_LOW_C}°C and ${TEMP_ALERT_HIGH_C}°C). Grey dotted lines are limits reported by the freezer; these are not changed. Historical alert lines use the current software policy."
    },
    {
      "datasource": {
        "type": "influxdb",
        "uid": "${DS_INFLUXDB}"
      },
      "fieldConfig": {
        "defaults": {
          "color": {
            "mode": "fixed",
            "fixedColor": "green"
          },
          "mappings": [
            {
              "type": "value",
              "options": {
                "0": {
                  "color": "green",
                  "text": "Closed"
                },
                "1": {
                  "color": "red",
                  "text": "Open"
                }
              }
            }
          ],
          "unit": "none",
          "displayName": "Door Status",
          "noValue": "No data"
        },
        "overrides": []
      },
      "gridPos": {
        "h": 6,
        "w": 12,
        "x": 0,
        "y": 31
      },
      "id": 10,
      "options": {
        "showValue": "auto",
        "legend": {
          "showLegend": true,
          "displayMode": "list",
          "placement": "bottom"
        }
      },
      "targets": [
        {
          "datasource": {
            "type": "influxdb",
            "uid": "${DS_INFLUXDB}"
          },
          "query": "from(bucket: \"${INFLUX_BUCKET}\")\n  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)\n  |> filter(fn: (r) => r._measurement == \"fridge_zone_state\" and r._field == \"door\")\n  |> aggregateWindow(every: v.windowPeriod, fn: last, createEmpty: false)",
          "refId": "A"
        }
      ],
      "title": "Door History",
      "description": "Door state is shown immediately; notification is sent only after more than ${DOOR_OPEN_SECONDS} seconds of observed continuous opening.",
      "type": "state-timeline"
    },
    {
      "datasource": {
        "type": "influxdb",
        "uid": "${DS_INFLUXDB}"
      },
      "fieldConfig": {
        "defaults": {
          "color": {
            "mode": "fixed",
            "fixedColor": "green"
          },
          "mappings": [
            {
              "type": "value",
              "options": {
                "0": {
                  "color": "green",
                  "text": "Normal"
                },
                "1": {
                  "color": "red",
                  "text": "Alarm"
                }
              }
            }
          ],
          "unit": "none",
          "noValue": "No data"
        },
        "overrides": [
          {
            "matcher": {
              "id": "byFrameRefID",
              "options": "A"
            },
            "properties": [
              {
                "id": "displayName",
                "value": "High Temperature Alert"
              }
            ]
          },
          {
            "matcher": {
              "id": "byFrameRefID",
              "options": "B"
            },
            "properties": [
              {
                "id": "displayName",
                "value": "Low Temperature Alert"
              }
            ]
          },
          {
            "matcher": {
              "id": "byFrameRefID",
              "options": "C"
            },
            "properties": [
              {
                "id": "displayName",
                "value": "Freezer Emergency Status"
              }
            ]
          }
        ]
      },
      "gridPos": {
        "h": 6,
        "w": 12,
        "x": 12,
        "y": 31
      },
      "id": 11,
      "options": {
        "showValue": "auto",
        "legend": {
          "showLegend": true,
          "displayMode": "list",
          "placement": "bottom"
        }
      },
      "targets": [
        {
          "datasource": {
            "type": "influxdb",
            "uid": "${DS_INFLUXDB}"
          },
          "query": "from(bucket: \"${INFLUX_BUCKET}\")\n  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)\n  |> filter(fn: (r) => r._measurement == \"fridge_zone_state\" and r._field == \"temp_displayed\")\n  |> map(fn: (r) => ({r with _value: if r._value >= float(v: ${TEMP_ALERT_HIGH_C}) then 1 else 0}))\n  |> aggregateWindow(every: v.windowPeriod, fn: last, createEmpty: false)",
          "refId": "A"
        },
        {
          "datasource": {
            "type": "influxdb",
            "uid": "${DS_INFLUXDB}"
          },
          "query": "from(bucket: \"${INFLUX_BUCKET}\")\n  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)\n  |> filter(fn: (r) => r._measurement == \"fridge_zone_state\" and r._field == \"temp_displayed\")\n  |> map(fn: (r) => ({r with _value: if r._value <= float(v: ${TEMP_ALERT_LOW_C}) then 1 else 0}))\n  |> aggregateWindow(every: v.windowPeriod, fn: last, createEmpty: false)",
          "refId": "B"
        },
        {
          "datasource": {
            "type": "influxdb",
            "uid": "${DS_INFLUXDB}"
          },
          "query": "from(bucket: \"${INFLUX_BUCKET}\")\n  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)\n  |> filter(fn: (r) => r._measurement == \"fridge_zone_state\" and r._field == \"emergency_alarm\")\n  |> aggregateWindow(every: v.windowPeriod, fn: last, createEmpty: false)",
          "refId": "C"
        }
      ],
      "title": "Temperature Alert and Freezer Status History",
      "type": "state-timeline",
      "description": "High/low temperature alerts use the Slack/WhatsApp limits (${TEMP_ALERT_LOW_C}°C / ${TEMP_ALERT_HIGH_C}°C). The emergency row shows the freezer-reported state. Historical readings use the current policy."
    }
  ],
  "refresh": "30s",
  "schemaVersion": 39,
  "style": "dark",
  "tags": [
    "liebherr",
    "fridge",
    "temperature"
  ],
  "templating": {
    "list": []
  },
  "time": {
    "from": "now-7d",
    "to": "now"
  },
  "timepicker": {},
  "timezone": "browser",
  "title": "Liebherr Freezer SFFfg 4001",
  "uid": "liebherr-fridge-operations",
  "version": 4,
  "description": "Slack and WhatsApp temperature alarms: at or below ${TEMP_ALERT_LOW_C}°C, or at or above ${TEMP_ALERT_HIGH_C}°C. Recovery strictly inside those limits. Freezer-reported limits and emergency status are separate."
}
