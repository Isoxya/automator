# -*- coding: utf-8 -*-
"""The locator names shown in actions and their browser wire values.

Both the action layer and the embedded driver use this mapping.  Keeping it
in one place prevents a new strategy from working in one half of the browser
contract but silently falling back to XPath in the other.
"""

from isoxya.browser.compat import By
from isoxya.i18n import _

# Open-shadow-root strategies are internal extensions, not W3C wire values.
SHADOW_CSS = "shadow css"
SHADOW_TEXT = "shadow text"

LOCATOR_BY_NAME = {
    "CSS Selector": By.CSS_SELECTOR,
    "Shadow CSS": SHADOW_CSS,
    "Shadow Text": SHADOW_TEXT,
    "XPath": By.XPATH,
    "ID": By.ID,
    "Class Name": By.CLASS_NAME,
    "Name": By.NAME,
    "Tag Name": By.TAG_NAME,
    "Link Text": By.LINK_TEXT,
    "Partial Link Text": By.PARTIAL_LINK_TEXT,
}
SUPPORTED_BY = frozenset(LOCATOR_BY_NAME.values())


def locator_for(by_name, value):
    """Return the backend-neutral ``(by, value)`` pair for an action setting."""
    return LOCATOR_BY_NAME.get(by_name, By.XPATH), value


def missing_element_message(by, value):
    """A lookup failure message that explains shadow-root limits."""
    if str(by) in (SHADOW_CSS, SHADOW_TEXT):
        return _(
            "Unable to locate element: {{{by}: {value}}}. Open shadow roots "
            "were searched; closed shadow roots cannot be searched."
        ).format(by=by, value=value)
    return _("Unable to locate element: {{{by}: {value}}}").format(
        by=by, value=value)


__all__ = [
    "LOCATOR_BY_NAME", "SHADOW_CSS", "SHADOW_TEXT", "SUPPORTED_BY", "locator_for",
    "missing_element_message",
]
