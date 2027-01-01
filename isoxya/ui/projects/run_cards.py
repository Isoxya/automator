# -*- coding: utf-8 -*-
"""Runs on the project manager's cards.

Every project card shows its own run: a spinner or result icon, a one-line
status, and the controls that make sense right now (pause, stop, retry, skip,
answer, details).  Several projects can run at once; the journal and browser
preview open in the shared panel beside the project list, not inside a card.
The card of a project that is not running looks as it always did.

The runs themselves belong to :class:`isoxya.runs.registry.RunRegistry`.
This module only draws what the registry reports.
"""

from types import SimpleNamespace

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, Gdk, GLib, GObject, Gtk

from isoxya.app.run_outcome import (
    FAILED, RUN_CLASSES, STOPPED, SUCCESS, class_for_outcome,
)
from isoxya.i18n import _
from isoxya.runs.launch import RunRefused
from isoxya.runs.registry import AlreadyRunning
from isoxya.runs.status import describe, last_run_time
from isoxya.ui.projects.run_panel import RunSidePanel
from isoxya.ui.run.scheduler import shared_registry
from isoxya.ui.shell.bottom_console import scroll_console_to_bottom
from isoxya.ui.shell.errors import show_error_toast
from isoxya.ui.shell.journal_view import (
    JournalActionRow, JournalFinalStateRow, JournalStatusRow,
    journal_entries, set_journal_status_label,
)

from isoxya.ui.icons import Icon

_PROJECT_PLAY_ICON = Icon.RUN
_PROJECT_PLAY_TOOLTIP = _("Run this project")

_OUTCOME_LABELS = {
    SUCCESS: "succeeded",
    FAILED: "failed",
    STOPPED: "stopped",
}

_STYLES = ("success", "warning", "error")


class ProjectCardRow(Adw.ActionRow):
    """A boxed-list project card.

    The run journal and browser preview live in the manager's side panel,
    never beneath the card, so the card keeps the familiar compact row.
    """

    __gsignals__ = {
        "project-activated": (GObject.SignalFlags.RUN_FIRST, None, ()),
    }

    def __init__(self, title="", subtitle=""):
        super().__init__(title=title, subtitle=subtitle)
        self._card_activatable = False
        self.set_use_markup(False)
        self.set_selectable(False)
        self.add_css_class("project-card-row")
        self.add_css_class("project-card-header")
        self.set_activatable(False)

        gesture = Gtk.GestureClick()
        gesture.set_button(Gdk.BUTTON_PRIMARY)
        gesture.connect("released", self._on_header_released)
        self.add_controller(gesture)

    def _on_header_released(self, _gesture, _n_press, x, y):
        if not self._card_activatable:
            return
        try:
            target = self.pick(x, y, Gtk.PickFlags.DEFAULT)
        except Exception:
            target = None
        widget = target
        while widget is not None and widget is not self:
            try:
                css_name = widget.get_css_name()
            except Exception:
                css_name = ""
            if css_name in ("button", "switch", "entry", "menubutton"):
                return
            widget = widget.get_parent()
        self.emit("project-activated")

    def set_activatable(self, activatable):
        self._card_activatable = bool(activatable)
        # The card handles activation through its own gesture so clicks on
        # suffix buttons never navigate to the editor.
        super().set_activatable(False)

    def get_activatable(self):
        return self._card_activatable


