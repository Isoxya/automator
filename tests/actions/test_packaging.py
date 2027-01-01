# -*- coding: utf-8 -*-
"""The installed app is built from a fixed list of packages."""

import re
import shutil
import subprocess
import tempfile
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
            "assets/build-assets/io.github.isoxya.automator.desktop.in",
            "tools/assets/isoxya.desktop.in",
        ):
            with self.subTest(path=relative):
                desktop = (ROOT / relative).read_text(encoding="utf-8")
                self.assertIn("Exec=isoxya %f", desktop)
                self.assertIn(
                    f"MimeType={PROJECT_MIME_TYPE};", desktop)

    def test_gettext_catalogs_and_build_are_configured(self):
        linguas = [
            line.strip()
            for line in (ROOT / "po" / "LINGUAS").read_text(
                encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]
        self.assertEqual(linguas, ["ar", "fr"])
        ar = (ROOT / "po" / "ar.po").read_text(encoding="utf-8")
        fr = (ROOT / "po" / "fr.po").read_text(encoding="utf-8")
        self.assertIn('"Language: ar\\n"', ar)
        self.assertIn('"Language: fr\\n"', fr)
        self.assertIn('"Plural-Forms: nplurals=6;', ar)
        self.assertIn('"Plural-Forms: nplurals=2;', fr)
        self.assertIn('"Content-Type: text/plain; charset=UTF-8\\n"', ar)
        self.assertIn('"Content-Type: text/plain; charset=UTF-8\\n"', fr)

        entries = [
            line.strip()
            for line in (ROOT / "po" / "POTFILES.in").read_text(
                encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]
        self.assertTrue(entries)
        for relative in entries:
            self.assertTrue((ROOT / relative).is_file(), relative)

        po_meson = (ROOT / "po" / "meson.build").read_text(encoding="utf-8")
        self.assertIn("i18n.gettext", po_meson)
        self.assertIn("'io.github.isoxya.automator'", po_meson)
        meson = (ROOT / "meson.build").read_text(encoding="utf-8")
        self.assertIn("i18n.merge_file", meson)
        self.assertIn("io.github.isoxya.automator.desktop.in", meson)
        self.assertIn("subdir('po')", meson)

    def test_wrapped_ui_strings_reach_both_catalogs(self):
        entries = {
            line.strip()
            for line in (ROOT / "po" / "POTFILES.in").read_text(
                encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        }
        for relative in (
            "isoxya/main.py",
            "isoxya/projects/importing.py",
            "isoxya/ui/projects/export_dialog.py",
            "isoxya/ui/projects/manager.py",
            "isoxya/ui/shell/history.py",
            "isoxya/ui/shell/library_panel.py",
            "isoxya/ui/shell/local_subflows.py",
            "isoxya/ui/shell/lock.py",
            "isoxya/ui/shell/report.py",
            "isoxya/ui/shell/session.py",
        ):
            with self.subTest(source=relative):
                self.assertIn(relative, entries)
        for language in ("ar", "fr"):
            catalog = (ROOT / "po" / f"{language}.po").read_text(
                encoding="utf-8")
            for msgid in (
                "Import Failed",
                "Project Is Open",
                "Extract to Subflow",
                "No run report is available yet.",
                "Run Report",
                "Could Not Save Project",
                "Copied status to clipboard",
            ):
                with self.subTest(language=language, msgid=msgid):
                    self.assertIn(f'\nmsgid "{msgid}"\n', catalog)
            plurals = sum(
                1 for line in catalog.splitlines()
                if line.startswith("msgid_plural "))
            self.assertGreaterEqual(plurals, 5, language)

    def test_committed_catalogs_pass_msgfmt_check(self):
        msgfmt = shutil.which("msgfmt")
        if not msgfmt:
            self.skipTest("msgfmt is not installed")
        with tempfile.TemporaryDirectory() as tmp:
            for language in ("ar", "fr"):
                with self.subTest(language=language):
                    result = subprocess.run(
                        [
                            msgfmt, "--check",
                            "-o", str(Path(tmp) / f"{language}.mo"),
                            str(ROOT / "po" / f"{language}.po"),
                        ],
                        capture_output=True, text=True, timeout=30)
                    self.assertEqual(
                        result.returncode, 0,
                        result.stdout + result.stderr)
            for template in (
                "assets/build-assets/io.github.isoxya.automator.desktop.in",
                "tools/assets/isoxya.desktop.in",
            ):
                with self.subTest(template=template):
                    output = Path(tmp) / (Path(template).name + ".desktop")
                    result = subprocess.run(
                        [
                            msgfmt, "--desktop",
                            f"--template={ROOT / template}",
                            "-d", str(ROOT / "po"),
                            "-o", str(output),
                        ],
                        capture_output=True, text=True, timeout=30)
                    self.assertEqual(
                        result.returncode, 0,
                        result.stdout + result.stderr)
                    merged = output.read_text(encoding="utf-8")
                    self.assertIn("Name=Isoxya", merged)
                    self.assertIn("Exec=isoxya %f", merged)

    def test_localization_launchers_and_packaging_are_wired(self):
        launcher = (ROOT / "assets" / "build-assets" / "isoxya.in").read_text(
            encoding="utf-8")
        self.assertIn("ISOXYA_LOCALEDIR", launcher)
        self.assertIn("@DATADIR@/locale", launcher)
        apprun = (ROOT / "tools" / "assets" / "AppRun").read_text(
            encoding="utf-8")
        self.assertIn("ISOXYA_LOCALEDIR", apprun)
        self.assertIn("usr/share/locale", apprun)
        windows_launcher = (
            ROOT / "tools" / "assets" / "isoxya.pyw").read_text(
                encoding="utf-8")
        self.assertIn("ISOXYA_LOCALEDIR", windows_launcher)
        windows_script = (
            ROOT / "tools" / "build-windows.ps1").read_text(
                encoding="utf-8")
        self.assertIn("msgfmt.exe", windows_script)
        self.assertIn("Compiling translations", windows_script)
        self.assertIn('locale\\$language\\LC_MESSAGES', windows_script)
        release_script = (
            ROOT / "tools" / "build-release.sh").read_text(
                encoding="utf-8")
        self.assertIn("msgfmt --desktop", release_script)
        self.assertIn("isoxya.desktop.in", release_script)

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
