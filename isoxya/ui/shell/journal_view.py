# -*- coding: utf-8 -*-
"""The compact run-journal timeline.

The timeline interleaves the run's lifecycle statuses with its top-level
actions, so the opening "Run started" status sits above the first action and
the terminal status sits below the last one.  Action rows are updated in
place as the journal advances.
"""

import json

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Gtk, Pango

from isoxya.actions.localization import action_title
from isoxya.i18n import _, ngettext
from isoxya.secrets import REDACTED, is_secret_name, redact_text
from isoxya.ui.icons import Icon

_ACTION_ICONS = {
    "completed": Icon.SUCCESS,
    "skipped": Icon.SKIP,
    "running": Icon.RUN,
    "failed": Icon.FAILURE,
    "stopped": Icon.STOP,
}

_STATUS_ICONS = {
    "running": Icon.RUN,
    "success": Icon.SUCCESS,
    "failed": Icon.FAILURE,
    "stopped": Icon.STOP,
}

_STATUS_TEXT = {
    "running": _("Run started"),
    "success": _("Run ended successfully"),
    "failed": _("Run failed"),
    "stopped": _("Run interrupted"),
}


def _entry_path(entry):
    """The dotted action path of an executed action."""
    path = entry.get("path")
    return "" if path in (None, "") else str(path)


def _entry_depth(entry):
    depth = entry.get("depth")
    try:
        return max(0, int(depth))
    except (TypeError, ValueError):
        return _entry_path(entry).count(".")


def _path_order(entry):
    """Numeric path order so a block's children sit under the block."""
    parts = []
    for part in _entry_path(entry).split("."):
        try:
            parts.append(int(part))
        except ValueError:
            parts.append(-1)
    return tuple(parts)


def journal_entries(data, running=None):
    """Completed, skipped, running and failed actions in index order.

    ``running`` is an optional mapping with ``index``, ``name`` and optional
    ``path``/``depth`` for an action that is executing but not yet recorded.
    """
    data = data if isinstance(data, dict) else {}
    entries = []
    for entry in data.get("completed", []):
        if not isinstance(entry, dict):
            continue
        entries.append(dict(
            entry,
            state="skipped" if entry.get("skipped") else "completed"))

    failed_index = data.get("failed_index")
    if failed_index is not None:
        try:
            failed_index = int(failed_index)
        except (TypeError, ValueError):
            failed_index = None
    failed_action = data.get("failed_action") or {}
    error = data.get("error") or {}
    failed_path = str(data.get("failed_path") or "").strip()
    if not failed_path:
        failed_path = str(failed_action.get("path") or "").strip()
    if not failed_path and failed_index is not None:
        failed_path = str(failed_index)
    if failed_path:
        failed_entry = {
            "index": failed_index,
            "path": failed_path,
            "depth": failed_action.get(
                "depth", failed_path.count(".")),
            "name": failed_action.get("name", ""),
            "state": "failed",
            "error": error.get("message", ""),
        }
        existing = next(
            (entry for entry in entries
             if _entry_path(entry) == failed_path), None)
        if existing is None:
            entries.append(failed_entry)
        else:
            existing.update(failed_entry)

    if isinstance(running, dict):
        running_index = running.get("index")
        if running_index is not None:
            running_path = str(
                running.get("path") or running_index)
            if (running_path != failed_path
                    and not any(_entry_path(entry) == running_path
                                for entry in entries)):
                entries.append({
                    "index": running_index,
                    "path": running_path,
                    "depth": running.get("depth", 0),
                    "name": running.get("name", ""),
                    "state": "running",
                })

    entries.sort(key=_path_order)
    return entries


def set_journal_status_label(label, status):
    """Paint a journal status label with the shared status words/classes."""
    if label is None:
        return
    labels = {
        "running": _("Running"),
        "failed": _("Failed"),
        "success": _("Complete"),
        "stopped": _("Interrupted"),
    }
    label.set_text(labels.get(status, _("No run yet")))
    for css in ("accent", "success", "warning", "error", "dim-label"):
        label.remove_css_class(css)
    css = {
        "running": "accent",
        "success": "success",
        "failed": "error",
        "stopped": "warning",
    }.get(status)
    label.add_css_class(css or "dim-label")


