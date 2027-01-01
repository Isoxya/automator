# -*- coding: utf-8 -*-
"""The Wait_for_URL_to_Contain action: its catalog entry and settings."""

from isoxya.actions.spec import (
    ActionSpec, Param, ParamType,
)
from isoxya.actions.registry import action
from isoxya.i18n import N_

SPEC = ActionSpec(
        "Wait_for_URL_to_Contain", "Browser - Extraction & Waits",
        N_("Wait until the active tab's URL contains the expected text. Uses the "
        "project wait timeout and raises an error when the text never appears."),
        (
            Param("url_part", N_("Expected URL Substring"), ParamType.TEXT,
                  placeholder="/dashboard",
                  help=N_("Text that must appear inside the full URL, or an "
                       "@variable holding it. Matching is a case-sensitive "
                       "substring test, not a pattern. Do not include wildcards.")),
        ),
        catalog_summary=N_("Wait for the URL to contain text"),
        notes=N_("Runs on the active tab and polls its current URL. Matching is "
              "case-sensitive and checks any part of the URL, including the "
              "query string. It waits up to the project wait timeout, then "
              "raises an error. Use Get_Current_URL afterwards if the final URL "
              "is needed."),
    )

from isoxya.actions.runtime.browser import (
    EC, WebDriverWait, require_driver,
)

def run(ctx):
    driver = require_driver(ctx.driver, ctx.name)
    WebDriverWait(driver, ctx.timeout).until(
        EC.url_contains(str(ctx.res(ctx.action.get("url_part")))))

ACTION = action(SPEC, run=run)
