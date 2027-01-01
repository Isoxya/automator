# -*- coding: utf-8 -*-
"""Short tutorials that explain a view the first time it is opened.

The first-run tour only points at buttons.  Each view then explains itself
when the user opens it for the first time: Configure, Edit, Prompt, the
project library, the embedded browser and Settings.  A tutorial is shown at
most once; finishing or skipping it records the view as seen.
"""

from isoxya.settings.onboarding import (
    VIEWS, mark_view_seen, onboarding_done, view_seen,
)
from isoxya.ui.onboarding import TourStep, show_tour

from isoxya.ui.icons import Icon
from isoxya.i18n import _

CENTER_VIEWS = {"configure": "configure", "actions": "actions",
                "graph": "graph", "ai": "ai"}


def _targets(window, *names):
    found = []
    for name in names:
        widget = getattr(window, name, None)
        if widget is not None:
            found.append(widget)
    return tuple(found)


def _ai_view(window):
    stack = getattr(window, "center_view_stack", None)
    try:
        view = stack.get_child_by_name("ai") if stack is not None else None
    except Exception:
        view = None
    return (view,) if view is not None else ()


def _configure_steps(window):
    return [TourStep(
        title=_("Configure"),
        body=_("Settings that belong to this project and travel with its file."),
        rows=(
            (Icon.SETTINGS, _("Name & lock"),
             _("Rename it, or make its actions read-only.")),
            (Icon.BROWSER, _("Browser profile"),
             _("Each profile keeps its own cookies and logins.")),
            (Icon.SEARCH, _("Selectors"),
             _("The default way actions find page elements.")),
            (Icon.FAILURE, _("On failure"),
             _("Ask, end, skip, or restart the run.")),
        ),
        targets=_targets(window, "configure_view"),
    )]


def _actions_steps(window):
    return [
        TourStep(
            title=_("Edit your actions"),
            body=_("The list runs from top to bottom, one action after another."),
            rows=(
                (Icon.ACTIONS, _("Blocks"),
                 _("Groups, loops, If and Try hold child actions.")),
                (Icon.SORT, _("Reorder"),
                 _("Drag an action by its handle to move it.")),
                (Icon.VARIABLES, _("Variables"),
                 _("Write @path in a setting to use a variable.")),
            ),
            targets=_targets(window, "main_stack"),
        ),
        TourStep(
            title=_("Add an action"),
            body=_("Pick one from the catalog, then fill in its settings."),
            targets=_targets(window, "center_add_btn", "list_add_btn"),
        ),
    ]


def _graph_steps(window):
    graph = getattr(window, "graph_view", None)
    return [
        TourStep(
            title=_("The graph"),
            body=_("Your workflow as cards you can arrange and connect."),
            rows=(
                (Icon.ACTIONS, _("Cards"),
                 _("Each card is an action, with a row for every one of its "
                 "settings.")),
                (Icon.FORWARD, _("Sequence"),
                 _("Drag from a triangle to a card to run it next. An If has "
                 "a path for then, else if and else.")),
                (Icon.VARIABLES, _("Variables"),
                 _("Drag from one colored dot to another to change what an "
                 "action reads. An empty ring is a setting nothing is wired "
                 "to yet: drop a variable on it. A diamond is a project "
                 "variable: select a card to see its wire.")),
                (Icon.ACTIONS, _("Blocks"),
                 _("Loops, Try blocks and calls to a subflow have an Open "
                 "button for what is inside.")),
            ),
            targets=(graph,) if graph is not None else (),
        ),
        TourStep(
            title=_("Edit here"),
            body=_("Double-click a card to edit it, right-click for more, "
                 "drop a wire on empty space to add an action. Ctrl+click "
                 "several cards and right-click to move them into a "
                 "subflow."),
            targets=((graph.controls,) if graph is not None
                     and hasattr(graph, "controls") else ()),
        ),
    ]


def _ai_steps(window):
    return [
        TourStep(
            title=_("Prompt the AI"),
            body=_("Describe what you want in plain words; the AI works on "
                 "your project."),
            rows=(
                (Icon.BUILD, _("Build"),
                 _("Adds and edits actions, variables and settings.")),
                (Icon.BROWSER, _("Agent"),
                 _("Works in the browser only; never edits the project.")),
                (Icon.SUCCESS, _("Approval"),
                 _("You approve edits unless you allow them.")),
                (Icon.APP_SETTINGS, _("Setup"),
                 _("Add a provider in Settings → AI Settings first.")),
            ),
            targets=_ai_view(window),
        ),
        TourStep(
            title=_("Write your request"),
            body=_("Type what you need, then send it."),
            targets=_targets(window, "ai_input", "ai_send_btn"),
        ),
        TourStep(
            title=_("Pick a mode"),
            body=_("Switch between Build and Agent here."),
            targets=_targets(window, "ai_mode_btn"),
        ),
    ]


