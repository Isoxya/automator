# -*- coding: utf-8 -*-
"""The Get_Current_URL action: its catalog entry and settings."""

from isoxya.actions.spec import (
    ActionSpec, save_to,
)
from isoxya.actions.registry import action
from isoxya.i18n import N_

SPEC = ActionSpec(
        "Get_Current_URL", "Browser - Extraction & Waits",
        N_("Read the active page's current URL and store it in a variable. Useful "
        "after navigation, redirects, or clicks."),
        (save_to(N_("Save into variable name"), accepts=(str,),
                  default="current_url"),),
        catalog_summary=N_("Read the current URL into a variable"),
        notes=N_("Runs on the active tab and reads the URL after any pending "
              "redirect has been applied. It does not wait for the page to "
              "finish loading; follow with Wait_for_Page_to_Load or "
              "Wait_for_URL_to_Contain when needed. The default variable is "
              "current_url and an existing variable is replaced."),
    )

from isoxya.actions.runtime.browser import require_driver

def run(ctx):
    driver = require_driver(ctx.driver, ctx.name)
    destination = ctx.dest("save_to", "current_url")
    ctx.runtime_vars[destination] = driver.current_url
    ctx.notify()

ACTION = action(SPEC, run=run)
