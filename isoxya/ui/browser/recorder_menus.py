# -*- coding: utf-8 -*-
"""Recorder and eyedropper popover builders mixed into the recorder."""

from gi.repository import Gtk

from isoxya.settings.defaults import DEFAULT_SELECTORS
from isoxya.settings.ui_preferences import RECORDER_MODES
from isoxya.ui.browser.recorder_support import RECORDER_MODE_LABELS
from isoxya.ui.icons import Icon
from isoxya.i18n import _


class BrowserRecorderMenuHandlersMixin:
    def _rebuild_record_mode_menu(self):
        """Fill the recorder's popover with its two recording modes."""
        box = getattr(self, "record_mode_menu_box", None)
        if box is None:
            return
        if not getattr(self, "_record_mode_menu_stale", True):
            return
        self._record_mode_menu_stale = False
        popover = getattr(self, "record_mode_popover", None)

        child = box.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            box.remove(child)
            child = nxt

        current = self._current_recorder_mode()
        header = Gtk.Label(label=_("Recorder Mode"))
        header.add_css_class("dim-label")
        header.set_halign(Gtk.Align.START)
        header.set_margin_bottom(2)
        box.append(header)

        for mode in RECORDER_MODES:
            row = Gtk.Button()
            row.add_css_class("flat")
            row.set_halign(Gtk.Align.FILL)
            inner = Gtk.Box(
                orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            label = Gtk.Label(label=RECORDER_MODE_LABELS[mode])
            label.set_halign(Gtk.Align.START)
            label.set_hexpand(True)
            inner.append(label)
            if mode == current:
                inner.append(Gtk.Image.new_from_icon_name(Icon.SUCCESS))
            row.set_child(inner)
            row.connect(
                "clicked",
                lambda _button, value=mode, pop=popover:
                    self._pick_recorder_mode(value, pop))
            box.append(row)

    def _rebuild_eyedropper_selector_menu(self):
        """Fill the eyedropper's popover with the selector choices."""
        box = getattr(self, "eyedropper_selector_menu_box", None)
        if box is None:
            return
        if not getattr(self, "_eyedropper_selector_menu_stale", True):
            return
        self._eyedropper_selector_menu_stale = False
        popover = getattr(self, "eyedropper_selector_popover", None)

        child = box.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            box.remove(child)
            child = nxt

        current = self._current_eyedropper_selector()
        header = Gtk.Label(label=_("Eyedropper Selector"))
        header.add_css_class("dim-label")
        header.set_halign(Gtk.Align.START)
        header.set_margin_bottom(2)
        box.append(header)

        for option in DEFAULT_SELECTORS:
            row = Gtk.Button()
            row.add_css_class("flat")
            row.set_halign(Gtk.Align.FILL)
            inner = Gtk.Box(
                orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            label = Gtk.Label(label=option)
            label.set_halign(Gtk.Align.START)
            label.set_hexpand(True)
            inner.append(label)
            if option == current:
                inner.append(Gtk.Image.new_from_icon_name(Icon.SUCCESS))
            row.set_child(inner)
            row.connect(
                "clicked",
                lambda _button, value=option, pop=popover:
                    self._pick_eyedropper_selector(value, pop))
            box.append(row)
