# -*- coding: utf-8 -*-
"""The right-hand run panel beside the Project Manager's project list.

A project's run journal and live browser preview open in this shared panel
instead of stretching the project's card.  Only one project is shown in the
panel at a time; switching projects restores any attached browser view to its
own hidden run window.
"""

import gi

gi.require_version("Gtk", "4.0")

from gi.repository import Gtk, Pango

from isoxya.i18n import _
from isoxya.ui.projects.browser_preview import ScaledBrowserPreview
from isoxya.ui.shell.bottom_console import build_bottom_console


class RunSidePanel(Gtk.Box):
    """Shared journal and browser preview pane for the project manager."""

    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add_css_class("project-run-side-panel")
        self.set_hexpand(True)
        self.set_vexpand(True)
        self.set_visible(False)

        header = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        header.add_css_class("project-run-side-header")
        self.title_label = Gtk.Label()
        self.title_label.add_css_class("project-run-side-title")
        self.title_label.set_halign(Gtk.Align.START)
        self.title_label.set_use_markup(False)
        self.title_label.set_ellipsize(Pango.EllipsizeMode.END)
        header.append(self.title_label)
        self.append(header)

        journal = build_bottom_console(
            title=_("Run Journal"),
            empty_status=_("No run yet"),
            panel_class="project-run-journal",
            title_class="journal-title",
            status_class="journal-status",
            list_class="journal-timeline",
            scroll_class="journal-scroll",
            height=180,
            list_top_margin=2,
        )
        journal.revealer.set_child(None)
        journal.panel.add_css_class("project-run-card")
        journal.panel.set_hexpand(True)
        journal.panel.set_vexpand(True)
        journal.scrolled.set_vexpand(True)
        journal.panel.set_visible(False)
        self.journal_console = journal
        self.journal_section = journal.panel
        self.journal_status_label = journal.status_label
        self.timeline = journal.list_box
        self.journal_rows = {}
        self.journal_start_row = None
        self.journal_terminal_row = None
        self.journal_summary_row = None
        self.journal_snapshot = None
        self.journal_running = None
        self.append(self.journal_section)

        browser_panel = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL, spacing=4)
        browser_panel.add_css_class("project-run-browser")
        browser_panel.add_css_class("project-run-card")
        browser_header = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        browser_header.set_margin_top(6)
        browser_header.set_margin_start(12)
        browser_header.set_margin_end(12)
        browser_title = Gtk.Label(label=_("Browser"))
        browser_title.add_css_class("journal-title")
        browser_title.set_halign(Gtk.Align.START)
        browser_header.append(browser_title)
        browser_live = Gtk.Label(label=_("Live"))
        browser_live.add_css_class("journal-status")
        browser_live.add_css_class("dim-label")
        browser_live.set_halign(Gtk.Align.END)
        browser_live.set_hexpand(True)
        browser_header.append(browser_live)
        browser_panel.append(browser_header)
        browser_preview = ScaledBrowserPreview()
        browser_frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        browser_frame.add_css_class("project-run-browser-frame")
        browser_frame.set_overflow(Gtk.Overflow.HIDDEN)
        browser_frame.set_hexpand(True)
        browser_frame.append(browser_preview)
        browser_panel.append(browser_frame)
        browser_panel.set_hexpand(True)
        browser_panel.set_vexpand(False)
        browser_panel.set_visible(False)
        self.browser_panel = browser_panel
        self.browser_frame = browser_frame
        self.browser_preview = browser_preview
        self.browser_attached_view = None
        self.browser_attached_headless = None
        self.append(browser_panel)


__all__ = ["RunSidePanel"]
