import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from door_metrics import DoorMetrics


class DoorMetricsTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "door.json"
        self.now = 1_000_000_000_000
        self.points = {}
        self.metrics = self.reload()

    def reload(self):
        return DoorMetrics(self.path, 60, lambda: self.now)

    def write(self, sample):
        self.points[(sample["serial"], sample["time_ns"])] = sample

    def observe(self, door, after=15, serial="freezer"):
        self.now += after * 1_000_000_000
        self.metrics.observe(door, "model", serial, self.write)
        return self.metrics.state.get("pending")

    def total(self, field):
        return sum(p["fields"][field] for p in self.points.values())

    def test_open_duration_total_and_one_opening(self):
        self.observe(0)
        self.observe(1)
        self.observe(1, 30)
        self.assertEqual(list(self.points.values())[-1]["fields"]["current_open_seconds"], 30)
        self.observe(0)
        self.assertEqual(self.total("open_seconds_delta"), 45)
        self.assertEqual(self.total("openings_delta"), 1)
        self.assertEqual(list(self.points.values())[-1]["fields"]["current_open_seconds"], 0)
        self.observe(0)
        self.observe(1)
        self.assertEqual(self.total("openings_delta"), 2)

    def test_startup_already_open_is_not_a_confirmed_opening(self):
        self.observe(1)
        self.observe(1)
        self.assertEqual(self.total("openings_delta"), 0)
        self.assertEqual(self.total("open_seconds_delta"), 15)

    def test_restart_preserves_bounded_continuity(self):
        self.observe(0)
        self.observe(1)
        self.metrics = self.reload()
        self.observe(1)
        self.assertEqual(self.total("openings_delta"), 1)
        self.assertEqual(self.total("open_seconds_delta"), 15)

    def test_unknown_and_long_gaps_do_not_invent_time_or_openings(self):
        self.observe(0)
        self.observe(1, 61)
        self.observe(1)
        self.observe(None)
        self.observe(1)
        self.observe(1, 61)
        self.assertEqual(self.total("openings_delta"), 0)
        self.assertEqual(self.total("open_seconds_delta"), 15)
        self.assertEqual(list(self.points.values())[-1]["fields"]["current_open_seconds"], 0)

    def test_clock_rollback_and_new_appliance_reset_continuity(self):
        self.observe(1)
        self.observe(1, -1)
        self.observe(1, serial="other freezer")
        self.assertEqual(self.total("open_seconds_delta"), 0)
        self.assertEqual(self.total("openings_delta"), 0)

    def test_pending_write_survives_restart_without_double_count(self):
        self.observe(0)
        def ambiguous(sample):
            self.write(sample)
            raise RuntimeError("write accepted but response lost")
        self.now += 15 * 1_000_000_000
        self.assertFalse(self.metrics.observe(1, "model", "freezer", ambiguous))
        pending = json.loads(self.path.read_text())["pending"]
        self.metrics = self.reload()
        self.observe(1)
        self.assertIn(("freezer", pending["time_ns"]), self.points)
        self.assertEqual(self.total("openings_delta"), 1)
        self.assertEqual(self.total("open_seconds_delta"), 15)
        self.assertNotIn("pending", json.loads(self.path.read_text()))

    def test_unavailable_database_retains_pending_before_new_observation(self):
        def fail(sample):
            raise RuntimeError("offline")
        self.metrics.observe(0, "model", "freezer", fail)
        first = json.loads(self.path.read_text())["pending"]
        self.now += 15 * 1_000_000_000
        self.metrics.observe(1, "model", "freezer", fail)
        self.assertEqual(json.loads(self.path.read_text())["pending"], first)
        self.metrics = self.reload()
        self.observe(1, after=61)
        self.assertEqual(self.total("openings_delta"), 0)
        self.assertEqual(self.total("open_seconds_delta"), 0)

    def test_save_failure_never_writes_unpersisted_metrics(self):
        with patch.object(self.metrics, "save", side_effect=OSError("disk full")):
            self.assertFalse(self.metrics.observe(1, "model", "freezer", self.write))
        self.assertEqual(self.points, {})

    def test_corrupt_state_is_preserved_and_metrics_blocked(self):
        self.path.write_text("corrupt")
        self.metrics = self.reload()
        self.assertFalse(self.metrics.observe(1, "model", "freezer", self.write))
        self.assertEqual(self.points, {})
        self.assertEqual(self.path.read_text(), "corrupt")

    def test_invalid_door_types_do_not_count_as_closed(self):
        self.observe(0)
        for value in [True, "1", 2]:
            self.observe(value)
            self.observe(1)
        self.assertEqual(self.total("openings_delta"), 0)
