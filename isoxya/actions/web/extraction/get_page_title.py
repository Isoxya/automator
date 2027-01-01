# -*- coding: utf-8 -*-
"""The Get_Page_Title action: its catalog entry and settings."""

from isoxya.actions.spec import (
    ActionSpec, save_to,
)
from isoxya.actions.registry import action
from isoxya.i18n import N_

SPEC = ActionSpec(
        "Get_Page_Title", "Browser - Extraction & Waits",
        N_("Read the active page's document title and store it in a variable. "
        "This is the browser tab title, not page text or headings."),
        (save_to(N_("Save into variable name"), accepts=(str,),
                  default="page_title"),),
        catalog_summary=N_("Read the page title into a variable"),
        notes=N_("Runs on the active tab, so switch tabs first if needed. The "
              "value is document.title as reported by the browser; the action "
              "does not wait for the title to change. Use "
              "Wait_for_Page_Title when the title must reach an expected "
              "value. The default variable is page_title and an existing "
              "variable is replaced."),
    )

from isoxya.actions.runtime.browser import require_driver

def run(ctx):
    driver = require_driver(ctx.driver, ctx.name)
    destination = ctx.dest("save_to", "page_title")
    ctx.runtime_vars[destination] = driver.title
    ctx.notify()

ACTION = action(SPEC, run=run)
