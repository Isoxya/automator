# -*- coding: utf-8 -*-
"""Words and fixed choices shared by action specs."""

from isoxya.i18n import N_

CHIP_COLORS = (
    "blue", "green", "red", "yellow", "purple", "orange", "pink", "teal",
)

CHIP_COLOR_LABELS = {
    "blue": N_("Blue"), "green": N_("Green"), "red": N_("Red"),
    "yellow": N_("Yellow"), "purple": N_("Purple"), "orange": N_("Orange"),
    "pink": N_("Pink"), "teal": N_("Teal"),
}

# --------------------------------------------------------------------------- #


LOCATOR_STRATEGIES = (
    "XPath", "CSS Selector", "Shadow CSS", "Shadow Text", "ID",
    "Class Name", "Name", "Tag Name", "Link Text", "Partial Link Text",
)

DRAG_LOCATOR_STRATEGIES = (
    "XPath", "CSS Selector", "Shadow CSS", "Shadow Text", "ID",
    "Class Name", "Name", "Tag Name",
)

HTTP_METHODS = ("GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS")

KEY_NAMES = (
    "ENTER", "TAB", "ESCAPE", "ARROW_UP", "ARROW_DOWN", "ARROW_LEFT",
    "ARROW_RIGHT", "BACKSPACE", "DELETE", "HOME", "END", "PAGE_UP",
    "PAGE_DOWN", "SPACE",
    "F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9", "F10", "F11", "F12",
)

EXTRACT_SOURCES = ("page", "html", "shot", "variable")

DOWNLOAD_ATTRIBUTES = ("src", "href", "data-src", "data-href")

ATTRIBUTE_SUGGESTIONS = (
    "href", "src", "id", "class", "name", "value", "type", "alt", "title",
    "data-*", "style",
)


def ai_provider_options() -> list:
    """The providers the AI settings know, read lazily to avoid a cycle."""
    try:
        from isoxya.ai.config import PROVIDERS
    except Exception:
        return []
    return list(PROVIDERS.keys())


def ai_provider_labels() -> dict:
    """The readable names of the AI providers, read lazily."""
    try:
        from isoxya.ai.config import PROVIDERS
    except Exception:
        return {}
    return {key: str(info.get("label") or key)
            for key, info in PROVIDERS.items()}
