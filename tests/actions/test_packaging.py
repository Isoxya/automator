# -*- coding: utf-8 -*-
"""The installed app is built from a fixed list of packages."""

import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROJECT_MIME_TYPE = "application/x-isoxya-project"
MIME_INFO_NS = "http://www.freedesktop.org/standards/shared-mime-info"


class PackagingTest(unittest.TestCase):
    def test_every_top_level_package_is_installed(self):
        meson = (ROOT / "meson.build").read_text(encoding="utf-8")
        listed = set(re.findall(
            r"'(\w+)'",
            re.search(r"package_dirs = \[(.*?)\]", meson, re.S).group(1)))
        on_disk = {
            path.parent.name
            for path in (ROOT / "isoxya").glob("*/__init__.py")}
        self.assertEqual(
            on_disk - listed, set(),
            "add these packages to package_dirs in meson.build")

    def test_desktop_entries_open_project_files(self):
        for relative in (
            "assets/build-assets/io.github.isoxya.automator.desktop",
            "tools/assets/isoxya.desktop",
        ):
            with self.subTest(path=relative):
                desktop = (ROOT / relative).read_text(encoding="utf-8")
                self.assertIn("Exec=isoxya %f", desktop)
                self.assertIn(
                    f"MimeType={PROJECT_MIME_TYPE};", desktop)

    def test_project_mime_type_is_installed_for_isy_files(self):
        mime_path = (
            ROOT / "assets" / "build-assets" /
            "io.github.isoxya.automator.mime.xml")
        root = ET.parse(mime_path).getroot()
        mime_type = root.find(f"{{{MIME_INFO_NS}}}mime-type")
        self.assertIsNotNone(mime_type)
        self.assertEqual(mime_type.get("type"), PROJECT_MIME_TYPE)
        globs = mime_type.findall(f"{{{MIME_INFO_NS}}}glob")
        self.assertEqual([glob.get("pattern") for glob in globs], ["*.isy"])
        # The project archive starts with the ZIP magic, so this extension
        # rule must outrank the generic ZIP detector.
        self.assertGreaterEqual(int(globs[0].get("weight", "50")), 80)
        meson = (ROOT / "meson.build").read_text(encoding="utf-8")
        self.assertIn("io.github.isoxya.automator.mime.xml", meson)
        self.assertIn("'mime', 'packages'", meson)

    def test_windows_build_stages_assets_beside_the_package(self):
        script = (ROOT / "tools" / "build-windows.ps1").read_text(
            encoding="utf-8")
        self.assertIn(
            "Copy-Item -LiteralPath (Join-Path $Source 'assets') `\n"
            "        -Destination (Join-Path $App 'assets') -Recurse -Force",
            script)
        self.assertTrue(
            (ROOT / "assets" / "browser" / "frame_script.js").is_file())


if __name__ == "__main__":
    unittest.main()
