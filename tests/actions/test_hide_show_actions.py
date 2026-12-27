# -*- coding: utf-8 -*-
"""Hide_Element and Show_Element action contracts."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from isoxya.actions.registry import (
    ACTION_SCHEMA, SINGLE_ELEMENT_ACTIONS, new_action,
)
from isoxya.actions.web.interactions import hide_element, show_element


class FakeDriver:
    def __init__(self):
        self.calls = []

    def execute_script(self, script, *args):
        self.calls.append((script, args))


class HideShowActionTest(unittest.TestCase):
    def test_actions_share_locator_settings_and_single_element_targeting(self):
        for name in ("Hide_Element", "Show_Element"):
            spec = ACTION_SCHEMA[name]
            self.assertEqual(spec.group, "Browser - Page Interactions")
            self.assertIsNotNone(spec.param("locator_strategy"), name)
            self.assertIsNotNone(spec.param("locator_value"), name)
            self.assertIn(name, SINGLE_ELEMENT_ACTIONS)
            action = new_action(name)
            self.assertEqual(action["locator_strategy"], "XPath")
            self.assertEqual(action["locator_value"], "")

    def test_hide_element_waits_for_presence_and_preserves_inline_display(self):
        driver = FakeDriver()
        element = object()
        ctx = SimpleNamespace(driver=driver)
        with patch.object(
                hide_element, "wait_for", return_value=element) as wait:
            hide_element.run(ctx)
        self.assertIs(wait.call_args.args[0], ctx)
        script, args = driver.calls[-1]
        self.assertEqual(args, (element,))
        self.assertIn("__isoxyaHiddenDisplay", script)
        self.assertIn("getPropertyValue('display')", script)
        self.assertIn("getPropertyPriority('display')", script)
        self.assertIn("setProperty('display', 'none', 'important')", script)

    def test_show_element_waits_for_presence_and_restores_saved_display(self):
        driver = FakeDriver()
        element = object()
        ctx = SimpleNamespace(driver=driver)
        with patch.object(
                show_element, "wait_for", return_value=element) as wait:
            show_element.run(ctx)
        self.assertIs(wait.call_args.args[0], ctx)
        script, args = driver.calls[-1]
        self.assertEqual(args, (element,))
        self.assertIn("__isoxyaHiddenDisplay", script)
        self.assertIn("removeProperty('display')", script)
        self.assertIn("removeAttribute('hidden')", script)
        self.assertIn("'revert'", script)
        self.assertIn("setProperty('visibility', 'visible', 'important')",
                      script)


if __name__ == "__main__":
    unittest.main()
