# -*- coding: utf-8 -*-
"""The question asked before something ends flows that are still running."""

import gi

gi.require_version("Adw", "1")

from gi.repository import Adw

from isoxya.i18n import _, ngettext


def ask_stop_runs(parent, count, action, on_stop, on_cancel=None):
    """Ask whether to stop ``count`` running flows.

    ``action`` is the destructive button's label ("Stop and Close").
    ``on_stop`` runs when the user agrees, ``on_cancel`` when they do not.
    """
    dialog = Adw.MessageDialog(
        transient_for=parent, heading=_("Stop Running Flows?"),
        body=ngettext(
            "{count} flow is still running. Continuing now stops it.",
            "{count} flows are still running. Continuing now stops them.",
            count,
        ).format(count=count))
    dialog.add_response("cancel", _("Keep Running"))
    dialog.add_response("stop", action)
    dialog.set_response_appearance("stop", Adw.ResponseAppearance.DESTRUCTIVE)
    dialog.set_default_response("cancel")
    dialog.set_close_response("cancel")

    def answered(_dialog, response):
        if response == "stop":
            on_stop()
        elif callable(on_cancel):
            on_cancel()

    dialog.connect("response", answered)
    dialog.present()
    return dialog
