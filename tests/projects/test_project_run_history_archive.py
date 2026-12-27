# -*- coding: utf-8 -*-
"""The last run journal and report are optional members of a project file."""

import copy
import json
import os
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path

from isoxya.projects import library
from isoxya.projects.core import load_app_state, save_app_state
from isoxya.projects.core.bundle import export_bundle
from isoxya.projects.core.run_archive import (
    RUN_MEMBER, compose_run_history, project_has_run_history,
    read_project_run_history, rewrite_project_run,
)
from isoxya.settings.defaults import DEFAULT_VARIABLES
from isoxya.variables import folder_from_path
from tests.support import DEFAULT_WEBDRIVER_CONFIG

RUN_HISTORY = {
    "journal": {
        "run_id": "run-1",
        "project_path": "/tmp/project.isy",
        "action_count": 2,
        "next_index": 2,
        "status": "success",
        "started_at": 100.0,
        "updated_at": 101.0,
        "completed": [
            {"index": 0, "name": "Open_URL", "status": "completed"},
            {"index": 1, "name": "Assert_Value", "status": "completed"},
        ],
        "failed_index": None,
        "failed_path": "",
        "failed_action": {},
        "error": {},
        "skipped_count": 0,
    },
    "report": {
        "version": 1,
        "run_id": "run-1",
        "project_path": "/tmp/project.isy",
        "project_name": "project",
        "project_hash": "hash-1",
        "status": "success",
        "started_at": 100.0,
        "finished_at": 101.0,
        "duration": 1.0,
        "message": "Done",
        "action_count": 2,
        "completed_count": 2,
        "skipped_count": 0,
        "retry_count": 0,
        "pause_count": 0,
        "actions": [
            {"index": 0, "name": "Open_URL", "status": "success"},
            {"index": 1, "name": "Assert_Value", "status": "success"},
        ],
        "variables": {},
        "final_variables": {},
        "failure": None,
        "artifacts": {},
    },
}


class ProjectRunHistoryArchiveTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = os.path.join(self.directory.name, "project.isy")

    def _save(self, history=RUN_HISTORY, path=None, **kwargs):
        return save_app_state(
            path or self.path, [], {}, DEFAULT_WEBDRIVER_CONFIG,
            run_history=history, **kwargs)

    def _loaded_history(self, path=None):
        return load_app_state(
            path or self.path, DEFAULT_VARIABLES, DEFAULT_WEBDRIVER_CONFIG,
            include_run_history=True)[-1]

    def test_run_history_is_stored_outside_project_json_and_round_trips(self):
        self.assertTrue(self._save())
        with zipfile.ZipFile(self.path) as archive:
            names = archive.namelist()
            project = json.loads(archive.read("project.json"))
            stored = json.loads(archive.read(RUN_MEMBER))
            manifest = json.loads(archive.read("manifest.json"))
        self.assertNotIn("run_history", project)
        self.assertNotIn("journal", project)
        self.assertNotIn("report", project)
        self.assertIn(RUN_MEMBER, names)
        self.assertEqual(stored["version"], 1)
        self.assertEqual(stored["journal"], RUN_HISTORY["journal"])
        self.assertEqual(stored["report"], RUN_HISTORY["report"])
        self.assertTrue(manifest["has_run_history"])
        self.assertTrue(manifest["run_sha256"])
        self.assertTrue(project_has_run_history(self.path))
        self.assertEqual(read_project_run_history(self.path), RUN_HISTORY)
        self.assertEqual(self._loaded_history(), RUN_HISTORY)

    def test_run_history_is_omitted_unless_requested_when_loading(self):
        self.assertTrue(self._save())
        without = load_app_state(
            self.path, DEFAULT_VARIABLES, DEFAULT_WEBDRIVER_CONFIG)
        self.assertEqual(len(without), 5)

    def test_unchanged_run_history_is_not_appended_on_every_save(self):
        self.assertTrue(self._save())
        self.assertTrue(self._save())
        with zipfile.ZipFile(self.path) as archive:
            self.assertEqual(archive.namelist().count(RUN_MEMBER), 1)
            self.assertEqual(archive.namelist().count("project.json"), 2)

        changed = copy.deepcopy(RUN_HISTORY)
        changed["journal"]["status"] = "failed"
        changed["report"]["status"] = "failed"
        self.assertTrue(self._save(changed))
        with zipfile.ZipFile(self.path) as archive:
            self.assertEqual(archive.namelist().count(RUN_MEMBER), 2)
        self.assertEqual(read_project_run_history(self.path), changed)

    def test_plain_save_does_not_read_the_saved_history_member(self):
        from unittest import mock

        self.assertTrue(self._save())
        with mock.patch.object(
                zipfile.ZipFile, "read",
                side_effect=AssertionError("run member was read")):
            self.assertTrue(save_app_state(
                self.path, [], {}, DEFAULT_WEBDRIVER_CONFIG))
        self.assertEqual(read_project_run_history(self.path), RUN_HISTORY)

    def test_rebuild_without_a_manifest_carries_the_saved_history(self):
        self.assertTrue(self._save())
        rebuilt = os.path.join(self.directory.name, "rebuilt.isy")
        with zipfile.ZipFile(self.path) as source, zipfile.ZipFile(
                rebuilt, "w", zipfile.ZIP_DEFLATED) as target:
            for info in source.infolist():
                if info.filename != "manifest.json":
                    target.writestr(info, source.read(info.filename))
        os.replace(rebuilt, self.path)
        self.assertTrue(save_app_state(
            self.path, [], {}, DEFAULT_WEBDRIVER_CONFIG))
        self.assertEqual(read_project_run_history(self.path), RUN_HISTORY)

    def test_plain_save_preserves_history_and_empty_history_removes_it(self):
        self.assertTrue(self._save())
        self.assertTrue(save_app_state(
            self.path, [], {}, DEFAULT_WEBDRIVER_CONFIG))
        self.assertEqual(read_project_run_history(self.path), RUN_HISTORY)

        self.assertTrue(self._save({}))
        self.assertFalse(project_has_run_history(self.path))
        with zipfile.ZipFile(self.path) as archive:
            self.assertNotIn(RUN_MEMBER, archive.namelist())
            manifest = json.loads(archive.read("manifest.json"))
        self.assertFalse(manifest["has_run_history"])
        self.assertEqual(self._loaded_history(), {})

    def test_compaction_keeps_the_latest_run_history(self):
        from isoxya.projects.core import archive as archive_module
        from unittest import mock

        self.assertTrue(self._save())
        changed = copy.deepcopy(RUN_HISTORY)
        changed["journal"]["status"] = "stopped"
        self.assertTrue(self._save(changed))
        with mock.patch.object(archive_module, "COMPACT_MIN_BYTES", 0), \
                mock.patch.object(archive_module, "COMPACT_RATIO", 0.0):
            self.assertTrue(save_app_state(
                self.path, [], {}, DEFAULT_WEBDRIVER_CONFIG,
                run_history=changed))
        with zipfile.ZipFile(self.path) as archive:
            self.assertEqual(archive.namelist().count(RUN_MEMBER), 1)
        self.assertEqual(read_project_run_history(self.path), changed)

    def test_secret_values_are_redacted_before_the_history_is_written(self):
        history = copy.deepcopy(RUN_HISTORY)
        history["journal"]["error"] = {
            "message": "boom", "details": {"api_key": "super-secret"}}
        history["report"]["variables"] = {"api_key": "super-secret"}
        self.assertTrue(self._save(history))
        stored = read_project_run_history(self.path)
        self.assertEqual(
            stored["journal"]["error"]["details"]["api_key"], "***")
        self.assertEqual(stored["report"]["variables"]["api_key"], "***")

    def test_corrupt_or_unknown_history_is_ignored_without_losing_project(self):
        self.assertTrue(self._save())
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            with zipfile.ZipFile(
                    self.path, "a", zipfile.ZIP_DEFLATED) as archive:
                archive.writestr(RUN_MEMBER, "not json")
        self.assertEqual(read_project_run_history(self.path), {})
        loaded = load_app_state(
            self.path, DEFAULT_VARIABLES, DEFAULT_WEBDRIVER_CONFIG,
            include_run_history=True)
        self.assertEqual(loaded[-1], {})
        self.assertIsInstance(loaded[0], list)

        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            with zipfile.ZipFile(
                    self.path, "a", zipfile.ZIP_DEFLATED) as archive:
                archive.writestr(RUN_MEMBER, json.dumps({
                    "version": 999,
                    "journal": RUN_HISTORY["journal"],
                }))
        self.assertEqual(read_project_run_history(self.path), {})

    def test_export_can_include_or_exclude_history_without_touching_chat(self):
        chat = [{"role": "user", "content": "Keep me"}]
        self.assertTrue(self._save(chat=chat))

        included = os.path.join(self.directory.name, "included.isy")
        export_bundle(
            self.path, included, include_chat=True,
            include_run_history=True)
        with zipfile.ZipFile(included) as archive:
            names = archive.namelist()
            manifest = json.loads(archive.read("manifest.json"))
        self.assertIn(RUN_MEMBER, names)
        self.assertIn("chat.json", names)
        self.assertTrue(manifest["has_run_history"])
        self.assertEqual(read_project_run_history(included), RUN_HISTORY)

        excluded = os.path.join(self.directory.name, "excluded.isy")
        export_bundle(
            self.path, excluded, include_chat=True,
            include_run_history=False)
        with zipfile.ZipFile(excluded) as archive:
            names = archive.namelist()
            manifest = json.loads(archive.read("manifest.json"))
        self.assertNotIn(RUN_MEMBER, names)
        self.assertIn("chat.json", names)
        self.assertFalse(manifest["has_run_history"])
        self.assertNotIn("run_sha256", manifest)
        self.assertEqual(read_project_run_history(excluded), {})

    def test_import_can_drop_or_keep_history_while_preserving_assets(self):
        source = Path(self.directory.name) / "data"
        source.mkdir()
        (source / "item.txt").write_text("asset", encoding="utf-8")
        self.assertTrue(save_app_state(
            self.path, [], {"folder": folder_from_path(source)},
            DEFAULT_WEBDRIVER_CONFIG, run_history=RUN_HISTORY))

        dropped = os.path.join(self.directory.name, "dropped.isy")
        library.import_project(
            self.path, dropped, include_run_history=False)
        self.assertFalse(project_has_run_history(dropped))
        loaded = load_app_state(
            dropped, DEFAULT_VARIABLES, DEFAULT_WEBDRIVER_CONFIG)
        self.assertEqual(loaded[1]["folder"]["item.txt"].text(), "asset")

        kept = os.path.join(self.directory.name, "kept.isy")
        library.import_project(self.path, kept, include_run_history=True)
        self.assertEqual(read_project_run_history(kept), RUN_HISTORY)

    def test_composed_history_falls_back_to_baseline_and_skips_scoped(self):
        baseline = {
            "journal": copy.deepcopy(RUN_HISTORY["journal"]),
            "report": copy.deepcopy(RUN_HISTORY["report"]),
        }
        failed_journal = copy.deepcopy(RUN_HISTORY["journal"])
        failed_journal["status"] = "failed"
        failed_report = copy.deepcopy(RUN_HISTORY["report"])
        failed_report["status"] = "failed"

        live = compose_run_history(
            failed_journal, failed_report, baseline=baseline)
        self.assertEqual(live["journal"]["status"], "failed")
        self.assertEqual(live["report"]["status"], "failed")

        self.assertEqual(
            compose_run_history(None, None, baseline=baseline), baseline)
        self.assertEqual(
            compose_run_history(
                failed_journal, failed_report, baseline=baseline,
                scoped=True),
            baseline)

    def test_rewrite_removes_run_history_but_keeps_chat_and_files(self):
        source = Path(self.directory.name) / "data"
        source.mkdir()
        (source / "item.txt").write_text("asset", encoding="utf-8")
        chat = [{"role": "user", "content": "Hello"}]
        self.assertTrue(save_app_state(
            self.path, [], {"folder": folder_from_path(source)},
            DEFAULT_WEBDRIVER_CONFIG, chat=chat, run_history=RUN_HISTORY))

        self.assertTrue(rewrite_project_run(self.path, include_run_history=False))
        self.assertFalse(project_has_run_history(self.path))
        with zipfile.ZipFile(self.path) as archive:
            self.assertIn("chat.json", archive.namelist())
            self.assertIn("manifest.json", archive.namelist())
        loaded = load_app_state(
            self.path, DEFAULT_VARIABLES, DEFAULT_WEBDRIVER_CONFIG)
        self.assertEqual(loaded[4], chat)
        self.assertEqual(loaded[1]["folder"]["item.txt"].text(), "asset")


if __name__ == "__main__":
    unittest.main()
