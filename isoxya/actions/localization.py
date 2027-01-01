# -*- coding: utf-8 -*-
"""Localized display text for action metadata.

Specifications keep their English metadata as canonical data for storage,
execution, search, AI prompts and tool schemas.  UI surfaces call these
helpers at render time so displayed text follows the active catalog.
"""

from isoxya.i18n import _, N_

# Extraction-only markers for human-readable metadata that is not tied to a
# single literal in an action module.
_BUILTIN_ACTION_TITLES = (
    N_("Set Variable"),
    N_("Delete Variable"),
    N_("Copy Variable"),
    N_("Move Variable"),
    N_("Parse JSON"),
    N_("Parse CSV"),
    N_("String Operation"),
    N_("List Operation"),
    N_("Dictionary Operation"),
    N_("Date Time"),
    N_("RegEx"),
    N_("Math Operation"),
    N_("Save as JSON"),
    N_("Save as CSV"),
    N_("Load from Disk"),
    N_("Save to Disk"),
    N_("Write Text File"),
    N_("Write Binary File"),
    N_("Append Text File"),
    N_("File Info"),
    N_("API Call"),
    N_("SQLite Query"),
    N_("SQLite Execute"),
    N_("Run Python Code"),
    N_("Run Shell Command Script"),
    N_("Prompt AI"),
    N_("Extract Fields with AI"),
    N_("Ask User"),
    N_("Wait"),
    N_("Evaluate Expression"),
    N_("Assert Value"),
    N_("If Condition"),
    N_("Else If"),
    N_("Else Block"),
    N_("Repeat Loop"),
    N_("While Loop"),
    N_("For Each"),
    N_("Try Catch"),
    N_("Catch Block"),
    N_("Finally Block"),
    N_("Rethrow"),
    N_("Break"),
    N_("Continue"),
    N_("Call Subflow"),
    N_("Return"),
    N_("Action Group"),
    N_("Comment"),
    N_("Open URL"),
    N_("Go Back"),
    N_("Go Forward"),
    N_("Refresh Page"),
    N_("Open New Tab"),
    N_("Switch Tab"),
    N_("Close Tab"),
    N_("Close Browser"),
    N_("Switch to Frame"),
    N_("Switch to Parent Frame"),
    N_("Add Cookie"),
    N_("Delete Cookie"),
    N_("Delete All Cookies"),
    N_("Type Text"),
    N_("Press Key"),
    N_("Press Element"),
    N_("Double Click Element"),
    N_("Right Click Element"),
    N_("Hover Over Element"),
    N_("Drag and Drop Element"),
    N_("Select Dropdown Option"),
    N_("Check Box"),
    N_("Upload File"),
    N_("Scroll to Element"),
    N_("Hide Element"),
    N_("Show Element"),
    N_("Click Coordinates"),
    N_("Hover Coordinates"),
    N_("Press Keys"),
    N_("Drag and Drop Coordinates"),
    N_("Scroll by Pixels"),
    N_("Get Element Text"),
    N_("Get Element Attribute"),
    N_("Get Elements"),
    N_("Save Element"),
    N_("Wait for Download"),
    N_("Save Download"),
    N_("Get Page Title"),
    N_("Get Current URL"),
    N_("Extract Table Data"),
    N_("Wait for Page to Load"),
    N_("Wait for Network Idle"),
    N_("Wait for URL to Contain"),
    N_("Wait for Page Title"),
    N_("Wait for Element Visible"),
    N_("Wait for Element Clickable"),
    N_("Wait for Element Invisible"),
    N_("Wait for Element Stale"),
    N_("Wait for Condition"),
    N_("Execute JavaScript"),
    N_("Execute Async JavaScript"),
    N_("Accept Alert"),
    N_("Dismiss Alert"),
    N_("Assert Element Exists"),
    N_("Take Screenshot"),
)

_ACTION_GROUPS = (
    N_("Variables & Data"),
    N_("Files & Folders"),
    N_("Web & Databases"),
    N_("Scripting"),
    N_("AI"),
    N_("User Interaction"),
    N_("Logic & Control Flow"),
    N_("Subflows"),
    N_("Organization"),
    N_("Browser - Navigation & Tabs"),
    N_("Browser - Cookies"),
    N_("Browser - Page Interactions"),
    N_("Browser - hard actions"),
    N_("Browser - Extraction & Waits"),
    N_("Extensions"),
)

_SECTION_NAMES = (
    N_("AI"),
    N_("Attachments"),
    N_("Content"),
    N_("Fields"),
    N_("Output"),
    N_("Prompt"),
    N_("Retry"),
)

