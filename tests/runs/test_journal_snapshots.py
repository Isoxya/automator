# -*- coding: utf-8 -*-
"""Redacted, bounded action outputs and final snapshots for the run journal."""

import json
import queue
import unittest

from isoxya.actions.registry import action, new_action
from isoxya.actions.runtime.execution.journal import RunJournal
from isoxya.actions.runtime.execution.snapshots import (
    action_outputs, bounded_variables, browser_state_snapshot,
    record_final_snapshot,
)
from isoxya.actions.runtime.interpreter import execute_actions
from isoxya.actions.spec import ActionSpec
from isoxya.secrets import (
    REDACTED, SecretStr, forget_secret, remember_secret,
)
from isoxya.variables import FileValue
from isoxya.variables.file_value import FILE_DESCRIPTOR_KEY


def _emit_outputs(ctx):
    ctx.runtime_vars["api_response"] = {"status": 200, "ok": True}
    ctx.runtime_vars["password"] = "super-secret-password"
    ctx.runtime_vars["token"] = SecretStr("resolved-token-value")
    ctx.runtime_vars["large_text"] = "x" * 5000
    ctx.runtime_vars["items"] = list(range(80))
    ctx.runtime_vars["file"] = FileValue.from_text("notes.txt", "private " * 100)
    ctx.notify()


action(ActionSpec("Test_JournalOutputsAction", "Test", "Test helper.", ()),
       run=_emit_outputs)


class FakeWindow:
    def __init__(self):
        self.webdriver_config = {}
        self.default_webdriver_config = {"max_loop_iterations": 10000}
        self.ui_queue = queue.Queue()
        self.active_driver = None
        self.active_process = None
        self.stop_requested = False
        self.subflows = []

    def check_pause_and_stop(self):
        return self.stop_requested


def make(name, **settings):
    item = new_action(name)
    item.update(settings)
    return item


class FakeDriver:
    IS_BUILTIN = True

    def __init__(self):
        self.tabs = [
            {
                "handle": f"tab-{index}",
                "url": (
                    "https://example.test/page?api_key=URL-SECRET"
                    f"&q=visible-{index}"),
                "title": f"Page {index} known-token-value-1234",
            }
            for index in range(25)
        ]

    def snapshot_state(self):
        return {
            "available": True,
            "backend": "builtin",
            "window_count": len(self.tabs),
            "current_window": "tab-0",
            "current_url": (
                "https://user:pass@example.test/private?token=URL-SECRET"
                "&q=visible#frag"),
            "title": "Demo known-token-value-1234",
            "tabs": list(self.tabs),
            "frame_path": [0, "frame-1"],
        }

    @property
    def page_source(self):
        return (
            "<html><body><h1>Demo</h1>"
            "<p>known-token-value-1234</p>"
            + ("<div>content</div>" * 1500)
            + "</body></html>"
        )


class ActionOutputTest(unittest.TestCase):
    def tearDown(self):
        forget_secret("known-token-value-1234")

    def test_outputs_are_added_and_changed_variables_only_and_bounded(self):
        secret = SecretStr("resolved-value")
        before = {
            "unchanged": 1,
            "removed": "old",
            "changed": "before",
        }
        after = {
            "unchanged": 1,
            "changed": "after",
            "api_response": {"ok": True},
            "password": "plain-password",
            "token": secret,
            "large": "x" * 5000,
            "items": list(range(80)),
        }
        outputs, total = action_outputs(before, after)
        self.assertEqual(total, 6)
        self.assertNotIn("unchanged", outputs)
        self.assertNotIn("removed", outputs)
        self.assertEqual(outputs["changed"], "after")
        self.assertEqual(outputs["api_response"], {"ok": True})
        self.assertEqual(outputs["password"], REDACTED)
        self.assertEqual(outputs["token"], REDACTED)
        self.assertLess(len(outputs["large"]), 500)
        self.assertIn("truncated", outputs["large"])
        self.assertLessEqual(len(outputs["items"]), 11)
        self.assertIn("more items", outputs["items"][-1])
        self.assertLess(len(json.dumps(outputs)), 4500)

    def test_at_most_twenty_changed_variables_are_kept_with_a_total(self):
        before = {f"v{index}": 0 for index in range(30)}
        after = {f"v{index}": 1 for index in range(30)}
        outputs, total = action_outputs(before, after)
        self.assertEqual(total, 30)
        self.assertEqual(len(outputs), 20)

    def test_interpreter_records_outputs_for_nested_and_top_level_actions(self):
        journal = RunJournal("", "hash-1", "run-1", 2, durable=False)
        journal.start({"keep": 1, "changed": "old"})
        actions = [
            make("Action_Group", children=[
                make("Test_JournalOutputsAction"),
            ]),
            make("Set_Variable", assignment="changed = new"),
        ]
        execute_actions(FakeWindow(), actions, journal.variables, None,
                        journal=journal)

        data = journal.view_snapshot()
        by_path = {entry["path"]: entry for entry in data["completed"]}
        nested = by_path["0.0"]
        outputs = nested["outputs"]
        self.assertEqual(outputs["api_response"], {"status": 200, "ok": True})
        self.assertEqual(outputs["password"], REDACTED)
        self.assertEqual(outputs["token"], REDACTED)
        self.assertIn("name", outputs["file"][FILE_DESCRIPTOR_KEY])
        self.assertNotIn("private private", json.dumps(outputs))
        self.assertLess(len(outputs["large_text"]), 500)
        self.assertLessEqual(len(outputs["items"]), 11)
        self.assertNotIn("keep", outputs)
        self.assertNotIn("changed", outputs)

        top = by_path["1"]
        self.assertEqual(top["outputs"]["changed"], "new")
        self.assertEqual(journal.variables["changed"], "new")