def _library_steps(window):
    return [
        TourStep(
            title=_("Project Library"),
            body=_("Values your actions share, kept with the project."),
            rows=(
                (Icon.VARIABLES, _("Variables"),
                 _("Use one in any action setting as @path.")),
                (Icon.OPEN, _("Files"),
                 _("Drop files or folders in to use them as values.")),
                (Icon.SUBFLOWS, _("Subflows"),
                 _("Switch to Subflows to open, make or rename the "
                 "project's own reusable steps.")),
            ),
            targets=_targets(window, "var_content_widget"),
        ),
        TourStep(
            title=_("Add a variable"),
            body=_("Create a value here, then reference it from any action."),
            targets=_targets(window, "add_var_btn"),
        ),
    ]


def _browser_steps(window):
    return [
        TourStep(
            title=_("Embedded browser"),
            body=_("Your automations run in this real browser, so you can "
                 "watch every step."),
            rows=(
                (Icon.BROWSER, _("Navigate"),
                 _("Use the address bar and tabs like any browser.")),
                (Icon.PROFILE_MANAGER, _("Profile"),
                 _("Each profile keeps separate cookies and logins.")),
            ),
            targets=_targets(window, "browser_content_widget"),
        ),
        TourStep(
            title=_("Record & pick"),
            body=_("Record Actions turns what you do into steps. The "
                 "eyedropper picks a page element for an action."),
            targets=_targets(window, "record_btn", "eyedropper_btn"),
        ),
    ]


def _settings_steps(window):
    rows = getattr(window, "_rows", {}) or {}
    try:
        collapsed = bool(window.split_view.get_collapsed())
    except Exception:
        collapsed = True
    sidebar = getattr(window, "sidebar_list", None)
    ai_row = rows.get("ai_settings")
    return [
        TourStep(
            title=_("Settings"),
            body=_("Choose a page in the sidebar; each controls one part of "
                 "Isoxya."),
            rows=(
                (Icon.APP_SETTINGS, _("Preferences"),
                 _("Run, variable and debugging defaults.")),
                (Icon.AI, _("AI Settings"),
                 _("Provider, model and API key.")),
                (Icon.PROFILE_MANAGER, _("Profiles"),
                 _("Browser profiles and their data.")),
                (Icon.SHORTCUTS, _("Shortcuts"),
                 _("Keys for common actions.")),
            ),
            targets=(sidebar,) if sidebar is not None and not collapsed
            else (),
        ),
        TourStep(
            title=_("Set up the AI first"),
            body=_("Add a provider and key here before using Prompt."),
            targets=(ai_row,) if ai_row is not None and not collapsed
            else (),
        ),
    ]


_BUILDERS = {
    "configure": _configure_steps,
    "actions": _actions_steps,
    "graph": _graph_steps,
    "ai": _ai_steps,
    "library": _library_steps,
    "browser": _browser_steps,
    "settings": _settings_steps,
}


def view_steps(window, view):
    """The tutorial steps for ``view`` over ``window``."""
    builder = _BUILDERS.get(view)
    return builder(window) if builder is not None else []


def _view_is_open(window, view):
    """Whether ``view`` is really on screen right now."""
    if view in CENTER_VIEWS:
        stack = getattr(window, "center_view_stack", None)
        return (stack is not None
                and stack.get_visible_child_name() == view)
    if view == "library":
        return bool(getattr(window, "_vars_shown", False))
    if view == "browser":
        return bool(getattr(window, "_browser_shown", False))
    return True


def maybe_show_view_tutorial(window, view):
    """Show ``view``'s tutorial if this is the first time it is open.

    Nothing is shown while the first-run tour is still pending, while
    another tour is on screen, or when the view is not actually visible.
    Returns the tour, or ``None``.
    """
    if window is None or view not in VIEWS:
        return None
    if not onboarding_done() or view_seen(view):
        return None
    if getattr(window, "_interface_tour", None) is not None:
        return None
    try:
        if not window.get_mapped() or not _view_is_open(window, view):
            return None
    except Exception:
        return None
    host = (getattr(window, "window_overlay", None)
            or getattr(window, "root_overlay", None))
    steps = view_steps(window, view)
    if host is None or not steps:
        return None

    def seen():
        mark_view_seen(view)

    tour = show_tour(
        host, steps, on_finish=seen, on_skip=seen,
        on_closed=lambda: setattr(window, "_interface_tour", None))
    window._interface_tour = tour
    return tour


def show_view_tutorial(window, view):
    """The idle-callback form of :func:`maybe_show_view_tutorial`.

    It never raises and always returns ``False`` so GLib does not repeat it.
    """
    try:
        maybe_show_view_tutorial(window, view)
    except Exception:
        pass
    return False