# Select values are stored as their English tokens; these are the ones that
# are also shown directly as human-readable choices.
_OPTION_DISPLAY_LABELS = (
    N_("Add"),
    N_("Append"),
    N_("Auto"),
    N_("Auto (text/base64)"),
    N_("Base64 Decode"),
    N_("Base64 Encode"),
    N_("Basic Auth"),
    N_("Bearer Token"),
    N_("Class Name"),
    N_("Contains"),
    N_("Count"),
    N_("CSS Selector"),
    N_("days"),
    N_("Dictionary keys"),
    N_("Dictionary values"),
    N_("Difference"),
    N_("Element"),
    N_("Error"),
    N_("Escape"),
    N_("Extract all groups"),
    N_("Extract group"),
    N_("File"),
    N_("Folder"),
    N_("Format"),
    N_("Full Page"),
    N_("Get"),
    N_("Has Key"),
    N_("hours"),
    N_("Index Of"),
    N_("Insert"),
    N_("Join"),
    N_("Keys"),
    N_("Length"),
    N_("Link Text"),
    N_("List items"),
    N_("Locators"),
    N_("Lowercase"),
    N_("Match all"),
    N_("Match first"),
    N_("Merge"),
    N_("minutes"),
    N_("Name"),
    N_("None"),
    N_("Now"),
    N_("Number range"),
    N_("Pad Left"),
    N_("Pad Right"),
    N_("Parse"),
    N_("Partial Link Text"),
    N_("Records"),
    N_("Remove At"),
    N_("Remove Value"),
    N_("Rename"),
    N_("Replace"),
    N_("Reverse"),
    N_("seconds"),
    N_("Shadow CSS"),
    N_("Shadow Text"),
    N_("Skip"),
    N_("Slice"),
    N_("Sort"),
    N_("Split"),
    N_("Substring"),
    N_("Subtract"),
    N_("Sum"),
    N_("Tag Name"),
    N_("Test"),
    N_("Text"),
    N_("Trim"),
    N_("Unique"),
    N_("Uppercase"),
    N_("URL Decode"),
    N_("URL Encode"),
    N_("Values"),
    N_("Visible Viewport"),
    N_("weeks"),
)

_PROSE_PLACEHOLDERS = (
    N_("Leave empty to use AI Settings"),
    N_("Leave empty to use run_id + action id"),
    N_("The text to search, or @variable"),
)

_SAVE_TO_DEFAULT_HELP = N_(
    "Name of the variable that receives the result, without @. Leave empty "
    "to use the default name '{default}'. An existing variable with that "
    "name is replaced."
)

_SAVE_TO_OPTIONAL_HELP = N_(
    "Optional variable name that receives the result, without @. Leave empty "
    "to discard the result."
)

_AI_FILES_HELP_PREFIX = (
    "Variable names, without @, whose values are attachment paths, folders, "
    "or literal text. Images are sent as images to vision-capable models, "
    "text files and folders are appended to the prompt, and other values are "
    "attached as literal text. "
)

_AI_FILES_HELP_PROMPT = N_(
    "Variable names, without @, whose values are attachment paths, folders, "
    "or literal text. Images are sent as images to vision-capable models, "
    "text files and folders are appended to the prompt, and other values are "
    "attached as literal text. Leave empty for no attachments."
)

_AI_FILES_HELP_EXTRACT = N_(
    "Variable names, without @, whose values are attachment paths, folders, "
    "or literal text. Images are sent as images to vision-capable models, "
    "text files and folders are appended to the prompt, and other values are "
    "attached as literal text. Leave empty to add no extra attachments."
)

_SAVE_TO_DEFAULT_PREFIX = (
    "Name of the variable that receives the result, without @."
)
_SAVE_TO_OPTIONAL_PREFIX = (
    "Optional variable name that receives the result, without @."
)


def action_title(name):
    """Return the localized display title for an action identifier."""
    from isoxya.actions.registry import display_title

    text = str(name or "")
    if not text:
        return ""
    title = display_title(text) or " ".join(text.replace("_", " ").split())
    return _(title)


def action_group(group):
    """Return the localized name of an action group or category."""
    text = str(group or "")
    return _(text) if text else ""


def action_summary(text):
    """Return a localized action summary or catalog description."""
    value = str(text or "")
    return _(value) if value else ""


def param_label(param):
    """Return the localized label of a parameter specification."""
    label = str(getattr(param, "label", "") or "")
    return _(label) if label else ""


def param_help(param):
    """Return the localized help text of a parameter specification."""
    help_text = str(getattr(param, "help", "") or "")
    if not help_text:
        return ""
    if help_text.startswith(_SAVE_TO_DEFAULT_PREFIX) and param.default:
        return _(_SAVE_TO_DEFAULT_HELP).format(default=param.default)
    if help_text.startswith(_SAVE_TO_OPTIONAL_PREFIX) and not param.default:
        return _(_SAVE_TO_OPTIONAL_HELP)
    if help_text.startswith(_AI_FILES_HELP_PREFIX):
        if help_text.endswith("Leave empty to add no extra attachments."):
            return _(_AI_FILES_HELP_EXTRACT)
        if help_text.endswith("Leave empty for no attachments."):
            return _(_AI_FILES_HELP_PROMPT)
    return _(help_text)


def param_placeholder(param):
    """Return a localized placeholder only when it is instructional prose."""
    placeholder = str(getattr(param, "placeholder", "") or "")
    if placeholder in _PROSE_PLACEHOLDERS:
        return _(placeholder)
    return placeholder


def section_title(section):
    """Return the localized heading for a parameter section."""
    name = str(section or "")
    return _(name) if name else ""


def option_display_label(param, value, labels=None):
    """Return the displayed label for one select value."""
    item = "" if value is None else str(value)
    if labels is None:
        labels = getattr(param, "option_labels", None)
    if callable(labels):
        labels = labels()
    if isinstance(labels, dict):
        item = str(labels.get(item, item))
    return _(item) if item else ""