class JournalActionRow(Gtk.ListBoxRow):
    """One compact row for an executed action at any nesting depth."""

    def __init__(self):
        super().__init__()
        self.set_activatable(False)
        self.set_selectable(False)
        self._state = None
        self.action_name = ""

        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        box.add_css_class("journal-row-content")
        self.icon = Gtk.Image()
        self.icon.set_pixel_size(14)
        self.icon.set_valign(Gtk.Align.START)
        box.append(self.icon)

        text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        text_box.set_hexpand(True)
        self.title_label = Gtk.Label()
        self.title_label.set_xalign(0)
        self.title_label.set_ellipsize(Pango.EllipsizeMode.END)
        self.title_label.add_css_class("journal-row-title")
        text_box.append(self.title_label)
        self.subtitle_label = Gtk.Label()
        self.subtitle_label.set_xalign(0)
        self.subtitle_label.set_ellipsize(Pango.EllipsizeMode.END)
        self.subtitle_label.add_css_class("journal-row-subtitle")
        text_box.append(self.subtitle_label)
        self.outputs_label = Gtk.Label()
        self.outputs_label.set_xalign(0)
        self.outputs_label.set_ellipsize(Pango.EllipsizeMode.END)
        self.outputs_label.add_css_class("journal-row-outputs")
        self.outputs_label.set_visible(False)
        text_box.append(self.outputs_label)
        box.append(text_box)
        self.set_child(box)

    @property
    def state(self):
        return self._state

    def update(self, entry):
        state = entry.get("state", "completed")
        if self._state is not None and self._state != state:
            self.remove_css_class(f"journal-entry-{self._state}")
        self.add_css_class(f"journal-entry-{state}")
        self._state = state
        self.icon.set_from_icon_name(
            _ACTION_ICONS.get(state, Icon.INFO))
        index = entry.get("index")
        raw_name = entry.get("name") or ""
        name = action_title(raw_name) if raw_name else _("Action")
        self.action_name = raw_name or _("Action")
        depth = _entry_depth(entry)
        if depth:
            self.add_css_class("journal-row-nested")
        else:
            self.remove_css_class("journal-row-nested")
        self.set_margin_start(min(depth, 8) * 16)
        title = (f"{index + 1}. {name}"
                 if depth == 0 and isinstance(index, int) else name)
        self.title_label.set_text(title)
        path = _entry_path(entry)
        self.title_label.set_tooltip_text(
            f"{path}: {name}" if path else title)
        subtitle = _action_subtitle(entry, state)
        self.subtitle_label.set_text(subtitle)
        self.subtitle_label.set_visible(bool(subtitle))
        outputs = _format_outputs(entry)
        self.outputs_label.set_text(outputs)
        self.outputs_label.set_visible(bool(outputs))
        self.outputs_label.set_tooltip_text(outputs or None)
        tooltip = "\n".join(part for part in (subtitle, outputs) if part)
        self.set_tooltip_text(tooltip or None)


class JournalStatusRow(Gtk.ListBoxRow):
    """A run lifecycle status in the journal timeline."""

    def __init__(self, status, text=None):
        super().__init__()
        self.set_activatable(False)
        self.set_selectable(False)
        self.status = status
        self.add_css_class("journal-status-row")
        self.add_css_class(f"journal-status-{status}")

        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        box.add_css_class("journal-status-content")
        icon = Gtk.Image.new_from_icon_name(
            _STATUS_ICONS.get(status, Icon.INFO))
        icon.set_pixel_size(14)
        icon.set_valign(Gtk.Align.START)
        box.append(icon)
        label = Gtk.Label(
            label=str(text or _STATUS_TEXT.get(status, status.title())))
        label.set_xalign(0)
        label.set_hexpand(True)
        label.add_css_class("journal-status-text")
        box.append(label)
        self.set_child(box)


def _action_subtitle(entry, state):
    if state == "completed":
        attempt = entry.get("attempt", 1)
        if isinstance(attempt, int) and attempt > 1:
            return _("Attempt {attempt}").format(attempt=attempt)
        return ""
    if state == "skipped":
        return _("Skipped")
    if state == "running":
        return _("Running")
    if state == "failed":
        error = str(entry.get("error") or "")
        return _("Failed: {error}").format(error=error) if error else _("Failed")
    if state == "stopped":
        return _("Stopped")
    return ""


