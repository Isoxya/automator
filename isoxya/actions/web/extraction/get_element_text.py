# -*- coding: utf-8 -*-
"""The Get_Element_Text action: its catalog entry and settings."""

from isoxya.actions.spec import (
    ActionSpec, LOCATOR, save_to,
)
from isoxya.actions.registry import action
from isoxya.i18n import N_

SPEC = ActionSpec(
        "Get_Element_Text", "Browser - Extraction & Waits",
        N_("Read the visible text of an element and store it in a variable. "
        "Waits for the element to be present in the DOM."),
        (*LOCATOR, save_to(N_("Save into variable name"), accepts=(str,),
                            default="scraped_text")),
        catalog_summary=N_("Read element text into a variable"),
        notes=N_("Waits up to the project wait timeout for the element to be "
              "present; visibility is not required. A hidden or collapsed "
              "element can therefore produce an empty string. The value is the "
              "rendered text with browser whitespace normalization. The "
              "default variable is scraped_text and an existing variable with "
              "that name is replaced."),
    )

from isoxya.actions.runtime.browser import EC, wait_for

def run(ctx):
    destination = ctx.dest("save_to", "scraped_text")
    ctx.runtime_vars[destination] = wait_for(
        ctx, EC.presence_of_element_located).text
    ctx.notify()

ACTION = action(SPEC, run=run)
