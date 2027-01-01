# -*- coding: utf-8 -*-
"""Shared constants and script-message helpers for browser recording."""

from isoxya.settings.ui_preferences import (
    RECORDER_MODE_COORDINATES, RECORDER_MODE_NORMAL,
)
from isoxya.i18n import _

BROWSER_TOOL_RECORDER = "recorder"
BROWSER_TOOL_EYEDROPPER = "eyedropper"
BROWSER_TOOL_COORDINATE_PICKER = "coordinate_picker"
BROWSER_TOOL_HIDE_ELEMENT = "hide_element"
BROWSER_TOOLS = (
    BROWSER_TOOL_RECORDER,
    BROWSER_TOOL_EYEDROPPER,
    BROWSER_TOOL_COORDINATE_PICKER,
    BROWSER_TOOL_HIDE_ELEMENT,
)


def script_result_text(result):
    """Read the string payload from a WebKit script message."""
    if hasattr(result, "to_string"):
        try:
            return result.to_string()
        except Exception:
            pass
    if hasattr(result, "get_string"):
        try:
            return result.get_string()
        except Exception:
            pass
    return str(result)


RECORDER_MODE_LABELS = {
    RECORDER_MODE_NORMAL: _("Normal mode"),
    RECORDER_MODE_COORDINATES: _("Coordinates mode"),
}
