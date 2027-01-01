# -*- coding: utf-8 -*-
"""The Show_Element action: its catalog entry and settings."""

from isoxya.actions.spec import ActionSpec, LOCATOR
from isoxya.actions.registry import action
from isoxya.i18n import N_

SPEC = ActionSpec(
    "Show_Element", "Browser - Page Interactions",
    N_("Make an element visible, restoring the inline display saved by "
    "Hide_Element or overriding a stylesheet that hides it."),
    LOCATOR,
    catalog_summary=N_("Show an element"),
    notes=N_("Waits up to the project wait timeout for the element to be present "
          "in the DOM. If Hide_Element hid this element, its saved inline "
          "display value and priority are restored. Otherwise the hidden "
          "attribute and an inline display: none are cleared. If a stylesheet "
          "still leaves the element with display: none or visibility: hidden, "
          "the action overrides it just enough to make the element visible. "
          "An ancestor that is hidden is not changed, so show the ancestor "
          "separately. No result is stored."),
)

from isoxya.actions.runtime.browser import EC, wait_for

_SHOW_SCRIPT = r"""
var element = arguments[0];
if (!element) return false;
var saved = null;
try { saved = element.__isoxyaHiddenDisplay || null; } catch (error) {}
if (saved) {
    try {
        if (saved.hadStyleProperty && element.style) {
            if (saved.value) {
                element.style.setProperty(
                    'display', saved.value, saved.priority || '');
            } else {
                element.style.removeProperty('display');
            }
        }
    } catch (error) {}
    try { delete element.__isoxyaHiddenDisplay; }
    catch (error) {
        try { element.__isoxyaHiddenDisplay = null; } catch (ignored) {}
    }
} else {
    try {
        if (element.style &&
            element.style.getPropertyValue('display') === 'none') {
            element.style.removeProperty('display');
        }
    } catch (error) {}
}
try {
    if (element.removeAttribute && element.hasAttribute &&
        element.hasAttribute('hidden')) {
        element.removeAttribute('hidden');
    }
} catch (error) {}

var computed = null;
try { computed = window.getComputedStyle(element); } catch (error) {}
if (!computed || computed.display === 'none') {
    var displayValue = 'revert';
    try {
        if (!(window.CSS && window.CSS.supports &&
              window.CSS.supports('display', 'revert'))) {
            displayValue = 'block';
        }
    } catch (error) {
        displayValue = 'block';
    }
    try {
        element.style.setProperty(
            'display', displayValue, 'important');
    } catch (error) {
        try {
            element.style.setProperty('display', 'block', 'important');
        } catch (fallbackError) {}
    }
    try {
        computed = window.getComputedStyle(element);
        if (computed && computed.display === 'none') {
            element.style.setProperty('display', 'block', 'important');
        }
    } catch (error) {}
}
try {
    computed = window.getComputedStyle(element);
    if (computed &&
        (computed.visibility === 'hidden' ||
         computed.visibility === 'collapse')) {
        element.style.setProperty('visibility', 'visible', 'important');
    }
} catch (error) {}
return true;
"""


def run(ctx):
    element = wait_for(ctx, EC.presence_of_element_located)
    ctx.driver.execute_script(_SHOW_SCRIPT, element)


ACTION = action(SPEC, run=run)
