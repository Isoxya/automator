# -*- coding: utf-8 -*-
"""The Add_Cookie action: its catalog entry and settings."""

from isoxya.actions.spec import (
    ActionSpec, Param, ParamType,
)
from isoxya.actions.registry import action
from isoxya.i18n import N_

SPEC = ActionSpec(
        "Add_Cookie", "Browser - Cookies",
        N_("Add a cookie to the current browser session for the active page's "
        "domain. Accepts Name=Value text or a dictionary variable with "
        "optional domain, path, and flags."),
        (
            Param("cookie", N_("Cookie Name=Value or @variable"), ParamType.TEXT,
                  placeholder="session=abc123",
                  help=N_("Write name=value, for example session=abc123, or use "
                       "an @variable that holds a dictionary with name, value, "
                       "and optional domain, path, secure, httpOnly, "
                       "sameSite, and expiry fields. The name is required.")),
        ),
        catalog_summary=N_("Add a cookie to the browser"),
        notes=N_("Open the target site first: the cookie is applied to the "
              "active page's domain, and the built-in browser refuses "
              "about:blank and data pages. Name=Value sets only those two "
              "fields; use a dictionary variable for domain, path, secure, "
              "httpOnly, sameSite, or expiry. Cookies last for the browser "
              "session or until Delete_Cookie or Delete_All_Cookies. "
              "No result is stored."),
    )

from isoxya.actions.runtime.browser import require_driver

def run(ctx):
    driver = require_driver(ctx.driver, ctx.name)
    cookie = ctx.res(ctx.action.get("cookie"))
    if not isinstance(cookie, dict):
        if "=" not in str(cookie):
            raise ValueError(
                f"Cookie must look like Name=Value, got '{cookie}'")
        name, value = str(cookie).split("=", 1)
        cookie = {"name": name.strip(), "value": value.strip()}
    driver.add_cookie(cookie)

ACTION = action(SPEC, run=run)
