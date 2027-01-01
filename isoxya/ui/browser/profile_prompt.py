# -*- coding: utf-8 -*-
"""Prompts for browser profiles and chats carried in a bundle."""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, Gtk

from isoxya.i18n import _
from isoxya.ui.key_handling import close_on_escape
from isoxya.browser import profiles

from isoxya.ui.icons import Icon


def prompt_bundle_extras(parent, profile, on_choice, has_chat=False):
    """Ask which embedded extras to install.

    ``has_chat`` adds an option to keep the project's saved AI conversation.
    ``on_choice`` receives ``None`` when cancelled, or a dictionary with
    ``install_profile``, ``include_chat``, ``profile_name`` and
    ``profile_token``.
    """
    if profile is None and not has_chat:
        on_choice(None)
        return None

    profile_name = str((profile or {}).get("name") or profiles.DEFAULT_PROFILE)
    token = (profile or {}).get("token")
    browser = profiles.token_to_label(token) if token else _("browser")

    dialog = Adw.Window(transient_for=parent, modal=True)

    close_on_escape(dialog)
    dialog.set_default_size(540, 400)
    dialog.set_title(_("Project Extras"))
    toolbar = Adw.ToolbarView()
    dialog.set_content(toolbar)
    header = Adw.HeaderBar()
    header.set_title_widget(Adw.WindowTitle(
        title=_("Project Extras"),
        subtitle=_("Choose what to install")))
    toolbar.add_top_bar(header)

    page = Adw.PreferencesPage()
    scroller = Gtk.ScrolledWindow()
    scroller.set_child(page)
    scroller.set_vexpand(True)
    toolbar.set_content(scroller)

    group = Adw.PreferencesGroup()
    group.set_title(_("Embedded Content"))
    group.set_description(_intro_text(
        profile, browser, profile_name, has_chat))
    page.add(group)

    chat_switch = None
    if has_chat:
        chat_switch = Adw.SwitchRow(
            title=_("Import AI chat"),
            subtitle=_("Keep the project's saved AI conversation."))
        chat_switch.add_prefix(Gtk.Image.new_from_icon_name(
            Icon.AI))
        chat_switch.set_active(True)
        group.add(chat_switch)

    profile_switch = None
    if profile is not None:
        profile_switch = Adw.SwitchRow(
            title=_("Install browser profile '{profile}'").format(
                profile=profile_name),
            subtitle=_(
                "{browser} profile, including cookies and site data. "
                "Turn this off to choose an installed profile instead."
            ).format(browser=browser))
        profile_switch.add_prefix(Gtk.Image.new_from_icon_name(
            Icon.BROWSER))
        profile_switch.set_active(True)
        group.add(profile_switch)

    action_bar = Gtk.ActionBar()
    cancel = Gtk.Button(label=_("Cancel"))
    proceed = Gtk.Button(label=_("Continue"))
    proceed.add_css_class("suggested-action")
    action_bar.pack_start(cancel)
    action_bar.pack_end(proceed)
    toolbar.add_bottom_bar(action_bar)
    dialog.set_default_widget(proceed)

    finished = False
    closing = False

    def finish(choice):
        nonlocal finished
        if finished:
            return
        finished = True
        on_choice(choice)

    def on_cancel(_button):
        if finished:
            return
        finish(None)
        dialog.close()

    def on_proceed(_button):
        nonlocal closing
        if finished:
            return
        include_chat = bool(
            chat_switch is None or chat_switch.get_active())
        if profile is not None and not (
                profile_switch is not None and profile_switch.get_active()):
            closing = True
            dialog.close()
            choose_installed_profile(
                parent, token,
                lambda record: finish(_choice(
                    include_chat=include_chat,
                    profile_name=record["name"] if record else None,
                    profile_token=record["token"] if record else None,
                )) if record else finish(None))
            return
        finish(_choice(
            install_profile=profile is not None,
            include_chat=include_chat,
        ))
        dialog.close()

    def on_close(_dialog):
        if not closing:
            finish(None)
        return False

    cancel.connect("clicked", on_cancel)
    proceed.connect("clicked", on_proceed)
    dialog.connect("close-request", on_close)
    dialog.present()
    return dialog