class FinalSnapshotTest(unittest.TestCase):
    def setUp(self):
        remember_secret("known-token-value-1234")

    def tearDown(self):
        forget_secret("known-token-value-1234")

    def test_variables_are_redacted_and_bounded(self):
        variables = {
            "public": "visible",
            "password": "plain-password",
            "token": SecretStr("resolved-token-value"),
            "nested": {
                "api_key": "nested-secret",
                "ok": 1,
            },
            "known": "prefix known-token-value-1234 suffix",
            "large": "x" * 5000,
            "items": list(range(120)),
            "file": FileValue.from_text("notes.txt", "private " * 100),
        }
        for index in range(120):
            variables[f"extra_{index}"] = index
        snapshot = bounded_variables(variables)
        self.assertEqual(snapshot["total"], 128)
        self.assertEqual(snapshot["returned"], 100)
        self.assertTrue(snapshot["truncated"])
        items = snapshot["items"]
        self.assertEqual(items["public"], "visible")
        self.assertEqual(items["password"], REDACTED)
        self.assertEqual(items["token"], REDACTED)
        self.assertEqual(items["nested"]["api_key"], REDACTED)
        self.assertEqual(items["nested"]["ok"], 1)
        self.assertNotIn("known-token-value-1234", items["known"])
        self.assertIn(REDACTED, items["known"])
        self.assertIn("truncated", items["large"])
        self.assertIn("more items", items["items"][-1])
        self.assertIn("name", items["file"][FILE_DESCRIPTOR_KEY])
        self.assertNotIn("private private", json.dumps(items))

    def test_browser_snapshot_redacts_urls_and_limits_the_dom_excerpt(self):
        driver = FakeDriver()
        structural = browser_state_snapshot(driver)
        self.assertTrue(structural["available"])
        self.assertEqual(structural["window_count"], 25)
        self.assertEqual(len(structural["tabs"]), 20)
        self.assertTrue(structural["tabs_truncated"])
        self.assertNotIn("dom_excerpt", structural)
        self.assertIn("q=visible", structural["current_url"])
        self.assertNotIn("URL-SECRET", structural["current_url"])
        self.assertNotIn("user:pass", structural["current_url"])
        self.assertIn(REDACTED, structural["current_url"])
        self.assertNotIn("known-token-value-1234", structural["title"])
        self.assertIn(REDACTED, structural["title"])
        self.assertEqual(
            structural["tabs"][0]["url"].split("&q=")[1], "visible-0")

        failure = browser_state_snapshot(driver, include_excerpt=True)
        self.assertTrue(failure["dom_truncated"])
        self.assertLess(len(failure["dom_excerpt"]), 5000)
        self.assertNotIn("known-token-value-1234", failure["dom_excerpt"])
        self.assertIn(REDACTED, failure["dom_excerpt"])
        self.assertIn("truncated", failure["dom_excerpt"])

    def test_terminal_snapshot_is_stored_in_view_and_success_has_no_dom(self):
        journal = RunJournal("", "hash-1", "run-1", 1, durable=False)
        journal.start({})
        driver = FakeDriver()
        self.assertTrue(record_final_snapshot(
            journal, {"password": "secret", "answer": 42}, driver, "failed"))
        snapshot = journal.view_snapshot()
        self.assertEqual(snapshot["status"], "failed")
        self.assertNotIn("variables", snapshot)
        self.assertNotIn("pre_snapshot", snapshot)
        self.assertEqual(
            snapshot["final_variables"]["items"]["password"], REDACTED)
        self.assertEqual(
            snapshot["final_variables"]["items"]["answer"], 42)
        self.assertIn("dom_excerpt", snapshot["browser_state"])
        self.assertEqual(snapshot["final_variables"]["status"], "failed")

        record_final_snapshot(journal, {"answer": 43}, driver, "success")
        snapshot = journal.view_snapshot()
        self.assertEqual(
            snapshot["final_variables"]["items"]["answer"], 43)
        self.assertNotIn("dom_excerpt", snapshot["browser_state"])
        self.assertEqual(snapshot["final_variables"]["status"], "success")

    def test_no_driver_records_an_unavailable_browser_snapshot(self):
        journal = RunJournal("", "hash-1", "run-1", 1, durable=False)
        journal.start({"n": 1})
        self.assertTrue(record_final_snapshot(
            journal, {"n": 2}, None, "success"))
        browser = journal.view_snapshot()["browser_state"]
        self.assertFalse(browser["available"])
        self.assertIn("captured_at", browser)


if __name__ == "__main__":
    unittest.main()
