# -*- coding: utf-8 -*-
"""The Open_New_Tab action: its catalog entry and settings."""

from isoxya.actions.spec import (
    ActionSpec,
)
from isoxya.actions.registry import action
from isoxya.i18n import N_

SPEC = ActionSpec(
    "Open_New_Tab", "Browser - Navigation & Tabs",
    N_("Open a new blank browser tab and make it the active tab, starting the "
    "browser if needed. The previous tab stays open."),
    (),
    catalog_summary=N_("Open a new blank tab"),
    notes=N_("The new tab starts at about:blank, so call Open_URL next to load a "
          "page. Focus moves to the new tab; use Switch_Tab with index -1 or "
          "another index to return to a previous tab. Opening a tab resets the "
          "frame context. No result is stored."),
)

from isoxya.actions.runtime.browser import start_driver

def run(ctx):
    ctx.driver = start_driver(ctx.pw, ctx.driver)
    ctx.driver.switch_to.new_window("tab")

ACTION = action(SPEC, run=run)