class ProjectRunCardsMixin:
    """The project manager's view of the application's runs."""

    _close_confirmed = False

    # -- layout ----------------------------------------------------------- #
    def _build_manager_header(self, header_bar):
        self.header_bar = header_bar
        self.title_widget = Adw.WindowTitle(
            title=getattr(self, "_base_title", _("Manage Projects")))
        header_bar.set_title_widget(self.title_widget)

    def _build_project_content(self):
        # The project list and Create/Open bar stay on the left; the run
        # journal and browser preview open in the shared panel beside it.
        self.project_toolbar = Adw.ToolbarView()
        self.project_toolbar.set_content(self._build_body())
        self.project_toolbar.set_vexpand(True)

        self.manager_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.manager_body.set_hexpand(True)
        self.manager_body.set_vexpand(True)
        self.manager_body.append(self.project_toolbar)
        return self.manager_body

    def _ensure_panel_state(self):
        if not hasattr(self, "_run_panel_path"):
            self._run_panel_path = None
            self._run_panel_journal = False
            self._run_panel_browser = False

    def _run_panel_widget(self):
        panel = getattr(self, "_run_panel", None)
        if panel is None:
            panel = self._run_panel = RunSidePanel()
        return panel

    def _set_run_panel_visible(self, panel, visible):
        split = getattr(self, "project_split", None)
        if split is not None:
            split.set_homogeneous(bool(visible))
        panel.set_visible(bool(visible))

    # -- following the registry ------------------------------------------- #
    def _follow_runs(self):
        self._registry = shared_registry()
        self._prompt_dialogs = {}
        unsubscribe = self._registry.subscribe(self._on_run_changed)

        def destroyed(*_args):
            self._restore_all_browser_previews()
            unsubscribe()

        self.connect("destroy", destroyed)

    def _project_row(self, path):
        """The project-list row for ``path``, if it is currently built."""
        if not path:
            return None
        list_box = getattr(self, "list_box", None)
        if list_box is None:
            return None
        for row in list_box:
            if getattr(row, "_ws_project_path", None) == path:
                return row
        return None

    def _on_run_changed(self, path, session):
        row = self._project_row(path)
        if row is not None:
            self._render_card(row, session)

    # -- building a card -------------------------------------------------- #
    def _decorate_run_card(self, row, path):
        """Add the run widgets to a project card and show its current run."""
        self._ensure_panel_state()
        widgets = SimpleNamespace(
            subtitle=None, expanded=False, browser_expanded=False,
            show_tooltip=_("Show what this run did"),
            hide_tooltip=_("Hide what this run did"),
            show_browser_tooltip=_("Peek at the browser"),
            hide_browser_tooltip=_("Hide the browser peek"),
            current_session=None)

        spinner = Gtk.Spinner()
        spinner.set_valign(Gtk.Align.CENTER)
        icon = Gtk.Image()
        icon.set_valign(Gtk.Align.CENTER)
        prefix = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        prefix.append(spinner)
        prefix.append(icon)
        prefix.set_visible(False)
        row.add_prefix(prefix)
        widgets.prefix, widgets.spinner, widgets.icon = prefix, spinner, icon

        controls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        controls.set_valign(Gtk.Align.CENTER)
        controls.set_visible(False)

        registry = self._registry
        widgets.retry = self._icon_button(
            Icon.REFRESH, _("Retry the action that failed"),
            lambda _b, p=path: registry.recover(p, retry=True))
        widgets.skip = self._icon_button(
            Icon.SKIP, _("Skip the action that failed and carry on"),
            lambda _b, p=path: registry.recover(p, retry=False))
        widgets.answer = self._icon_button(
            Icon.QUESTION, _("The run is waiting for your answer"),
            lambda _b, p=path: self._ask_prompt(p))
        widgets.pause = self._icon_button(
            Icon.PAUSE, _("Pause between actions"),
            lambda _b, p=path: registry.toggle_pause(p))
        widgets.stop = self._icon_button(
            Icon.STOP, _("Stop this run"),
            lambda _b, p=path: registry.stop(p))

        details = Gtk.Button()
        details.set_icon_name(Icon.JOURNAL)
        details.set_valign(Gtk.Align.CENTER)
        details.set_tooltip_text(_("Show what this run did"))
        details.connect("clicked", lambda _b, r=row: self._toggle_card_journal(r))

        browser = Gtk.Button(icon_name=Icon.BROWSER)
        browser.set_valign(Gtk.Align.CENTER)
        browser.set_tooltip_text(_("Peek at the browser"))
        browser.connect("clicked", lambda _b, r=row: self._toggle_card_browser(r))

        widgets.details = details
        widgets.browser = browser

        for button in (widgets.retry, widgets.skip, widgets.answer,
                       widgets.pause, widgets.stop):
            controls.append(button)
        # The journal/log comes first, followed by play and the changing run
        # controls.  Keeping the log outside that group stops the card's
        # actions from moving between run states.
        row.add_suffix(details)
        row.add_suffix(browser)
        play = getattr(row, "_ws_play_button", None)
        if play is not None:
            row.add_suffix(play)
        row.add_suffix(controls)
        widgets.controls = controls

        row._ws_run = widgets
        row.set_tooltip_text(None)
        self._render_card(row, self._registry.get(path))

    # -- drawing a card --------------------------------------------------- #
    def _render_card(self, row, session):
        widgets = getattr(row, "_ws_run", None)
        path = getattr(row, "_ws_project_path", None)
        if widgets is None:
            return
        self._ensure_panel_state()
        play = getattr(row, "_ws_play_button", None)
        if session is None and path:
            # A finished run is archived so it no longer counts as current,
            # but its card still shows the last result's timestamp and journal.
            session = self._registry.last_result(path)

        if session is None:
            if row.get_subtitle() != path:
                row.set_subtitle(path or "")
            row.set_tooltip_text(None)
            widgets.prefix.set_visible(False)
            widgets.spinner.stop()
            widgets.controls.set_visible(False)
            widgets.details.set_visible(False)
            widgets.browser.set_visible(False)
            widgets.expanded = False
            widgets.browser_expanded = False
            widgets.current_session = None
            self._reset_card_journal_button(widgets)
            self._update_card_browser_tooltip(widgets)
            if path and self._run_panel_path == path:
                self._close_run_panel()
            if play is not None:
                play.set_visible(True)
                play.set_icon_name(_PROJECT_PLAY_ICON)
                play.set_tooltip_text(_PROJECT_PLAY_TOOLTIP)
            return

        widgets.current_session = session
        status = describe(session)
        if widgets.subtitle != status.text:
            widgets.subtitle = status.text
            row.set_subtitle(status.text)
        row.set_tooltip_text(path)

        widgets.prefix.set_visible(bool(status.spinning or status.icon))
        widgets.spinner.set_visible(status.spinning)
        if status.spinning:
            widgets.spinner.start()
        else:
            widgets.spinner.stop()
        widgets.icon.set_visible(bool(status.icon) and not status.spinning)
        if status.icon:
            widgets.icon.set_from_icon_name(status.icon)
        for style in _STYLES:
            widgets.icon.remove_css_class(style)
        if status.style:
            widgets.icon.add_css_class(status.style)

        widgets.controls.set_visible(not status.finished)
        widgets.details.set_visible(True)
        widgets.retry.set_visible(status.can_recover)
        widgets.skip.set_visible(status.can_recover)
        widgets.answer.set_visible(status.can_answer)
        widgets.pause.set_visible(status.can_pause)
        widgets.pause.set_icon_name(
            Icon.RUN if status.paused
            else Icon.PAUSE)
        widgets.pause.set_tooltip_text(
            _("Resume the run") if status.paused else _("Pause between actions"))
        widgets.stop.set_visible(status.can_stop)
        self._render_card_journal_button(widgets, session, status)
        self._sync_card_panel_state(row, widgets, path, session)
        if play is not None:
            play.set_visible(not session.active)
            play.set_icon_name(_PROJECT_PLAY_ICON)
            play.set_tooltip_text(_PROJECT_PLAY_TOOLTIP)
        if session.pending_prompt is not None and self.get_mapped():
            self._show_prompt(path, session)

    def _reset_card_journal_button(self, widgets):
        """Put the compact journal icon back on a card with no result."""
        details = widgets.details
        details.set_label("")
        details.set_icon_name(Icon.JOURNAL)
        widgets.show_tooltip = _("Show what this run did")
        widgets.hide_tooltip = _("Hide what this run did")
        details.remove_css_class("last-run-badge")
        for css_class in RUN_CLASSES.values():
            details.remove_css_class(css_class)
        self._update_card_journal_tooltip(widgets)

    def _render_card_journal_button(self, widgets, session, status):
        """Show a timestamp after a run ends, or the journal icon while it
        is still going."""
        details = widgets.details
        for css_class in RUN_CLASSES.values():
            details.remove_css_class(css_class)
        details.remove_css_class("last-run-badge")
        if status.finished:
            stamp = last_run_time(session) or _("Last run")
            outcome = session.outcome
            label = _OUTCOME_LABELS.get(outcome, "finished")
            tooltips = {
                "succeeded": (
                    _("Last run succeeded at {time}. Show the journal."),
                    _("Last run succeeded at {time}. Hide the journal."),
                ),
                "failed": (
                    _("Last run failed at {time}. Show the journal."),
                    _("Last run failed at {time}. Hide the journal."),
                ),
                "stopped": (
                    _("Last run stopped at {time}. Show the journal."),
                    _("Last run stopped at {time}. Hide the journal."),
                ),
                "finished": (
                    _("Last run finished at {time}. Show the journal."),
                    _("Last run finished at {time}. Hide the journal."),
                ),
            }
            show, hide = tooltips[label]
            widgets.show_tooltip = show.format(time=stamp)
            widgets.hide_tooltip = hide.format(time=stamp)
            details.set_label(stamp)
            details.add_css_class("last-run-badge")
            details.add_css_class(class_for_outcome(outcome))
        else:
            widgets.show_tooltip = _("Show what this run did")
            widgets.hide_tooltip = _("Hide what this run did")
            details.set_label("")
            details.set_icon_name(Icon.JOURNAL)
        self._update_card_journal_tooltip(widgets)

    def _update_card_journal_tooltip(self, widgets):
        tip = (widgets.hide_tooltip if getattr(widgets, "expanded", False)
               else widgets.show_tooltip)
        details = widgets.details
        details.set_tooltip_text(tip)
        try:
            details.update_property(
                [Gtk.AccessibleProperty.LABEL], [tip])
        except Exception:
            pass

    def _sync_card_panel_state(self, row, widgets, path, session):
        can_peek = self._card_browser_surface(session) is not None
        widgets.browser.set_visible(can_peek)
        active = bool(path and self._run_panel_path == path)
        if not active:
            widgets.expanded = False
            widgets.browser_expanded = False
            self._update_card_journal_tooltip(widgets)
            self._update_card_browser_tooltip(widgets)
            return
        if self._run_panel_browser and not can_peek:
            self._run_panel_browser = False
        if not self._run_panel_journal and not self._run_panel_browser:
            self._close_run_panel()
            return
        self._sync_active_run_panel(row)

    def _activate_run_panel(self, path, journal, browser, row=None):
        self._ensure_panel_state()
        if self._run_panel_path != path:
            panel = self._run_panel_widget()
            self._detach_browser_preview(panel)
            self._clear_card_journal(panel)
        self._run_panel_path = path
        self._run_panel_journal = bool(journal)
        self._run_panel_browser = bool(browser)
        if row is None:
            row = self._project_row(path)
        if row is None:
            self._close_run_panel()
            return
        self._sync_active_run_panel(row)

    def _sync_active_run_panel(self, row=None):
        self._ensure_panel_state()
        path = self._run_panel_path
        if not path:
            self._close_run_panel()
            return
        if row is None or getattr(row, "_ws_project_path", None) != path:
            row = self._project_row(path)
        panel = self._run_panel_widget()
        session = None
        if row is not None:
            widgets = getattr(row, "_ws_run", None)
            if widgets is not None:
                session = widgets.current_session
                if session is None:
                    session = (self._registry.get(path)
                               or self._registry.last_result(path))
                    if session is not None:
                        widgets.current_session = session
        if row is None or session is None:
            self._close_run_panel()
            return
        panel.title_label.set_text(row.get_title() or "")
        journal_open = bool(self._run_panel_journal)
        panel.journal_section.set_visible(journal_open)
        if journal_open:
            self._sync_card_journal(panel, session)
        if self._run_panel_browser:
            if not self._attach_browser_preview(panel, session):
                self._run_panel_browser = False
        browser_open = bool(self._run_panel_browser)
        panel.browser_panel.set_visible(browser_open)
        if not browser_open:
            self._detach_browser_preview(panel)
        if not journal_open and not browser_open:
            self._close_run_panel()
            return
        self._set_run_panel_visible(panel, True)
        if journal_open:
            scroll_console_to_bottom(panel.journal_console.scrolled)
        self._refresh_panel_buttons()

    def _refresh_panel_buttons(self):
        self._ensure_panel_state()
        list_box = getattr(self, "list_box", None)
        rows = list(list_box) if list_box is not None else []
        for row in rows:
            widgets = getattr(row, "_ws_run", None)
            if widgets is None:
                continue
            path = getattr(row, "_ws_project_path", None)
            active = bool(path and self._run_panel_path == path)
            widgets.expanded = bool(active and self._run_panel_journal)
            widgets.browser_expanded = bool(
                active and self._run_panel_browser)
            self._update_card_journal_tooltip(widgets)
            self._update_card_browser_tooltip(widgets)

    def _close_run_panel(self):
        self._ensure_panel_state()
        panel = getattr(self, "_run_panel", None)
        self._run_panel_path = None
        self._run_panel_journal = False
        self._run_panel_browser = False
        if panel is not None:
            self._detach_browser_preview(panel)
            self._clear_card_journal(panel)
            panel.journal_section.set_visible(False)
            panel.browser_panel.set_visible(False)
            panel.title_label.set_text("")
            self._set_run_panel_visible(panel, False)
        self._refresh_panel_buttons()

    def _prune_run_panel(self):
        self._ensure_panel_state()
        if (self._run_panel_path
                and self._project_row(self._run_panel_path) is None):
            self._close_run_panel()

    def _toggle_card_journal(self, row):
        widgets = getattr(row, "_ws_run", None)
        if widgets is None or not widgets.details.get_visible():
            return
        path = getattr(row, "_ws_project_path", None)
        if not path:
            return
        self._ensure_panel_state()
        if self._run_panel_path == path:
            self._run_panel_journal = not self._run_panel_journal
            if not self._run_panel_journal and not self._run_panel_browser:
                self._close_run_panel()
                return
            self._sync_active_run_panel(row)
        else:
            self._activate_run_panel(path, journal=True, browser=False,
                                     row=row)

    # -- browser peek ----------------------------------------------------- #
    def _card_browser_surface(self, session):
        """The run's own headless browser view, never the editor's browser.

        Project-manager runs each own a hidden headless window.  Peeking
        reparents only that view into the manager's side panel, so an editor
        run keeps its own browser and the two runs stay independent.
        """
        if session is None or not getattr(session, "active", False):
            return None
        headless = getattr(session, "headless", None)
        if headless is None:
            return None
        view = getattr(headless, "browser_tab_view", None)
        window = getattr(headless, "window", None)
        if view is None or window is None:
            return None
        count = getattr(view, "get_n_pages", None)
        if callable(count):
            try:
                if count() <= 0:
                    return None
            except Exception:
                pass
        return view

    def _browser_preview_size(self, headless):
        resolver = getattr(headless, "_browser_viewport_resolution", None)
        if callable(resolver):
            try:
                width, height = resolver()
                return int(width), int(height)
            except Exception:
                pass
        size = getattr(headless, "_project_resolution", None)
        if isinstance(size, (tuple, list)) and len(size) == 2:
            try:
                return int(size[0]), int(size[1])
            except (TypeError, ValueError):
                pass
        return 1280, 720

    def _attach_browser_preview(self, widgets, session):
        view = self._card_browser_surface(session)
        headless = getattr(session, "headless", None)
        if view is None or headless is None:
            return False
        old_view = getattr(widgets, "browser_attached_view", None)
        old_headless = getattr(widgets, "browser_attached_headless", None)
        preview = widgets.browser_preview
        if old_view is not None and (old_view is not view
                                     or old_headless is not headless):
            self._detach_browser_preview(widgets)
        if (old_view is view and old_headless is headless
                and preview.get_preview() is view):
            return True
        window = getattr(headless, "window", None)
        try:
            if window.get_child() is view:
                window.set_child(None)
            elif view.get_parent() is not None:
                return False
            width, height = self._browser_preview_size(headless)
            preview.set_source_size(width, height)
            view.set_size_request(width, height)
            view.set_can_target(False)
            preview.set_preview(view)
        except Exception as exc:
            print(f"Could not show the run's browser preview: {exc}")
            self._detach_browser_preview(widgets)
            return False
        widgets.browser_attached_view = view
        widgets.browser_attached_headless = headless
        return True

    def _detach_browser_preview(self, widgets):
        view = getattr(widgets, "browser_attached_view", None)
        headless = getattr(widgets, "browser_attached_headless", None)
        preview = getattr(widgets, "browser_preview", None)
        if view is not None:
            if preview is not None:
                try:
                    if preview.get_preview() is view:
                        preview.set_preview(None)
                except Exception:
                    pass
            try:
                view.set_can_target(True)
                view.set_size_request(-1, -1)
            except Exception:
                pass
            window = (getattr(headless, "window", None)
                      if headless is not None else None)
            if window is not None:
                try:
                    if view.get_parent() is None:
                        window.set_child(view)
                except Exception as exc:
                    print(f"Could not restore the run's browser view: {exc}")
        widgets.browser_attached_view = None
        widgets.browser_attached_headless = None

    def _update_card_browser_tooltip(self, widgets):
        button = widgets.browser
        tip = (getattr(widgets, "hide_browser_tooltip",
                       _("Hide the browser peek"))
               if getattr(widgets, "browser_expanded", False)
               else getattr(widgets, "show_browser_tooltip",
                            _("Peek at the browser")))
        button.set_tooltip_text(tip)
        try:
            button.update_property(
                [Gtk.AccessibleProperty.LABEL], [tip])
        except Exception:
            pass

    def _toggle_card_browser(self, row):
        widgets = getattr(row, "_ws_run", None)
        if widgets is None or not widgets.browser.get_visible():
            return
        path = getattr(row, "_ws_project_path", None)
        if not path:
            return
        self._ensure_panel_state()
        if self._run_panel_path == path:
            self._run_panel_browser = not self._run_panel_browser
            if not self._run_panel_journal and not self._run_panel_browser:
                self._close_run_panel()
                return
            self._sync_active_run_panel(row)
        else:
            self._activate_run_panel(path, journal=False, browser=True,
                                     row=row)

    def _restore_all_browser_previews(self):
        panel = getattr(self, "_run_panel", None)
        if panel is not None:
            self._detach_browser_preview(panel)
            panel.browser_panel.set_visible(False)
        list_box = getattr(self, "list_box", None)
        rows = list(list_box) if list_box is not None else []
        for row in rows:
            widgets = getattr(row, "_ws_run", None)
            if widgets is None:
                continue
            widgets.browser_expanded = False
            self._update_card_browser_tooltip(widgets)

    # -- journal timeline ------------------------------------------------- #
    def _clear_card_journal(self, widgets):
        timeline = widgets.timeline
        while (child := timeline.get_first_child()) is not None:
            timeline.remove(child)
        widgets.journal_rows = {}
        widgets.journal_start_row = None
        widgets.journal_terminal_row = None
        widgets.journal_summary_row = None
        widgets.journal_snapshot = None
        widgets.journal_running = None
        set_journal_status_label(widgets.journal_status_label, None)

    def _sync_card_journal(self, widgets, session):
        journal = getattr(session, "run_journal", None)
        if journal is not None:
            data = journal.view_snapshot()
        else:
            data = {}
            status = (getattr(session, "journal_status", None) or ("", ""))[0]
            if status:
                data["status"] = status
        running = None
        running_index = getattr(session, "current_action_index", None)
        running_name = getattr(session, "current_action", "")
        if running_index is not None and running_name:
            running = {"index": running_index, "name": running_name}
        if (widgets.journal_snapshot == data
                and widgets.journal_running == running):
            return
        widgets.journal_snapshot = data
        widgets.journal_running = running

        timeline = widgets.timeline
        status = str(data.get("status") or "")
        if status and widgets.journal_start_row is None:
            widgets.journal_start_row = JournalStatusRow(
                "running", _("Run started"))

        terminal_status = (status if status in
                           ("success", "failed", "stopped") else "")
        terminal = widgets.journal_terminal_row
        if terminal is not None and terminal.status != terminal_status:
            if terminal.get_parent() is not None:
                timeline.remove(terminal)
            terminal = None
            widgets.journal_terminal_row = None
        if terminal_status and terminal is None:
            terminal = JournalStatusRow(terminal_status)
            widgets.journal_terminal_row = terminal

        entries = journal_entries(data, running)
        rows = widgets.journal_rows
        desired = set()
        ordered = []
        seen = set()
        for entry in entries:
            path = entry.get("path")
            key = str(path) if path not in (None, "") else str(
                entry.get("index", ""))
            if not key:
                continue
            desired.add(key)
            row = rows.get(key)
            if row is None:
                row = JournalActionRow()
                rows[key] = row
                timeline.append(row)
            row.update(entry)
            if key not in seen:
                seen.add(key)
                ordered.append(row)
        for key in list(rows):
            row = rows[key]
            if key not in desired and row.state != "running":
                if row.get_parent() is not None:
                    timeline.remove(row)
                rows.pop(key, None)
        extras = []
        for key, row in rows.items():
            if key not in desired and row.state == "running":
                try:
                    index = int(key)
                except ValueError:
                    index = key
                row.update({
                    "index": index,
                    "path": key,
                    "name": row.action_name,
                    "state": "stopped",
                })
                extras.append(row)

        variables = data.get("final_variables")
        browser = data.get("browser_state")
        show_summary = bool(
            terminal_status
            and (isinstance(variables, dict) or isinstance(browser, dict)))
        summary = widgets.journal_summary_row
        if show_summary:
            if summary is None:
                summary = JournalFinalStateRow()
                widgets.journal_summary_row = summary
            summary.update(variables, browser)
        elif summary is not None:
            if summary.get_parent() is not None:
                timeline.remove(summary)
            widgets.journal_summary_row = None
            summary = None

        ordered_rows = []
        if widgets.journal_start_row is not None:
            ordered_rows.append(widgets.journal_start_row)
        ordered_rows.extend(ordered)
        ordered_rows.extend(extras)
        if terminal is not None:
            ordered_rows.append(terminal)
        if summary is not None:
            ordered_rows.append(summary)
        for row in ordered_rows:
            if row.get_parent() is not None:
                timeline.remove(row)
            timeline.append(row)
        set_journal_status_label(widgets.journal_status_label, status)
        if getattr(widgets, "expanded", False):
            scroll_console_to_bottom(widgets.journal_console.scrolled)

    # -- questions the run asks ------------------------------------------- #
    def _ask_prompt(self, path):
        session = self._registry.get(path)
        if session is not None:
            self._show_prompt(path, session)

    def _show_prompt(self, path, session):
        event = session.pending_prompt
        if event is None or path in self._prompt_dialogs:
            return
        from isoxya.ui.editor.dialogs.user_prompt import UserPromptDialog

        def submitted(value, project=path):
            self._prompt_dialogs.pop(project, None)
            self._registry.answer(project, value)

        dialog = UserPromptDialog(
            parent=self, prompt_title=event.title,
            prompt_message=event.message, on_submitted=submitted)
        self._prompt_dialogs[path] = dialog
        dialog.present()

    # -- starting a run --------------------------------------------------- #
    def on_play_project(self, filepath):
        try:
            session = self._registry.start(filepath)
        except AlreadyRunning as exc:
            show_error_toast(self, str(exc))
            self._flash_card(filepath)
        except RunRefused as exc:
            show_error_toast(self, str(exc))
        else:
            self._warn_shared_profile(session)

    def _warn_shared_profile(self, session):
        """Say, once, that this run shares a browser profile with others."""
        others = session.shared_profile_with
        if not others:
            return
        names = ", ".join(f"'{name}'" for name in others)
        toast = Adw.Toast.new(_(
            "'{project}' shares the browser profile '{profile}' with "
            "{others}: they share cookies and logins.").format(
                project=session.project_name, profile=session.profile,
                others=names))
        toast.set_timeout(8)
        self.toast_overlay.add_toast(toast)

    def _flash_card(self, path):
        row = self._project_row(path)
        if row is None:
            return
        row.grab_focus()
        row.add_css_class("ws-soft-flash")
        GLib.timeout_add(
            700, lambda: row.remove_css_class("ws-soft-flash") or False)

    def _refuse_while_running(self, filepath, what):
        """A project that is running cannot be renamed or deleted."""
        if self._registry.is_active(filepath):
            messages = {
                "delete": _("Stop the run before you delete the project."),
                "rename": _("Stop the run before you rename the project."),
            }
            message = messages.get(
                what,
                _("Stop the run before you {action} the project.").format(
                    action=what))
            show_error_toast(self, message)
            return True
        return False

    # -- closing ---------------------------------------------------------- #
    def _on_run_close_request(self, window):
        """Ask before a close that would end runs that are still going."""
        if self._close_confirmed:
            return False
        confirm = getattr(self.get_application(), "confirm_closing", None)
        if not callable(confirm):
            return False
        return bool(confirm(self, self._close_after_runs_stopped))

    def _close_after_runs_stopped(self):
        self._close_confirmed = True
        self.close()
