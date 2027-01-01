# -*- coding: utf-8 -*-
"""The Hide_Element action: its catalog entry and settings."""

from isoxya.actions.spec import ActionSpec, LOCATOR
from isoxya.actions.registry import action
from isoxya.i18n import N_

SPEC = ActionSpec(
    "Hide_Element", "Browser - Page Interactions",
    N_("Hide an element with display: none while remembering its original "
    "inline display so Show_Element can restore it."),
    LOCATOR,
    catalog_summary=N_("Hide an element"),
    notes=N_("Waits up to the project wait timeout for the element to be present "
          "in the DOM, not necessarily visible. The element is hidden with an "
          "inline display: none !important rule. Its previous inline display "
          "value and priority are remembered so Show_Element can restore them "
          "instead of guessing a display type. The element stays in the page "
          "and can still be found by locators. No result is stored."),
)

from isoxya.actions.runtime.browser import EC, wait_for

_HIDE_SCRIPT = r"""
var element = arguments[0];
if (!element) return false;
var saved = element.__isoxyaHiddenDisplay;
if (!saved) {
    var previousValue = '';
    var previousPriority = '';
    var hadStyleProperty = false;
    try {
        if (element.style &&
            typeof element.style.getPropertyValue === 'function') {
            hadStyleProperty = true;
            previousValue =
                element.style.getPropertyValue('display') || '';
            previousPriority =
                typeof element.style.getPropertyPriority === 'function'
                    ? (element.style.getPropertyPriority('display') || '')
                    : '';
        }
    } catch (error) {}
    saved = {
        value: previousValue,
        priority: previousPriority,
        hadStyleProperty: hadStyleProperty
    };
    try { element.__isoxyaHiddenDisplay = saved; } catch (error) {}
}
try {
    element.style.setProperty('display', 'none', 'important');
} catch (error) {
    try {
        element.setAttribute(
            'style',
            (element.getAttribute('style') || '') +
            '; display: none !important;');
    } catch (fallbackError) {}
}
return true;
"""


def run(ctx):
    element = wait_for(ctx, EC.presence_of_element_located)
    ctx.driver.execute_script(_HIDE_SCRIPT, element)


ACTION = action(SPEC, run=run)