def choose_installed_profile(parent, token, on_selected):
    """Let the user pick a profile from the profile library.

    ``on_selected(record)`` is called with the chosen profile record, or
    ``None`` when the picker is cancelled or no profile is available.
    """
    records = [record for record in profiles.list_library_profiles(token)
               if not profiles.is_incognito(record["name"])]
    if not records:
        _show_no_profiles(parent, token, on_selected)
        return None

    if token is None:
        labels = [f"{item['name']} ({profiles.token_to_label(item['token'])})"
                  for item in records]
    else:
        labels = [item["name"] for item in records]

    dialog = Adw.Window(transient_for=parent, modal=True)

    close_on_escape(dialog)
    dialog.set_default_size(480, 260)
    dialog.set_title(_("Choose a Browser Profile"))
    toolbar = Adw.ToolbarView()
    dialog.set_content(toolbar)
    header = Adw.HeaderBar()
    header.set_title_widget(Adw.WindowTitle(
        title=_("Choose a Browser Profile"),
        subtitle=_("Pick an installed profile for this project")))
    toolbar.add_top_bar(header)

    page = Adw.PreferencesPage()
    toolbar.set_content(page)
    group = Adw.PreferencesGroup()
    group.set_title(_("Installed Profile"))
    group.set_description(
        _("Choose an installed browser profile for this project."))
    page.add(group)

    dropdown = Adw.ComboRow(title=_("Profile"))
    dropdown.set_model(Gtk.StringList.new(labels))
    dropdown.set_selected(0)
    group.add(dropdown)

    action_bar = Gtk.ActionBar()
    cancel = Gtk.Button(label=_("Cancel"))
    use = Gtk.Button(label=_("Use Profile"))
    use.add_css_class("suggested-action")
    action_bar.pack_start(cancel)
    action_bar.pack_end(use)
    toolbar.add_bottom_bar(action_bar)
    dialog.set_default_widget(use)

    finished = False

    def finish(record):
        nonlocal finished
        if finished:
            return
        finished = True
        on_selected(record)

    def on_cancel(_button):
        finish(None)
        dialog.close()

    def on_use(_button):
        index = dropdown.get_selected()
        if not (0 <= index < len(records)):
            return
        finish(records[index])
        dialog.close()

    def on_close(_dialog):
        finish(None)
        return False

    cancel.connect("clicked", on_cancel)
    use.connect("clicked", on_use)
    dialog.connect("close-request", on_close)
    dialog.present()
    return dialog


def _choice(install_profile=False, include_chat=True,
            profile_name=None, profile_token=None):
    return {
        "install_profile": bool(install_profile),
        "include_chat": bool(include_chat),
        "profile_name": profile_name,
        "profile_token": profile_token,
    }


def _intro_text(profile, browser, profile_name, has_chat=False):
    if profile is not None and has_chat:
        summary = _(
            "the {browser} profile '{profile}' and the saved AI chat"
        ).format(browser=browser, profile=profile_name)
    elif profile is not None:
        summary = _("the {browser} profile '{profile}'").format(
            browser=browser, profile=profile_name)
    else:
        summary = _("the saved AI chat")
    return _(
        "This bundle includes {summary}. Choose what to install."
    ).format(summary=summary)


def _show_no_profiles(parent, token, on_selected):
    browser = (
        profiles.token_to_label(token) if token else _("this browser"))
    dialog = Adw.MessageDialog(
        transient_for=parent,
        heading=_("No Installed Profiles"),
        body=_(
            "There are no installed profiles for {browser}.\n\n"
            "Install the embedded profile, or add a profile in "
            "Settings → Profile Manager first."
        ).format(browser=browser),
    )
    dialog.add_response("ok", _("OK"))
    dialog.set_default_response("ok")
    dialog.set_close_response("ok")
    dialog.connect("response", lambda _dlg, _response: on_selected(None))
    dialog.present()
    return dialog
