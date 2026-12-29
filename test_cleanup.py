import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch

from cleaner_paths import report_for, KEYS
import engine
import settings

HERE = Path(__file__).parent.resolve()
QUIET = (set(), set())


class CleanupTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.overrides = {key: str(self.root / key) for key in KEYS}
        self.config = self.root / "paths.json"
        self.config.write_text(json.dumps(dict(version=1, paths=self.overrides)))
        self.s = settings.DEFAULTS.copy()

    def file(self, name, days=25):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("test")
        ts = time.time() - days * engine.DAY
        os.utime(path, (ts, ts))
        return path

    def scan(self, activity=QUIET):
        return engine.scan(report_for(self.overrides), self.s, activity=activity)

    def cli(self, *args, answer=""):
        return subprocess.run([HERE / "disk-cleaner", *args], input=answer, text=True,
                              capture_output=True, env={"HOME": str(self.root), "PATH": "/usr/bin:/bin"})

    def test_selective_age_and_identity(self):
        old = self.file("downloads/a.zip")
        self.file("downloads/recent", 10)
        self.file("downloads/.secret")
        self.file("downloads/pic.part")
        self.file("downloads/subdir/important")
        self.file("temp/old.tmp")
        self.file("temp/old.txt")
        self.file("cache/unknown/data")
        self.file("cache/pip/http-v2/a")
        self.file("thumbnails/large/abc.png", 9)
        self.file("thumbnails/large/xyz.png", 4)
        self.file("trash/file", 1)
        plan = self.scan()
        self.assertEqual(plan.sizes, dict(downloads=4, temp=4, cache=4, thumbnails=4, trash=4))
        old.write_text("changed")
        self.assertEqual(engine.execute(plan.selected(["downloads", "temp"]), 7), (1, 4, 1))
        self.assertEqual(old.read_text(), "changed")
        self.assertTrue((self.root / "trash/file").exists())
        self.s.update(cache_days=14, downloads_days=7)
        self.assertEqual(self.scan().sizes, dict(downloads=4, cache=4, trash=4))

    def test_browser_and_open_file(self):
        for file in ("firefox/abc/cache2/entries/cache", "chrome/Default/Cache/Cache_Data/data",
                     "firefox/abc/cookies.sqlite", "chrome/Default/Login Data", "chrome/Default/History"):
            self.file(file)
        self.assertEqual(self.scan().sizes, {"firefox": 4, "chrome": 4})
        plan = self.scan(({"firefox"}, set()))
        self.assertEqual(plan.sizes, {"chrome": 4})
        with plan.items[0].path.open():
            self.assertEqual(engine.execute(plan.items, 7), (0, 0, 1))

    def test_no_links_and_no_directory_swap(self):
        target = self.file("elsewhere/original")
        folder = self.root / "trash"
        folder.mkdir()
        (folder / "link").symlink_to(target)
        (folder / "linked-dir").symlink_to(target.parent)
        (folder / "hardlink").hardlink_to(target)
        self.assertFalse(self.scan().items)
        old = self.file("trash/dir/old")
        plan = self.scan()
        old.parent.rename(folder / "moved")
        old.parent.symlink_to(folder / "moved")
        self.assertEqual(engine.execute(plan.items, 7), (0, 0, 1))
        self.assertTrue(old.exists())

    def test_cli_preview_decline_accept(self):
        sample = self.file("downloads/remove.zip")
        params = ["clean", "--config", str(self.config), "--only", "downloads"]
        preview = self.cli(*params, "--dry-run")
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertIn("remove.zip", preview.stdout)
        self.assertTrue(sample.exists())
        self.assertIn("Abgebrochen", self.cli(*params, answer="nein\n").stdout)
        self.assertTrue(sample.exists())
        result = self.cli(*params, answer="JA\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(sample.exists())

    def test_authorization_and_cancel(self):
        local = self.file("temp/job.tmp")
        package = engine.Item("packages", Path("/var/cache/apt/archives/test.deb"),
                              (1, 2, 4, 0, 0, 0), True)
        items = self.scan().items + [package]
        with patch("engine.subprocess.run") as request, patch.object(Path, "is_file", return_value=True):
            request.return_value.returncode = 126
            with self.assertRaises(ValueError):
                engine.execute(items, 7)
            self.assertTrue(local.exists())
            self.assertEqual(request.call_args.args[0], ["/usr/bin/pkexec", engine.HELPER, "7"])
            request.reset_mock()
            self.assertEqual(engine.execute(items, 7, unattended=True), (1, 4, 1))
            request.assert_not_called()

    def test_privileged_paths_and_age(self):
        good = "/var/cache/apt/archives/example.deb"
        with patch("engine.os.getuid", return_value=0), patch("engine.remove_checked") as remove:
            for bad in ("/tmp/file.deb", "/var/cache/apt/archives/partial/a.deb",
                        "/var/cache/apt/archives/lock", "/var/cache/apt/archives/../archives/file.deb"):
                with self.assertRaises(ValueError):
                    engine.system_cleanup([["packages", bad, [0]*6]], 7)
            with self.assertRaises(ValueError):
                engine.system_cleanup([], 1)
            engine.system_cleanup([["packages", good, [1, 2, 4, time.time_ns(), 0, 0]]], 7)
            remove.assert_not_called()

    def test_timer(self):
        for mode in settings.MODES:
            for day in (1, 29, 30, 31):
                s = dict(self.s, mode=mode, monthday=day)
                for spec in settings.calendar(s):
                    subprocess.run(["systemd-analyze", "calendar", spec], check=True,
                                   capture_output=True)
        with patch.object(settings, "FILE", self.root / "config"), patch.object(
                settings, "UNITS", self.root / "units"), patch.object(settings, "control") as ctl:
            settings.save(dict(self.s, paths=self.overrides, enabled=True))
            self.assertTrue(settings.load()["enabled"])
            ctl.assert_called_with("restart", settings.TIMER)
            settings.save(self.s.copy())
            ctl.assert_called_with("disable", "--now", settings.TIMER)

    def test_timer_failure_disables_cleanup(self):
        with patch.object(settings, "FILE", self.root / "config"), patch.object(
                settings, "UNITS", self.root / "units"), patch.object(
                settings, "control", side_effect=ValueError("offline")):
            with self.assertRaises(ValueError):
                settings.save(dict(self.s, paths=self.overrides, enabled=True))
            self.assertFalse(settings.load()["enabled"])

    def test_trash_metadata(self):
        old = self.file("Trash/files/example")
        metadata = self.file("Trash/info/example.trashinfo")
        self.overrides["trash"] = str(old.parent)
        self.assertEqual(engine.execute(self.scan().items, 7), (1, 4, 0))
        self.assertFalse(old.exists())
        self.assertFalse(metadata.exists())

    def test_scheduled_path_change(self):
        path = self.file("downloads/file")
        state = self.root / ".config/disk-cleaner/settings.json"
        state.parent.mkdir(parents=True)
        s = dict(self.s, enabled=True, selected=["downloads"], paths=self.overrides)
        state.write_text(json.dumps(s))
        self.assertNotEqual(self.cli("scheduled").returncode, 0)
        self.assertTrue(path.exists())
        s["pinned"] = settings.targets(report_for(s["paths"]), s["selected"])
        state.write_text(json.dumps(s))
        result = self.cli("scheduled")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
