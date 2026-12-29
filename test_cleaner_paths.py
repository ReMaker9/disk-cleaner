import json
from pathlib import Path
import subprocess
import tempfile
import unittest

import cleaner_paths as paths


class PathTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.config = self.home / "pfade.json"
        self.env = {"XDG_CONFIG_HOME": str(self.home)}

    def find(self, overrides=None):
        return paths.discover({"ID": "ubuntu"}, self.env, self.home, overrides or {})["paths"]

    def test_distributions(self):
        for manager, distros, directory in [
            ("APT", "debian ubuntu linuxmint pop", "/var/cache/apt/archives"),
            ("DNF", "fedora rhel rocky almalinux", "/var/cache/libdnf5"),
            ("pacman", "arch manjaro endeavouros", "/var/cache/pacman/pkg"),
            ("Zypper", "opensuse opensuse-leap opensuse-tumbleweed", "/var/cache/zypp/packages"),
        ]:
            for distro in distros.split():
                with self.subTest(id=distro):
                    name, options = paths.package_defaults({"ID": distro, "ID_LIKE": "arch"})
                    self.assertEqual(name, manager)
                    self.assertIn(directory, options)
        self.assertEqual(paths.package_defaults({"ID_LIKE": "other ubuntu debian"})[0], "APT")
        self.assertEqual(paths.package_defaults({"ID": "unknown"}), (None, []))

    def test_custom_user_dirs(self):
        (self.home / "user-dirs.dirs").write_text('XDG_DOWNLOAD_DIR="$HOME/Meine Downloads"\n')
        (self.home / "Meine Downloads").mkdir()
        self.env.update(XDG_DATA_HOME="/data", XDG_CACHE_HOME="/test/cache", TMPDIR="/extra/tmp")
        discovered = self.find()
        self.assertEqual(discovered["downloads"]["directories"], [
            {"path": str(self.home / "Meine Downloads"), "is_directory": True}])
        self.assertEqual(discovered["firefox"]["directories"][0]["path"], "/test/cache/mozilla/firefox")
        self.assertEqual(discovered["trash"]["directories"][0]["path"], "/data/Trash/files")
        self.assertEqual(discovered["temp"]["directories"][0]["path"], "/extra/tmp")
        self.env["XDG_CACHE_HOME"] = "relative"
        self.assertEqual(self.find()["cache"]["directories"][0]["path"], str(self.home / ".cache"))

    def test_disabled_downloads(self):
        (self.home / "user-dirs.dirs").write_text('XDG_DOWNLOAD_DIR="$HOME/"')
        self.assertEqual(self.find()["downloads"]["directories"], [])

    def test_overrides(self):
        config = {"downloads": "~/Eigene", "temp": ["/tmp", "/mnt/t"], "cache": "/mnt/cache",
                  "firefox": "/mnt/fx", "chrome": None, "packages": ["/pkgs"]}
        self.config.write_text(json.dumps({"version": 1, "paths": config}))
        found = self.find(paths.read_config(self.config))
        self.assertEqual(found["downloads"]["directories"][0]["path"], str(self.home / "Eigene"))
        self.assertEqual([x["path"] for x in found["temp"]["directories"]], ["/tmp", "/mnt/t"])
        self.assertEqual(found["firefox"]["directories"][0]["path"], "/mnt/fx")
        self.assertEqual(found["thumbnails"]["directories"][0]["path"], "/mnt/cache/thumbnails")
        self.assertEqual(found["packages"]["directories"][0]["path"], "/pkgs")
        self.assertEqual(found["chrome"]["directories"], [])
        self.assertEqual(found["trash"], self.find()["trash"])

    def test_bad_paths(self):
        (self.home / "link").symlink_to(self.home)
        for value in ["../bad", "relative", "/", "~/", "~/link", "/mnt/../", "", True, [], [None]]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.find({"downloads": value})

    def test_bad_config(self):
        for raw in ['{', '[]', '{"version": 3, "paths": {}}', '{"version": 1, "paths": []}',
                    '{"version": 1, "paths": {"typo": null}}', '{"version":1,"paths":{},"paths":{}}']:
            self.config.write_text(raw)
            with self.assertRaises(ValueError):
                paths.read_config(self.config)

    def test_cli(self):
        script = Path(__file__).with_name("disk-cleaner")
        result = subprocess.run([script, "paths", "--config", script.with_name("pfade.json"), "--json"],
                                text=True, capture_output=True, check=True, env={"HOME": str(self.home)})
        report = json.loads(result.stdout)
        self.assertEqual(report["paths"]["downloads"]["source"], "JSON")
        self.assertEqual(list(self.home.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
