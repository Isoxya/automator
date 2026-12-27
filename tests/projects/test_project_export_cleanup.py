# -*- coding: utf-8 -*-
"""Export rewrites a clean archive instead of cloning old members."""

import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path

from isoxya.projects.core import load_app_state, save_app_state
from isoxya.projects.core.bundle import (
    BUNDLE_PROFILE, export_bundle,
)
from isoxya.projects.core.chat_archive import CHAT_MEMBER
from isoxya.projects.core.run_archive import (
    RUN_MEMBER, read_project_run_history,
)
from isoxya.settings.defaults import DEFAULT_VARIABLES
from isoxya.variables import folder_from_path
from tests.support import DEFAULT_WEBDRIVER_CONFIG


class ProjectExportCleanupTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.path = str(self.root / "project.isy")

    def _asset(self, name, body):
        folder = self.root / name
        folder.mkdir()
        (folder / "item.txt").write_text(body, encoding="utf-8")
        return folder_from_path(str(folder))

    def test_export_rewrites_duplicates_and_drops_unreferenced_assets(self):
        old_asset = self._asset("old-asset", "old body")
        new_asset = self._asset("new-asset", "new body")
        self.assertTrue(save_app_state(
            self.path, [], {"asset": old_asset}, DEFAULT_WEBDRIVER_CONFIG,
            chat=[{"role": "user", "content": "First"}],
            run_history={"journal": {"status": "stopped"}}))
        self.assertTrue(save_app_state(
            self.path, [], {"asset": new_asset}, DEFAULT_WEBDRIVER_CONFIG,
            chat=[{"role": "user", "content": "Second"}],
            run_history={"journal": {"status": "success"}}))
        with zipfile.ZipFile(self.path) as source:
            source_names = source.namelist()
        self.assertGreater(source_names.count("project.json"), 1)
        self.assertGreater(source_names.count("manifest.json"), 1)
        self.assertGreater(source_names.count(CHAT_MEMBER), 1)
        self.assertGreater(source_names.count(RUN_MEMBER), 1)
        source_blobs = {
            name for name in source_names if name.startswith("files/")}
        self.assertEqual(len(source_blobs), 2)

        destination = str(self.root / "exported.isy")
        export_bundle(self.path, destination)
        with zipfile.ZipFile(destination) as exported:
            names = exported.namelist()
            manifest = json.loads(exported.read("manifest.json"))
            chat = json.loads(exported.read(CHAT_MEMBER))
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(names.count("project.json"), 1)
        self.assertEqual(names.count("manifest.json"), 1)
        self.assertEqual(names.count(CHAT_MEMBER), 1)
        self.assertEqual(names.count(RUN_MEMBER), 1)
        blobs = [name for name in names if name.startswith("files/")]
        self.assertEqual(len(blobs), 1)
        self.assertEqual(len(manifest["files"]), 1)
        self.assertEqual(
            manifest["files"][0]["blob"], blobs[0].split("/", 1)[1])
        self.assertEqual(chat, [{"role": "user", "content": "Second"}])
        self.assertTrue(manifest["has_chat"])
        self.assertTrue(manifest["has_run_history"])
        self.assertTrue(manifest["chat_sha256"])
        self.assertTrue(manifest["run_sha256"])
        self.assertEqual(
            read_project_run_history(destination),
            {"journal": {"status": "success"}})
        loaded = load_app_state(
            destination, DEFAULT_VARIABLES, DEFAULT_WEBDRIVER_CONFIG)
        self.assertEqual(loaded[1]["asset"]["item.txt"].text(), "new body")

    def test_export_can_drop_every_optional_or_foreign_member(self):
        self.assertTrue(save_app_state(
            self.path, [], self._asset("asset", "body"),
            DEFAULT_WEBDRIVER_CONFIG,
            chat=[{"role": "user", "content": "Private"}],
            browser_session={"tabs": ["https://example.com"], "selected": 0},
            run_history={"journal": {"status": "success"}}))
        with zipfile.ZipFile(self.path) as source:
            saved_files = json.loads(
                source.read("manifest.json"))["files"]
        with zipfile.ZipFile(
                self.path, "a", zipfile.ZIP_DEFLATED) as source:
            source.writestr("notes.txt", "stale")
            source.writestr(f"{BUNDLE_PROFILE}Old.isoxya.wsp", "stale")
            source.writestr("files/" + "0" * 64, b"unreferenced")

        destination = str(self.root / "clean.isy")
        export_bundle(
            self.path, destination, include_chat=False,
            include_browser_session=False, include_run_history=False)
        with zipfile.ZipFile(destination) as exported:
            names = exported.namelist()
            project = json.loads(exported.read("project.json"))
            manifest = json.loads(exported.read("manifest.json"))
        live_names = {
            f"files/{item['blob']}" for item in saved_files}
        self.assertEqual(set(names), {
            "project.json", "manifest.json"} | live_names)
        self.assertNotIn("files/" + "0" * 64, names)
        self.assertNotIn("notes.txt", names)
        self.assertFalse(any(name.startswith(BUNDLE_PROFILE)
                             for name in names))
        self.assertNotIn("chat", project)
        self.assertNotIn("browser_session", project)
        self.assertFalse(manifest["has_chat"])
        self.assertFalse(manifest["has_browser_session"])
        self.assertFalse(manifest["has_run_history"])
        self.assertNotIn("chat_sha256", manifest)
        self.assertNotIn("run_sha256", manifest)
        self.assertEqual(manifest["files"], saved_files)


if __name__ == "__main__":
    unittest.main()
