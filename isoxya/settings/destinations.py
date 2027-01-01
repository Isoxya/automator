# -*- coding: utf-8 -*-
"""The Settings window's sidebar, in display order.

Kept headless so the order, icons, and default page can be tested without a
GTK display.  Each entry is ``(id, title, subtitle, icon_name)``.
"""

from isoxya.i18n import _
from isoxya.icon_names import Icon

DEFAULT_DESTINATION = "preferences"

DESTINATIONS = (
    ("preferences", _("Preferences"),
     _("Execution, variables and debugging defaults"),
     Icon.APP_SETTINGS),
    ("ai_settings", _("AI Settings"),
     _("Provider, model and request options"),
     Icon.AI),
    ("profile_manager", _("Profile Manager"),
     _("Built-in browser profiles"),
     Icon.PROFILE_MANAGER),
    ("extensions", _("Extensions"),
     _("Custom actions installed from .isy files"),
     Icon.EXTENSIONS),
    ("recorder", _("Recorder"),
     _("Browser recorder action filters"),
     Icon.RECORD),
    ("shortcuts", _("Keyboard Shortcuts"),
     _("Keys for common actions"),
     Icon.SHORTCUTS),
    ("about", _("About"),
     _("Version and application information"),
     Icon.ABOUT),
)

__all__ = ["DEFAULT_DESTINATION", "DESTINATIONS"]
