# -*- coding: utf-8 -*-
"""Choices offered when the visible browser tab changes under the agent."""

import threading
import unittest
from types import SimpleNamespace
from unittest import mock

from isoxya.ai.browser import gate as gate_module
from isoxya.ai.browser.common import (
    ABORT_CHOICE, CONTINUE_CURRENT_CHOICE, OPEN_BROWSER_CHOICE,
    SWITCH_BACK_CHOICE,
)
from isoxya.ui.ai import tool_runner as runner_module


def _tab_gate():
    target = SimpleNamespace(tab_id="tab-new", page="new-page")
    entries = {
        "new-page": {"label": "#1 New"},
        "old-page": {"label": "#0 Old"},
    }
    with mock.patch.object(gate_module, "_refuse_running"), \
            mock.patch.object(
                gate_module, "panel_visible", return_value=True), \
            mock.patch.object(
                gate_module, "selected_target", return_value=target), \
            mock.patch.object(
                gate_module, "_entry_for",
                side_effect=lambda _w, page, _selected: entries[page]), \
            mock.patch.object(
                gate_module, "_find_page",
                return_value=("old-page", None)), \
            mock.patch.object(
                gate_module, "target_state", return_value={"id": "tab-new"}), \
            mock.patch.object(
                gate_module, "_tab_label",
                side_effect=lambda entry: entry["label"]):
        return gate_module.gate(
            None, "browser_dom", {}, "tab-old")


class BrowserGateChoicesTest(unittest.TestCase):
    def test_tab_change_gate_offers_switch_back_current_tab_and_abort(self):
        gate = _tab_gate()
        self.assertEqual(gate["reason"], "tab_changed")
        self.assertEqual(gate["choices"], [
            SWITCH_BACK_CHOICE, CONTINUE_CURRENT_CHOICE, ABORT_CHOICE])
        self.assertIn("continue on the current tab", gate["question"])
        self.assertEqual(gate["anchor"], "tab-old")
        self.assertEqual(gate["current"]["id"], "tab-new")

    def test_current_tab_choice_is_accepted_and_abort_is_not(self):
        gate = _tab_gate()
        self.assertTrue(
            gate_module.gate_accepted(gate, CONTINUE_CURRENT_CHOICE))
        self.assertTrue(gate_module.gate_accepted(gate, SWITCH_BACK_CHOICE))
        self.assertFalse(gate_module.gate_accepted(gate, ABORT_CHOICE))
        hidden = {"reason": "hidden"}
        self.assertTrue(
            gate_module.gate_accepted(hidden, OPEN_BROWSER_CHOICE))
        self.assertFalse(gate_module.gate_accepted(hidden, ABORT_CHOICE))

    def test_continue_keeps_the_current_tab_and_returns_its_anchor(self):
        gate = _tab_gate()
        target = SimpleNamespace(tab_id="tab-current")
        with mock.patch.object(
                gate_module, "selected_target",
                return_value=target) as selected, \
                mock.patch.object(gate_module, "switch_to") as switched:
            anchor = gate_module.resolve_gate(
                None, gate, CONTINUE_CURRENT_CHOICE)
        self.assertEqual(anchor, "tab-current")
        selected.assert_called_once_with(None)
        switched.assert_not_called()

    def test_switch_back_returns_to_the_anchored_tab(self):
        gate = _tab_gate()
        with mock.patch.object(gate_module, "selected_target") as selected, \
                mock.patch.object(gate_module, "switch_to") as switched:
            anchor = gate_module.resolve_gate(
                None, gate, SWITCH_BACK_CHOICE)
        self.assertEqual(anchor, "tab-old")
        switched.assert_called_once_with(None, "tab-old")
        selected.assert_not_called()

    def test_hidden_gate_opens_the_browser_without_changing_the_anchor(self):
        with mock.patch.object(gate_module, "ensure_visible") as ensure:
            self.assertIsNone(gate_module.resolve_gate(
                None, {"reason": "hidden"}, OPEN_BROWSER_CHOICE))
        ensure.assert_called_once_with(None)


class _GateHost(runner_module.AIToolRunnerMixin):
    def __init__(self):
        self._ai_browser_anchor = "tab-old"
        self.ai_chat = []
        self.status = None
        self.content = ""

    def _ai_call_main(self, callback):
        return callback()

    def _ai_mode(self):
        return "agent"

    def _ai_pending_tool_message(self, call_id):
        return None

    def _ai_check_approval(self, prepared, arguments, run_id):
        return None, None

    def _ai_remember_browser_anchor(self, prepared):
        tab_id = str(prepared.get("tab_id") or "").strip()
        if tab_id:
            self._ai_browser_anchor = tab_id

    def _ai_make_tool_message(self, call_id, name, arguments, status,
                              content="", prepared=None, extra_content=None,
                              batch=None):
        return {
            "role": "tool", "id": call_id, "name": name,
            "arguments": arguments, "content": content, "status": status,
        }

    def _ai_add_tool_message_to_chat(self, message):
        self.ai_chat.append(message)

    def _ai_apply_prepared(self, message, prepared):
        pass

    def _ai_update_tool_message(self, message):
        pass

    def _ai_set_tool_status(self, message, status, content=None):
        self.status = status
        if content is not None:
            self.content = content

    def _ai_start_model_wait_status(self, reset=False):
        pass

    def _ai_sync_run_page(self):
        pass

    def _set_ai_status(self, status):
        pass

    def _ai_wait_for_answer(self, message):
        waiter = {
            "event": threading.Event(),
            "answer": CONTINUE_CURRENT_CHOICE,
            "cancelled": False,
        }
        waiter["event"].set()
        return waiter


class BrowserGateRunnerTest(unittest.TestCase):
    def test_continue_choice_reanchors_and_runs_the_tool_on_current_tab(self):
        gate = _tab_gate()
        host = _GateHost()
        anchors = []
        resolved = []

        def prepare(_window, name, arguments, browser_anchor=None):
            anchors.append(browser_anchor)
            if browser_anchor == "tab-old":
                return dict(gate)
            return {
                "tool": name, "kind": "browser_read",
                "summary": "Page structure",
                "arguments": arguments, "tab_id": "tab-new",
            }

        def resolve(_window, gate_payload, answer=None):
            resolved.append((gate_payload["reason"], answer))
            return "tab-new"

        with mock.patch.object(
                runner_module, "prepare_tool", side_effect=prepare), \
                mock.patch.object(
                    runner_module, "resolve_browser_gate",
                    side_effect=resolve), \
                mock.patch.object(
                    runner_module, "execute_tool",
                    return_value={"ok": True, "content": "Page read."}):
            outcome = host._ai_run_tool({
                "id": "call-1", "name": "browser_dom", "arguments": {},
            })

        self.assertTrue(outcome["ok"])
        self.assertEqual(anchors, ["tab-old", "tab-new"])
        self.assertEqual(resolved, [("tab_changed", CONTINUE_CURRENT_CHOICE)])
        self.assertEqual(host._ai_browser_anchor, "tab-new")
        self.assertEqual(host.status, "done")


if __name__ == "__main__":
    unittest.main()