def _brief_value(value, limit=120):
    if isinstance(value, str):
        text = value
    else:
        try:
            text = json.dumps(
                value, ensure_ascii=False, separators=(",", ":"),
                default=str)
        except (TypeError, ValueError):
            text = str(value)
    text = " ".join(redact_text(text).split())
    if len(text) > limit:
        text = text[:max(0, limit - 1)] + "…"
    return text


def _format_outputs(entry):
    outputs = entry.get("outputs")
    if not isinstance(outputs, dict) or not outputs:
        return ""
    parts = []
    for name, value in outputs.items():
        shown = REDACTED if is_secret_name(name) else _brief_value(value)
        parts.append(f"{name} = {shown}")
    parts_text = " · ".join(parts)
    if entry.get("outputs_truncated"):
        total = entry.get("outputs_total")
        if isinstance(total, int) and total > len(outputs):
            return _("Outputs: {outputs} · +{count} more").format(
                outputs=parts_text, count=total - len(outputs))
        return _("Outputs: {outputs} · …").format(outputs=parts_text)
    return _("Outputs: {outputs}").format(outputs=parts_text)


class JournalFinalStateRow(Gtk.ListBoxRow):
    """Compact end-of-run variable and browser summary in the timeline."""

    def __init__(self):
        super().__init__()
        self.set_activatable(False)
        self.set_selectable(False)
        self.add_css_class("journal-final-state-row")
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        box.add_css_class("journal-final-state-content")
        icon = Gtk.Image.new_from_icon_name(Icon.INFO)
        icon.set_pixel_size(14)
        icon.set_valign(Gtk.Align.START)
        box.append(icon)
        text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        text_box.set_hexpand(True)
        title = Gtk.Label(label=_("Final state"))
        title.set_xalign(0)
        title.add_css_class("journal-final-state-title")
        text_box.append(title)
        self.variables_label = Gtk.Label()
        self.variables_label.set_xalign(0)
        self.variables_label.set_wrap(True)
        self.variables_label.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
        self.variables_label.add_css_class("journal-final-state-text")
        text_box.append(self.variables_label)
        self.browser_label = Gtk.Label()
        self.browser_label.set_xalign(0)
        self.browser_label.set_wrap(True)
        self.browser_label.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
        self.browser_label.add_css_class("journal-final-state-text")
        text_box.append(self.browser_label)
        box.append(text_box)
        self.set_child(box)

    def update(self, variables, browser):
        variables_text = _format_final_variables(variables)
        browser_text = _format_browser_state(browser)
        self.variables_label.set_text(variables_text)
        self.variables_label.set_visible(bool(variables_text))
        self.browser_label.set_text(browser_text)
        self.browser_label.set_visible(bool(browser_text))
        self.set_tooltip_text(
            "\n".join(part for part in (variables_text, browser_text) if part)
            or None)


def _format_final_variables(data):
    if not isinstance(data, dict):
        return ""
    items = data.get("items")
    items = items if isinstance(items, dict) else {}
    total = data.get("total", len(items))
    if not isinstance(total, int):
        total = len(items)
    if not items:
        return _("Variables ({total}): none").format(total=total)
    names = list(items.items())
    parts = []
    for name, value in names[:6]:
        shown = REDACTED if is_secret_name(name) else _brief_value(value, 80)
        parts.append(f"{name} = {shown}")
    items_text = "; ".join(parts)
    hidden = total - min(len(names), 6)
    if hidden > 0:
        text = _("Variables ({total}): {items}; +{count} more").format(
            total=total, items=items_text, count=hidden)
    else:
        text = _("Variables ({total}): {items}").format(
            total=total, items=items_text)
    if data.get("truncated"):
        text = _("{variables} (snapshot truncated)").format(variables=text)
    return redact_text(text)


def _format_browser_state(data):
    if not isinstance(data, dict):
        return ""
    if not data.get("available"):
        return _("Browser: unavailable")
    parts = []
    count = data.get("window_count")
    if isinstance(count, int):
        parts.append(ngettext(
            "{count} tab", "{count} tabs", count).format(count=count))
    url = str(data.get("current_url") or "")
    if url:
        parts.append(url)
    title = str(data.get("title") or "")
    if title:
        parts.append(f"— {title}")
    if data.get("dom_excerpt"):
        parts.append(_("failure DOM excerpt captured"))
    return redact_text(_("Browser: {details}").format(
        details=" · ".join(parts)))


