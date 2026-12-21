import json
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from backup import BackupBusy, BackupManager, backup_lock, verify_snapshot
from restore import isolated_host, restore_files


class BackupTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        base = Path(self.directory.name)
        self.root, self.sources = base / "backups", base / "sources"
        self.root.mkdir()
        for folder in ["grafana", "poller-state", "influx-config", "config"]:
            (self.sources / folder).mkdir(parents=True)
        with closing(sqlite3.connect(self.sources / "grafana/grafana.db")) as db:
            db.execute("CREATE TABLE fixture (value TEXT)")
            db.execute("INSERT INTO fixture VALUES ('original')")
            db.commit()
        (self.sources / "poller-state/slack.json").write_text('{"temperature_alarm_sent":true}')
        (self.sources / "influx-config/config.toml").write_text('fixture=true')
        (self.sources / "config/.env").write_text('INFLUX_TOKEN=fake-secret')
        (self.sources / "config/compose.yaml").write_text('services: {}')
        self.now = 1800000000.0
        self.sent = {"Slack": [], "WhatsApp": []}
        self.env = {"BACKUP_MIN_FREE_MB": "1", "BACKUP_KEEP": "2"}
        self.manager = BackupManager(self.env, self.root, self.sources, runner=self.native,
                                     probe=lambda env: None, clock=lambda: self.now,
                                     senders={name: messages.append for name, messages in self.sent.items()})

    def native(self, env, target, timeout):
        target.mkdir()
        (target / "native.manifest").write_text('fixture')
        (target / "native.bolt.gz").write_bytes(b'fixture')

    def snapshot(self):
        self.assertTrue(self.manager.tick(force=True))
        return self.root / self.manager.load_state()["last_snapshot"]

    def test_complete_snapshot_is_consistent_and_restores_to_empty_targets(self):
        snapshot = self.snapshot()
        manifest = verify_snapshot(snapshot)
        self.assertIn('config/.env', manifest['files'])
        with closing(sqlite3.connect(self.sources / 'grafana/grafana.db')) as db:
            db.execute("UPDATE fixture SET value='changed'")
            db.commit()
        targets = Path(self.directory.name) / 'restored'
        restore_files(snapshot, targets)
        with closing(sqlite3.connect(targets / 'grafana/grafana.db')) as db:
            self.assertEqual(db.execute('SELECT value FROM fixture').fetchone()[0], 'original')
        self.assertTrue(json.loads((targets / 'poller-state/slack.json').read_text())['temperature_alarm_sent'])
        self.assertEqual((targets / 'config/.env').read_text(), 'INFLUX_TOKEN=fake-secret')

    def test_retention_only_removes_old_verified_managed_snapshots(self):
        paths = []
        for _ in range(3):
            paths.append(self.snapshot())
            self.now += 1
        self.assertFalse(paths[0].exists())
        self.assertTrue(all(path.exists() for path in paths[1:]))
        unknown = self.root / 'do-not-delete'
        unknown.mkdir()
        incomplete = self.root / '.incomplete-fixture'
        incomplete.mkdir()
        self.manager.rotate()
        self.assertTrue(unknown.exists())
        self.assertTrue(incomplete.exists())

    def test_failure_does_not_rotate_good_backups_or_expose_error_text(self):
        snapshot = self.snapshot()
        def fail(*args):
            raise RuntimeError('fake-secret')
        self.manager.runner = fail
        self.now += 1
        with patch('builtins.print') as output:
            self.assertFalse(self.manager.tick(force=True))
            self.assertFalse(self.manager.tick(force=True))
        self.assertTrue(snapshot.exists())
        self.assertNotIn('fake-secret', str(output.call_args_list))
        self.assertFalse(any(path.name.startswith('.incomplete-') for path in self.root.iterdir()))
        for messages in self.sent.values():
            self.assertEqual(len(messages), 1)
            self.assertIn('BACKUP ALARM', messages[0])
        self.manager.runner = self.native
        self.now += 1
        self.snapshot()
        for messages in self.sent.values():
            self.assertEqual(len(messages), 2)
            self.assertIn('BACKUP RESTORED', messages[1])

    def test_integrity_failure_and_unknown_files_are_detected(self):
        snapshot = self.snapshot()
        (snapshot / 'config/.env').write_text('tampered')
        with self.assertRaises(ValueError):
            verify_snapshot(snapshot)
        self.now += 1
        second = self.snapshot()
        (second / 'extra').write_text('unlisted')
        with self.assertRaises(ValueError):
            verify_snapshot(second)

    def test_restore_preflight_refuses_nonempty_destinations_before_writing(self):
        snapshot = self.snapshot()
        targets = Path(self.directory.name) / 'restored'
        (targets / 'poller-state').mkdir(parents=True)
        (targets / 'poller-state/existing').write_text('keep')
        with self.assertRaises(ValueError):
            restore_files(snapshot, targets)
        self.assertFalse((targets / 'grafana').exists())
        self.assertEqual((targets / 'poller-state/existing').read_text(), 'keep')

    def test_readonly_mount_alias_can_be_verified_for_restore(self):
        snapshot = self.snapshot()
        alias = Path(self.directory.name) / 'snapshot'
        import shutil
        shutil.copytree(snapshot, alias)
        with self.assertRaises(ValueError):
            verify_snapshot(alias)
        verify_snapshot(alias, allow_mounted_name=True)
        restore_files(alias, Path(self.directory.name) / 'restored')

    @unittest.skipIf(os.name == 'nt', 'POSIX executable permissions')
    def test_plugin_executable_permissions_survive_restore(self):
        plugin = self.sources / 'grafana/plugin-backend'
        plugin.write_bytes(b'plugin fixture')
        plugin.chmod(0o755)
        snapshot = self.snapshot()
        targets = Path(self.directory.name) / 'restored'
        restore_files(snapshot, targets)
        self.assertEqual((targets / 'grafana/plugin-backend').stat().st_mode & 0o777, 0o700)
        self.assertEqual((targets / 'config/.env').stat().st_mode & 0o777, 0o600)

    def test_manifest_path_traversal_is_rejected(self):
        snapshot = self.snapshot()
        manifest_path = snapshot / 'manifest.json'
        manifest = json.loads(manifest_path.read_text())
        manifest['files']['../outside'] = {'size': 0, 'sha256': ''}
        manifest_path.write_text(json.dumps(manifest))
        with self.assertRaises(ValueError):
            verify_snapshot(snapshot)

    def test_native_restore_cannot_point_at_live_database(self):
        for host in ['http://influxdb:8086', 'http://localhost:8086', 'https://restore-influxdb:8086',
                     'http://restore-influxdb:9999']:
            with self.assertRaises(ValueError):
                isolated_host({'INFLUX_URL': host})
        isolated_host({'INFLUX_URL': 'http://restore-influxdb:8086'})

    def test_daily_schedule_survives_restart_and_handles_timezone(self):
        self.now = datetime(2026, 12, 21, 2, 0, tzinfo=ZoneInfo('UTC')).timestamp()
        self.snapshot()  # 03:00 Vienna, first backup.
        state = self.manager.load_state()
        self.assertFalse(self.manager.due(state))
        self.now = datetime(2026, 12, 22, 1, 59, tzinfo=ZoneInfo('UTC')).timestamp()
        self.assertFalse(self.manager.due(state))
        self.now += 60
        self.assertTrue(self.manager.due(state))
        self.snapshot()
        self.assertFalse(self.manager.due(self.manager.load_state()))

    def test_scheduler_retries_failed_backup_after_configured_delay(self):
        self.assertTrue(self.manager.due({'notified': {}}))
        self.assertFalse(self.manager.due({'last_attempt': self.now, 'notified': {}}))
        self.now += 300
        self.assertTrue(self.manager.due({'last_attempt': self.now - 300, 'notified': {}}))

    def test_disk_space_guard_preserves_sources(self):
        usage = type('Usage', (), {'free': 0})()
        with patch('backup.shutil.disk_usage', return_value=usage):
            self.assertFalse(self.manager.tick(force=True, notify=False))
        self.assertTrue((self.sources / 'grafana/grafana.db').exists())
        self.assertEqual(self.sent['Slack'], [])

    def test_lock_prevents_overlapping_manual_and_scheduled_backups(self):
        with backup_lock(self.root):
            with self.assertRaises(BackupBusy):
                with backup_lock(self.root):
                    self.fail('second lock acquired')

    def test_invalid_schedule_or_retention_is_rejected(self):
        for overrides in [{'BACKUP_TIME': '25:00'}, {'BACKUP_KEEP': '0'}, {'BACKUP_KEEP': '-1'}]:
            with self.assertRaises(ValueError):
                BackupManager({**self.env, **overrides}, self.root, self.sources, senders={})


if __name__ == '__main__':
    unittest.main()
