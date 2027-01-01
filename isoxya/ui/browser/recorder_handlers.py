# -*- coding: utf-8 -*-
"""Capture-event handlers mixed into the browser recorder."""

from gi.repository import Adw, Gdk, GLib

from isoxya.ui.browser.recorder_actions import (
    format_frame_path, parse_eyedropper_payload,
)
from isoxya.ui.browser.recorder_support import (
    BROWSER_TOOL_COORDINATE_PICKER, BROWSER_TOOL_EYEDROPPER,
    script_result_text,
)
from isoxya.i18n import _


class BrowserRecorderHandlersMixin:
    def on_eyedropper_clicked(self, button):
        if self.eyedropper_active:
            self._set_active_browser_tool(None)
            button.remove_css_class("suggested-action")
            self._refresh_eyedropper_selector_button()
            self.log_browser_message("Eyedropper deactivated")
            self.inject_eyedropper_script(enable=False)
            return
        self._set_active_browser_tool(BROWSER_TOOL_EYEDROPPER)
        button.add_css_class("suggested-action")
        self._refresh_eyedropper_selector_button()
        selector = self._current_eyedropper_selector()
        message = (_('Eyedropper active ({selector}): Click any element in the browser').format(selector=(selector)))
        toast = Adw.Toast.new(message)
        self.toast_overlay.add_toast(toast)
        self.log_browser_message(message)
        self.inject_eyedropper_script(enable=True)

    def on_xpath_received(self, content_manager, result):
        try:
            if getattr(self, "_shutting_down", False):
                return
            if not self.eyedropper_active:
                return
            default_method = self._current_eyedropper_selector()
            xpath_str, method, frame_path = parse_eyedropper_payload(
                script_result_text(result), default_method)
            if not xpath_str:
                return

            match_desc = self._locator_match_description(method, xpath_str)

            display = Gdk.Display.get_default()
            if display is not None:
                clipboard = display.get_clipboard()
                clipboard.set(xpath_str)

            self._set_active_browser_tool(None)
            eyedropper_btn = getattr(self, "eyedropper_btn", None)
            if eyedropper_btn is not None:
                eyedropper_btn.remove_css_class("suggested-action")
            self.inject_eyedropper_script(enable=False)

            frame_note = format_frame_path(frame_path)
            suffix = f" (frame {frame_note})" if frame_note else ""
            if match_desc:
                msg = f"Eyedropper [{method}]{suffix}: {xpath_str} ({match_desc})"
            else:
                msg = f"Eyedropper [{method}]{suffix}: {xpath_str}"
            self.log_browser_message(msg)

            if frame_note:
                toast_text = (_('Copied {method} from frame {frame_note} to clipboard: {xpath_str}').format(method=(method), frame_note=(frame_note), xpath_str=(xpath_str)))
            else:
                toast_text = _('Copied {method} to clipboard: {xpath_str}').format(method=(method), xpath_str=(xpath_str))
            if match_desc:
                toast_text = f"{toast_text} · {match_desc}"
            toast = Adw.Toast.new(toast_text)
            self.toast_overlay.add_toast(toast)
        except Exception as e:
            print(f"Error handling Locator: {e}")

    def _mark_tab_event_from_code(self):
        """Suppress the next selection signal caused by our own tab code."""
        self._tab_event_from_code = True
        if not getattr(self, "_tab_event_clear_scheduled", False):
            self._tab_event_clear_scheduled = True
            GLib.idle_add(self._clear_tab_event_from_code)

    def _clear_tab_event_from_code(self):
        self._tab_event_from_code = False
        self._tab_event_clear_scheduled = False
        return False

    def _can_record_tab_action(self):
        """True when a native tab operation came from the user while recording."""
        return (self.is_recording
                and not getattr(self, "is_running", False)
                and not getattr(self, "_recreating_browser_tabs", False)
                and not getattr(self, "_switching_builtin_profile", False)
                and not getattr(self, "_ws_ai_tab_action", False)
                and not getattr(self, "_shutting_down", False)
                and not self.edits_locked())

    def _record_tab_action(self, action_obj, message):
        if not self._can_record_tab_action():
            return False
        try:
            return self._append_recorded_action(action_obj, message)
        except Exception as exc:
            # A recording failure must never block opening or closing a tab.
            print(f"Could not record tab action: {exc}")
            return False
