# -*- coding: utf-8 -*-
"""GNU gettext localization helpers.

The active language is selected once from the process locale when the
translation catalog is installed.  UI modules that build labels at import
time should import ``_`` from this module before evaluating those labels.
"""

from __future__ import annotations

import gettext as _gettext
import os
from pathlib import Path

from isoxya.icon_names import APP_ID

GETTEXT_DOMAIN = APP_ID
LOCALE_DIR_ENV = "ISOXYA_LOCALEDIR"

_PACKAGE_DIR = Path(__file__).resolve().parent
_translation = None
_language = ""


def _preferred_language(languages=None):
    """Return the first requested language, or the process locale choice."""
    if languages:
        for language in languages:
            if str(language or "").strip():
                return str(language).strip()
        return ""
    for envar in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.environ.get(envar, "").strip()
        if not value:
            continue
        for language in value.split(":"):
            language = language.strip()
            if language:
                return language
    return ""


def _language_is_rtl(language):
    base = (
        str(language or "").replace("-", "_").split("_", 1)[0]
        .split(".", 1)[0].lower()
    )
    return base == "ar"


def locale_dir():
    """Return the locale directory to search, or ``None`` for the default.

    ``ISOXYA_LOCALEDIR`` is an explicit override used by launchers and tests.
    Installed packages live under ``<prefix>/share/isoxya/isoxya``, so their
    sibling locale tree is ``<prefix>/share/locale``.  Windows staging uses
    the same relative layout: ``<root>/app/isoxya`` and ``<root>/locale``.
    """
    override = os.environ.get(LOCALE_DIR_ENV, "").strip()
    if override:
        return override
    installed = _PACKAGE_DIR.parents[1] / "locale"
    if installed.is_dir():
        return str(installed)
    return None


def load_translation(languages=None, localedir=None):
    """Load a translation catalog and fall back to English source strings."""
    if localedir is None:
        localedir = locale_dir()
    try:
        return _gettext.translation(
            GETTEXT_DOMAIN,
            localedir=localedir,
            languages=languages,
            fallback=True,
        )
    except Exception:
        # A corrupt or unreadable catalog must not prevent the app from
        # starting; source strings remain fully usable.
        return _gettext.NullTranslations()


def install(languages=None, localedir=None):
    """Install the process translation catalog and return it."""
    global _language, _translation
    _language = _preferred_language(languages)
    _translation = load_translation(
        languages=languages,
        localedir=localedir,
    )
    return _translation


def _current():
    if _translation is None:
        return install()
    return _translation


def is_rtl():
    """Whether the installed UI catalog is an Arabic right-to-left one."""
    translation = _current()
    if not isinstance(translation, _gettext.GNUTranslations):
        return False
    return _language_is_rtl(_language)


def _(message):
    return _current().gettext(message)


def N_(message):
    """Mark a message for gettext extraction without translating it now."""
    return message


def gettext(message):
    return _current().gettext(message)


def ngettext(singular, plural, n):
    return _current().ngettext(singular, plural, n)


__all__ = [
    "GETTEXT_DOMAIN",
    "LOCALE_DIR_ENV",
    "N_",
    "_",
    "gettext",
    "install",
    "is_rtl",
    "load_translation",
    "locale_dir",
    "ngettext",
]