class WindowJournalViewMixin:
    def clear_journal_view(self, clear_snapshot=False):
        """Reset the timeline and its row bookkeeping for a new run."""
        if hasattr(self, "journal_timeline"):
            self._clear_box(self.journal_timeline)
        self.journal_action_rows = {}
        self.journal_status_rows = []
        self.journal_final_state_row = None
        if clear_snapshot:
            self._journal_view_snapshot = {}
        if hasattr(self, "journal_status_label"):
            self.journal_status_label.set_text(_("No run yet"))
            self._set_journal_status_class(None)

    def add_journal_status(self, status, text=None):
        """Append one run lifecycle status to the timeline."""
        if not hasattr(self, "journal_timeline"):
            return
        row = JournalStatusRow(status, text)
        self.journal_timeline.append(row)
        rows = getattr(self, "journal_status_rows", None)
        if rows is None:
            rows = self.journal_status_rows = []
        rows.append(row)

    def refresh_journal_view(self):
        """Synchronize action rows with the current journal data."""
        if not hasattr(self, "journal_timeline"):
            return
        journal = getattr(self, "run_journal", None)
        if journal is not None:
            data = journal.view_snapshot()
        else:
            data = getattr(self, "_journal_view_snapshot", None) or {}
        entries = self._journal_entries(data)
        rows = getattr(self, "journal_action_rows", None)
        if rows is None:
            rows = self.journal_action_rows = {}
        desired = set()
        ordered = []
        seen = set()
        for entry in entries:
            key = _entry_path(entry)
            if not key:
                continue
            desired.add(key)
            row = rows.get(key)
            if row is None:
                row = JournalActionRow()
                rows[key] = row
                self.journal_timeline.append(row)
            row.update(entry)
            if key not in seen:
                seen.add(key)
                ordered.append(row)
        # The journal keeps only its newest completed entries; drop rows for
        # actions that have fallen out of that bounded timeline.
        for key in list(rows):
            row = rows[key]
            if key not in desired and row.state != "running":
                self.journal_timeline.remove(row)
                rows.pop(key, None)
        # A run stopped mid-action leaves a running row with no journal entry.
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
                ordered.append(row)
        # Present rows in path order (a block before its children) while the
        # terminal status row stays at the bottom of the timeline.
        terminal = [
            row for row in getattr(self, "journal_status_rows", [])
            if row.status in ("success", "failed", "stopped")
        ]
        for row in ordered:
            self.journal_timeline.remove(row)
            self.journal_timeline.append(row)
        for row in terminal:
            self.journal_timeline.remove(row)
            self.journal_timeline.append(row)
        self._sync_journal_final_state(data)
        self._set_journal_status(data.get("status") or "")

    def _sync_journal_final_state(self, data):
        row = getattr(self, "journal_final_state_row", None)
        status = str(data.get("status") or "")
        variables = data.get("final_variables")
        browser = data.get("browser_state")
        show = (
            status in ("success", "failed", "stopped")
            and (isinstance(variables, dict) or isinstance(browser, dict))
        )
        if not show:
            if row is not None and row.get_parent() is not None:
                self.journal_timeline.remove(row)
            self.journal_final_state_row = None
            return
        if row is None:
            row = JournalFinalStateRow()
            self.journal_final_state_row = row
        row.update(variables, browser)
        if row.get_parent() is not None:
            self.journal_timeline.remove(row)
        self.journal_timeline.append(row)

    def _journal_entries(self, data):
        """Completed, skipped, running and failed actions in index order."""
        running = getattr(self, "current_running_action", None)
        running_index = self._running_action_index(running)
        running_entry = None
        if running is not None and running_index is not None:
            running_entry = {
                "index": running_index,
                "name": running.get("name", ""),
            }
        return journal_entries(data, running_entry)

    def _running_action_index(self, action):
        if action is None:
            return None
        for index, candidate in enumerate(getattr(self, "actions", [])):
            if candidate is action:
                return index
        return None

    def _set_journal_status(self, status):
        set_journal_status_label(
            getattr(self, "journal_status_label", None), status)

    def _set_journal_status_class(self, status):
        set_journal_status_label(
            getattr(self, "journal_status_label", None), status)

    @staticmethod
    def _clear_box(box):
        child = box.get_first_child()
        while child is not None:
            next_child = child.get_next_sibling()
            box.remove(child)
            child = next_child
