"""Flatpak path and permission checks, plus an opt-in installed-bundle test."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch

import cleaner_paths as paths
import engine
import settings

ROOT = Path(__file__).parent.resolve()
BUNDLE = os.environ.get("TEST_FLATPAK_BUNDLE")


class FlatpakTests(unittest.TestCase):
    def test_mounts(self):
        manifest = json.loads((ROOT / (paths.APP_ID + ".json")).read_text())
        expected = {"xdg-download", "xdg-data/Trash", "xdg-cache/thumbnails",
                    "~/snap/firefox/common/.cache/mozilla/firefox",
                    "~/snap/chromium/common/.cache/chromium"}
        expected.update("xdg-cache/" + folder for folder in engine.APP_DIRS)
        for folder, app in paths.BROWSERS.values():
            expected.add("xdg-cache/" + folder)
            expected.add(f"~/.var/app/{app}/cache/{folder}")
        self.assertEqual(set(manifest["finish-args"]), {
            "--share=ipc", "--socket=wayland", "--socket=fallback-x11",
            *("--filesystem=" + folder for folder in expected)})

    def test_host_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            config = home / "config"
            config.mkdir()
            (config / "user-dirs.dirs").write_text('XDG_DOWNLOAD_DIR="$HOME/Transfer"')
            release = home / "os-release"
            release.write_text('ID=linuxmint\nPRETTY_NAME="Linux Mint 27"\nID_LIKE="ubuntu debian"\n')
            env = dict(XDG_CONFIG_HOME=str(config), XDG_CACHE_HOME="/private/cache",
                       HOST_XDG_CACHE_HOME=str(home / "cache"), HOST_XDG_DATA_HOME=str(home / "data"))
            report = paths.discover(paths.host_release(release), env, home, {}, flatpak=True)
            self.assertEqual(report["distribution"], "Linux Mint 27")
            self.assertFalse(paths.NATIVE_ONLY.intersection(report["paths"]))
            for key, rel in [("trash", "data/Trash/files"), ("downloads", "Transfer"),
                             ("firefox", "cache/mozilla/firefox")]:
                self.assertEqual(report["paths"][key]["directories"][0]["path"], str(home / rel))
            with self.assertRaises(ValueError):
                paths.discover({}, env, home, {"packages": "/test"}, flatpak=True)

    def test_no_background_or_privileged_cleanup(self):
        with patch.object(settings, "FLATPAK", True), patch.object(engine, "FLATPAK", True):
            with self.assertRaises(ValueError):
                settings.validate(dict(settings.DEFAULTS, enabled=True))
            with self.assertRaises(ValueError):
                engine.execute([], 7, unattended=True)
            with self.assertRaises(ValueError):
                engine.execute([engine.Item("packages", Path("/unused"), (), True)], 7)

    @unittest.skipUnless(BUNDLE, "Set TEST_FLATPAK_BUNDLE to an absolute .flatpak path")
    def test_installed_bundle(self):
        with tempfile.TemporaryDirectory(dir="/tmp") as work:
            home = Path(work) / "home"
            env = dict(os.environ, LANGUAGE="de", HOME=str(home), FLATPAK_USER_DIR=work + "/installation",
                       XDG_CONFIG_HOME=str(home / ".config"), XDG_CACHE_HOME=str(home / ".cache"),
                       XDG_DATA_HOME=str(home / ".local/share"))
            (home / ".config").mkdir(parents=True)
            (home / ".config/user-dirs.dirs").write_text('XDG_DOWNLOAD_DIR="$HOME/Transfer"\n')
            def file(name, days=30):
                path = home / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("test")
                old = time.time() - days * 86400
                os.utime(path, (old, old))
                return path
            old = [file("Transfer/old.zip"), file(".cache/thumbnails/large/thumb.png"),
                   file(".cache/pip/http-v2/a"), file(".local/share/Trash/files/test"),
                   file(".local/share/Trash/info/test.trashinfo")]
            for key, (folder, app) in paths.BROWSERS.items():
                suffix = "p/cache2/entries/data" if key == "firefox" else "Default/Cache/Cache_Data/data"
                for base in [".cache", f".var/app/{app}/cache"] + (
                        [f"snap/{key}/common/.cache"] if key in ("firefox", "chromium") else []):
                    old.append(file(f"{base}/{folder}/{suffix}"))
            keep = [file("Transfer/recent.zip", 10), file("Transfer/partial.part"),
                    file("Transfer/sub/file"), file(".cache/mozilla/firefox/p/cookies.sqlite"),
                    file(".cache/google-chrome/Default/Cache/Cache_Data/new", 1),
                    file(".cache/unrelated/other"), file("Private/secret")]
            subprocess.run(["flatpak", "--user", "install", "--no-deps", "--noninteractive",
                            "-y", str(Path(BUNDLE).resolve())], env=env, check=True)

            def run(*args, answer="", check=True, language="de"):
                return subprocess.run(["flatpak", "run", "--user", "--env=LANGUAGE=" + language, paths.APP_ID, *args],
                                      input=answer, text=True, capture_output=True, check=check, env=env)

            report = json.loads(run("paths", "--json").stdout)
            self.assertEqual(report, json.loads(run("paths", "--json", language="en").stdout))
            self.assertIn("Preview only", run("clean", "--help", language="en").stdout)
            self.assertEqual(set(report["paths"]), paths.KEYS - paths.NATIVE_ONLY)
            for entry in report["paths"].values():
                for directory in entry["directories"]:
                    self.assertTrue(Path(directory["path"]).is_relative_to(home))
            self.assertNotEqual(run("scheduled", check=False).returncode, 0)
            self.assertNotEqual(run("clean", "--only", "packages", check=False).returncode, 0)
            override = file("Transfer/custom.json", 0)
            override.write_text('{"version":1,"paths":{"downloads":"~/Private"}}')
            hidden = json.loads(run("paths", "--config", str(override), "--json").stdout)
            self.assertFalse(hidden["paths"]["downloads"]["directories"][0]["is_directory"])
            args = ["clean", "--only", *sorted(report["paths"])]
            preview = run(*args, "--dry-run").stdout
            for path in old:
                if path.suffix != ".trashinfo":
                    self.assertIn(str(path), preview)
            self.assertIn("Canceled", run(*args, answer="JA\n", language="en").stdout)
            self.assertIn("Abgebrochen", run(*args, answer="YES\n").stdout)
            self.assertTrue(all(path.exists() for path in old))
            one = file("Transfer/english.txt")
            en = run("clean", "--only", "downloads", answer="YES\n", language="en")
            self.assertIn("Type YES", en.stdout)
            self.assertIn("Deleted 2", en.stdout)
            self.assertFalse(one.exists())
            self.assertFalse(old[0].exists())
            old[0] = file("Transfer/old.zip")
            self.assertIn("Abgebrochen", run(*args, answer="nein\n").stdout)
            self.assertTrue(all(path.exists() for path in old))
            result = run(*args, answer="JA\n")
            self.assertIn("Flatpak", result.stderr)
            for path in old:
                self.assertFalse(path.exists(), str(path))
            for path in keep + [override]:
                self.assertTrue(path.exists(), str(path))
