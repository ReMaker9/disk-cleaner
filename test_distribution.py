import gettext
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest
from urllib.parse import urlparse
import xml.etree.ElementTree as ET

ROOT = Path(__file__).parent.resolve()
APP = "io.github.remaker9.DiskCleaner"


class DistributionTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("msgfmt") and shutil.which("msgcmp"), "GNU gettext required")
    def test_catalogue(self):
        subprocess.run(["msgcmp", ROOT / "po/en.po", ROOT / "po/disk-cleaner.pot"], check=True)
        with tempfile.TemporaryDirectory() as temp:
            mo = Path(temp) / "disk-cleaner.mo"
            subprocess.run(["msgfmt", "--check", "-o", mo, ROOT / "po/en.po"], check=True)
            with mo.open("rb") as f:
                catalogue = gettext.GNUTranslations(f)
            self.assertEqual(catalogue.gettext("Datenträgerbereinigung"), "Disk Cleaner")
            for n, expected in [(1, "1 file"), (2, "2 files")]:
                result = catalogue.ngettext("{count} Datei", "{count} Dateien", n)
                self.assertEqual(result.format(count=n), expected)

    def test_appstream_images(self):
        xml = ET.parse(ROOT / "packaging" / (APP + ".metainfo.xml"))
        shots = xml.findall("screenshots/screenshot")
        self.assertEqual(shots[0].get("type"), "default")
        self.assertEqual(sum(s.get("type") == "default" for s in shots), 1)
        self.assertEqual(len(shots), 4)
        for shot in shots:
            self.assertTrue(shot.findtext("caption"))
            images = shot.findall("image")
            self.assertEqual([x.get("{http://www.w3.org/XML/1998/namespace}lang") for x in images], [None, "de"])
            for image in images:
                parsed = urlparse(image.text)
                self.assertEqual(parsed.hostname, "raw.githubusercontent.com")
                self.assertRegex(parsed.path, r"^/ReMaker9/disk-cleaner/[a-f0-9]{40}/docs/screenshots/[a-z-]+\.png$")
                data = (ROOT / "docs/screenshots" / Path(parsed.path).name).read_bytes()
                self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
                width, height = struct.unpack(">II", data[16:24])
                self.assertEqual((width, height), (int(image.get("width")), int(image.get("height"))))
                self.assertLessEqual(width, 1000)
                self.assertLessEqual(height, 700)
                self.assertEqual(data[25], 6)  # RGBA, including window shadow.
