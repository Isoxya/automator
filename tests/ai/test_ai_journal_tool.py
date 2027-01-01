# -*- coding: utf-8 -*-
"""The AI tool that reads the last finished run's execution journal."""

import json
import unittest
from types import SimpleNamespace
from unittest import mock

from isoxya.ai.agent.tools.registry import execute_tool, prepare_tool
from isoxya.runs.registry import RunRegistry


class FakeJournal:
    def __init__(self, data):
        self.data = data

    def view_snapshot(self):
        return dict(self.data)


def window(journal=None, snapshot=None):
    return SimpleNamespace(
        run_journal=journal,
        _journal_view_snapshot=snapshot or {},
    )


def call_tool(host, arguments=None):
    prepared = prepare_tool(host, "run_log", arguments or {})
    result = execute_tool(host, prepared)
    try:
        payload = json.loads(result["content"])
    except json.JSONDecodeError:
        payload = None
    return result, payload


class ExecutionJournalToolTest(unittest.TestCase):
    def failed_journal(self):
        return {
            "run_id": "run-123",
            "project_path": "/projects/demo.isy",
            "action_count": 3,
            "next_index": 2,
            "status": "failed",
            "started_at": 1000.0,
            "updated_at": 1030.0,
            "completed": [
                {"index": 0, "path": "0", "depth": 0, "parent": "",
                 "name": "Open_URL", "attempt": 1},
                {"index": 1, "path": "1.0", "depth": 1, "parent": "1",
                 "name": "Set_Variable", "attempt": 1},
                {"index": 1, "path": "1", "depth": 0, "parent": "",
                 "name": "If_Condition", "attempt": 1, "skipped": True},
            ],
            "failed_index": 2,
            "failed_path": "2",
            "failed_action": {
                "index": 2, "path": "2", "depth": 0, "parent": "",
                "name": "Press_Element", "attempt": 1,
            },
            "error": {
                "code": "runtime_error",
                "message": "The element was not found.",
                "path": "2",
                "retryable": True,
                "details": {"selector": "#submit"},
            },
            "skipped_count": 1,
        }

    def test_failed_run_returns_the_timeline_and_error(self):
        host = window(FakeJournal(self.failed_journal()))
        result, payload = call_tool(host)

        self.assertTrue(result["ok"])
        self.assertEqual(payload["run_id"], "run-123")
        self.assertEqual(payload["status"], "failed")
        self.assertEqual(payload["action_count"], 3)
        self.assertEqual(payload["next_index"], 2)
        self.assertEqual(payload["duration_seconds"], 30.0)
        self.assertEqual(payload["skipped_count"], 1)
        self.assertEqual(payload["total_entries"], 4)
        self.assertEqual(
            [entry["path"] for entry in payload["entries"]],
            ["0", "1", "1.0", "2"])
        self.assertEqual(
            [entry["state"] for entry in payload["entries"]],
            ["completed", "skipped", "completed", "failed"])
        failure = payload["failure"]
        self.assertEqual(failure["path"], "2")
        self.assertEqual(failure["name"], "Press_Element")
        self.assertEqual(
            failure["error"]["message"], "The element was not found.")
        self.assertTrue(failure["error"]["retryable"])
        self.assertEqual(
            failure["error"]["details"]["selector"], "#submit")

    def stateful_journal(self):
        data = self.failed_journal()
        data["completed"][0]["outputs"] = {
            "page_title": "Example",
            "api_key": "***",
        }
        data["completed"][1]["outputs"] = {"n": 1}
        data["completed"][1]["outputs_truncated"] = True
        data["completed"][1]["outputs_total"] = 4
        data["final_variables"] = {
            "captured_at": 1030.0,
            "status": "failed",
            "total": 5,
            "returned": 3,
            "truncated": True,
            "items": {
                "visible": "ok",
                "api_key": "***",
                "nested": {"x": 1},
            },
        }
        data["browser_state"] = {
            "captured_at": 1030.0,
            "available": True,
            "backend": "builtin",
            "window_count": 2,
            "current_window": "tab-1",
            "current_url": "https://example.test/?q=ok",
            "title": "Demo",
            "tabs": [
                {"handle": "tab-1", "url": "https://example.test/?q=ok",
                 "title": "Demo"},
            ],
            "dom_excerpt": "<html>failure excerpt</html>",
            "dom_truncated": True,
        }
        return data

    def test_timeline_includes_action_outputs_and_compact_final_state(self):
        host = window(FakeJournal(self.stateful_journal()))
        result, payload = call_tool(host)

        self.assertTrue(result["ok"])
        entries = {entry["path"]: entry for entry in payload["entries"]}
        self.assertEqual(
            entries["0"]["outputs"],
            {"page_title": "Example", "api_key": "***"})
        self.assertEqual(entries["1.0"]["outputs"], {"n": 1})
        self.assertTrue(entries["1.0"]["outputs_truncated"])
        self.assertEqual(entries["1.0"]["outputs_total"], 4)
        summary = payload["final_state"]
        self.assertEqual(summary["variables"], {
            "recorded": True,
            "total": 5,
            "stored": 3,
            "truncated": True,
        })
        self.assertEqual(summary["browser"]["recorded"], True)
        self.assertEqual(summary["browser"]["available"], True)
        self.assertEqual(summary["browser"]["window_count"], 2)
        self.assertTrue(summary["browser"]["has_dom_excerpt"])
        self.assertNotIn("final_variables", payload)
        self.assertNotIn("browser_state", payload)
        self.assertNotIn("failure excerpt", result["content"])

    def test_final_variables_can_be_paged(self):
        host = window(FakeJournal(self.stateful_journal()))
        result, payload = call_tool(
            host, {"section": "variables", "offset": 0, "limit": 2})

        self.assertTrue(result["ok"])
        self.assertEqual(payload["section"], "variables")
        self.assertEqual(payload["total_variables"], 5)
        self.assertEqual(payload["stored_variables"], 3)
        self.assertEqual(payload["offset"], 0)
        self.assertEqual(payload["returned_variables"], 2)
        self.assertEqual(
            list(payload["variables"]), ["visible", "api_key"])
        self.assertEqual(payload["variables"]["visible"], "ok")
        self.assertTrue(payload["truncated"])
        self.assertTrue(payload["snapshot_truncated"])
        self.assertEqual(payload["next_offset"], 2)
        self.assertIn("captured_at", payload)

        result, payload = call_tool(
            host, {"section": "variables", "offset": 2, "limit": 2})
        self.assertTrue(result["ok"])
        self.assertEqual(payload["returned_variables"], 1)
        self.assertEqual(payload["variables"], {"nested": {"x": 1}})
        self.assertNotIn("next_offset", payload)
        self.assertTrue(payload["truncated"])

    def test_browser_snapshot_can_be_read_separately(self):
        host = window(FakeJournal(self.stateful_journal()))
        result, payload = call_tool(host, {"section": "browser"})

        self.assertTrue(result["ok"])
        self.assertEqual(payload["section"], "browser")
        self.assertEqual(payload["browser"]["window_count"], 2)
        self.assertEqual(
            payload["browser"]["current_url"],
            "https://example.test/?q=ok")
        self.assertEqual(
            payload["browser"]["dom_excerpt"],
            "<html>failure excerpt</html>")
        self.assertTrue(payload["browser"]["dom_truncated"])

    def test_missing_sections_and_unknown_sections_are_explained(self):
        host = window(FakeJournal(self.failed_journal()))
        result, _payload = call_tool(host, {"section": "variables"})
        self.assertFalse(result["ok"])
        self.assertIn("did not record a final variable snapshot",
                      result["content"])
        result, _payload = call_tool(host, {"section": "browser"})
        self.assertFalse(result["ok"])
        self.assertIn("did not record a final browser snapshot",
                      result["content"])
        result, _payload = call_tool(host, {"section": "bogus"})
        self.assertFalse(result["ok"])
        self.assertIn("Unknown run_log section", result["content"])

    def test_restored_document_snapshot_is_used_without_a_live_journal(self):
        data = self.failed_journal()
        host = window(snapshot=data)
        result, payload = call_tool(host)

        self.assertTrue(result["ok"])
        self.assertEqual(payload["status"], "failed")
        self.assertEqual(payload["failure"]["path"], "2")

    def test_a_finished_project_manager_run_exposes_final_snapshots(self):
        data = self.stateful_journal()
        data["updated_at"] = 2000.0
        session = SimpleNamespace(run_journal=FakeJournal(data))
        registry = SimpleNamespace(last_result=lambda path: (
            session if path == "/projects/demo.isy" else None))
        host = SimpleNamespace(
            run_journal=None, _journal_view_snapshot={},
            state_file_path="/projects/demo.isy")
        with mock.patch.object(RunRegistry, "_shared", registry):
            result, payload = call_tool(host, {"section": "variables"})
            self.assertTrue(result["ok"])
            self.assertEqual(payload["status"], "failed")
            self.assertEqual(payload["variables"]["visible"], "ok")
            result, payload = call_tool(host, {"section": "browser"})
            self.assertTrue(result["ok"])
            self.assertEqual(payload["browser"]["window_count"], 2)

    def test_long_journals_can_be_paged(self):
        data = {
            "status": "success",
            "completed": [
                {"index": index, "path": str(index), "depth": 0,
                 "name": f"Action {index}"}
                for index in range(5)
            ],
            "skipped_count": 0,
            "action_count": 5,
            "next_index": 5,
        }
        host = window(FakeJournal(data))
        result, payload = call_tool(host, {"offset": 1, "limit": 2})

        self.assertTrue(result["ok"])
        self.assertEqual(payload["total_entries"], 5)
        self.assertEqual(payload["returned_entries"], 2)
        self.assertEqual(payload["offset"], 1)
        self.assertEqual(payload["next_offset"], 3)
        self.assertTrue(payload["truncated"])
        self.assertEqual(
            [entry["path"] for entry in payload["entries"]], ["1", "2"])

    def test_no_run_and_running_run_are_explained(self):
        result, payload = call_tool(window())
        self.assertFalse(result["ok"])
        self.assertIn("Run the project first", result["content"])

        result, payload = call_tool(
            window(FakeJournal({"status": "running"})))
        self.assertFalse(result["ok"])
        self.assertIn("still running", result["content"])


if __name__ == "__main__":
    unittest.main()
