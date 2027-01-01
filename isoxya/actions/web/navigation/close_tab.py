# -*- coding: utf-8 -*-
"""The Close_Tab action: its catalog entry and settings."""

from isoxya.actions.spec import (
    ActionSpec,
)
from isoxya.actions.registry import action
from isoxya.i18n import N_

SPEC = ActionSpec(
    "Close_Tab", "Browser - Navigation & Tabs",
    N_("Close the active browser tab and move focus to the last tab that remains. "
    "Does nothing when no browser is open."),
    (),
    catalog_summary=N_("Close the active tab"),
    notes=N_("Focus moves to the last remaining tab after the close. Closing the "
          "last tab in the built-in browser opens a new DuckDuckGo tab, so "
          "later browser actions still have a page. Use Close_Browser to end "
          "the whole automation session. No result is stored."),
)

from isoxya.actions.runtime.browser import require_driver

def run(ctx):
    if not ctx.driver:
        return
    driver = require_driver(ctx.driver, ctx.name)
    driver.close()
    handles = driver.window_handles
    if handles:
        driver.switch_to.window(handles[-1])

ACTION = action(SPEC, run=run)
