# -*- coding: utf-8 -*-
"""AI action capability switches for the AI settings form."""

import gi
from isoxya.i18n import _

gi.require_version("Adw", "1")

from gi.repository import Adw


class AICapabilitiesMixin:
    """Adds the action capability switches to the AI settings dialog."""

    def _build_capabilities_group(self, page):
        """Expose the action capability flags used by the AI policy."""
        group = Adw.PreferencesGroup()
        group.set_title(_("AI Capabilities"))
        group.set_description(
            _("What the assistant may run in a project. Everything stays off "
            "until enabled, and enabled actions still ask for approval."))

        self.capability_rows = {}
        for key, title, detail in (
                ("ai_allow_api", _("Network and API Calls"),
                 _("Prompt_AI, API calls, uploads, and downloads")),
                ("ai_allow_credentials", _("Credentials and Keys"),
                 _("Use saved provider keys and tokens; Prompt_AI needs this")),
                ("ai_allow_shell", _("Shell Commands"),
                 "Run_Shell_Command_Script"),
                ("ai_allow_python", _("Python and SQLite"),
                 _("Run_Python_Code and SQLite_Execute")),
                ("ai_allow_filesystem_write", _("File Writes"),
                 _("Write, append, save, and download files")),
                ("ai_allow_javascript", "JavaScript",
                 _("Execute_JavaScript and Async JavaScript")),
                ("ai_allow_destructive", _("Destructive Browser Actions"),
                 _("Close browser or delete cookies")),
                ("ai_allow_recursive", _("Subflows"),
                 _("Call_Subflow actions")),
        ):
            row = Adw.SwitchRow()
            row.set_title(title)
            row.set_subtitle(_("{key} — {detail}").format(key=key, detail=detail))
            row.set_tooltip_text(
                _('{title} ({key}): {detail}. Enabling still asks for approval before the action runs.').format(title=(title), key=(key), detail=(detail)))
            row.set_active(self._config_enabled(
                self.config_dict, key))
            row.connect(
                "notify::active",
                lambda _row, _spec, name=key:
                    self._on_capability_changed(name))
            self.capability_rows[key] = row
            group.add(row)

        page.add(group)

    @staticmethod
    def _config_enabled(config, key):
        value = (config or {}).get(key, False)
        if isinstance(value, bool):
            return value
        return str(value or "").strip().lower() in (
            "1", "true", "yes", "on", "enabled")

    def _on_capability_changed(self, _key):
        if getattr(self, "_loading", False):
            return
        self._apply_config()
