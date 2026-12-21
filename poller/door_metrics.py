"""Persist sampled door intervals and replay writes with stable Influx timestamps."""
import json
import os
import time
from pathlib import Path


class DoorMetrics:
    def __init__(self, path, max_gap_seconds, clock=time.time_ns):
        self.path = Path(path)
        self.max_gap_ns = int(max_gap_seconds * 1_000_000_000)
        self.clock = clock
        self.state = {}
        self.blocked = False
        try:
            self.state = json.loads(self.path.read_text())
            if not isinstance(self.state, dict):
                raise ValueError("Invalid door metrics state")
            last = self.state.get("last")
            if last is not None and (not isinstance(last, dict) or
                    type(last.get("time_ns")) is not int or last.get("door") not in (0, 1) or
                    not isinstance(last.get("duration"), (int, float)) or last["duration"] < 0):
                raise ValueError("Invalid saved observation")
            pending = self.state.get("pending")
            if pending is not None and (not isinstance(pending, dict) or
                    type(pending.get("time_ns")) is not int or not isinstance(pending.get("fields"), dict)):
                raise ValueError("Invalid pending metrics")
        except FileNotFoundError:
            pass
        except (OSError, ValueError, TypeError):
            self.blocked = True
            print("Door metrics disabled: cannot read saved state safely.", flush=True)

    def save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_suffix(".tmp")
            temporary.write_text(json.dumps(self.state, allow_nan=False), encoding="utf-8")
            temporary.chmod(0o600)
            os.replace(temporary, self.path)
        except (OSError, ValueError):
            self.blocked = True
            raise

    def flush(self, writer):
        pending = self.state.get("pending")
        if pending is not None:
            writer(pending)
            self.state.pop("pending")
            self.save()

    def observe(self, door, model, serial, writer):
        """writer must upsert by measurement/tags/time; retries reuse that identity."""
        if self.blocked:
            return False
        try:
            self.flush(writer)
            now = self.clock()
            last = self.state.get("last") if self.state.get("serial") == serial else None
            if type(door) is not int or door not in (0, 1):
                self.state = {"serial": serial, "last": None}
                self.save()
                return False
            gap = now - last["time_ns"] if last else None
            continuous = gap is not None and 0 <= gap <= self.max_gap_ns
            elapsed = gap / 1_000_000_000 if continuous and last["door"] == 1 else 0.0
            duration = (last["duration"] + elapsed) if continuous and last["door"] == 1 else 0.0
            opening = int(bool(continuous and last["door"] == 0 and door == 1))
            current = duration if door == 1 else 0.0
            point = {"time_ns": now, "serial": serial, "model": model,
                     "fields": {"open_seconds_delta": float(elapsed), "openings_delta": opening,
                                "current_open_seconds": float(current),
                                "observed_open_seconds": float(duration)}}
            self.state = {"serial": serial,
                          "last": {"time_ns": now, "door": door, "duration": current},
                          "pending": point}
            # Persist first. A crash/ambiguous write is replayed as the same point.
            self.save()
            self.flush(writer)
            return True
        except Exception as exc:
            print(f"Door metrics update failed ({type(exc).__name__}); pending data retained.", flush=True)
            return False
