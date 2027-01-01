# -*- coding: utf-8 -*-
"""Headless checks for the gettext runtime helpers."""

import gettext
import os
import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from isoxya import i18n


def _write_mo(path, messages):
    """Write a minimal little-endian GNU MO catalog without external tools."""
    header = (
        "Project-Id-Version: Isoxya tests\n"
        "MIME-Version: 1.0\n"
        "Content-Type: text/plain; charset=UTF-8\n"
        "Content-Transfer-Encoding: 8bit\n"
        "Plural-Forms: nplurals=2; plural=(n != 1);\n"
    )
    entries = {"": header}
    entries.update(messages)
    keys = sorted(entries)

    original_table_offset = 7 * 4
    translation_table_offset = original_table_offset + 8 * len(keys)
    data_offset = translation_table_offset + 8 * len(keys)
    originals = []
    translations = []
    strings = bytearray()
    for key in keys:
        key_bytes = key.encode("utf-8") + b"\x00"
        value_bytes = entries[key].encode("utf-8") + b"\x00"
        originals.append((len(key_bytes) - 1, data_offset + len(strings)))
        strings.extend(key_bytes)
        translations.append((len(value_bytes) - 1, data_offset + len(strings)))
        strings.extend(value_bytes)

    output = bytearray(struct.pack(
        "<7I",
        0x950412DE,
        0,
        len(keys),
        original_table_offset,
        translation_table_offset,
        0,
        0,
    ))
    for length, offset in originals:
        output.extend(struct.pack("<2I", length, offset))
    for length, offset in translations:
        output.extend(struct.pack("<2I", length, offset))
    output.extend(strings)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(output)


def _install_catalog(root, language, messages):
    _write_mo(
        Path(root) / language / "LC_MESSAGES" / f"{i18n.GETTEXT_DOMAIN}.mo",
        messages,
    )


class I18nTest(unittest.TestCase):
    def setUp(self):
        self._translation = i18n._translation
        self._language = i18n._language

    def tearDown(self):
        i18n._translation = self._translation
        i18n._language = self._language

    def test_missing_catalog_falls_back_to_english_source_strings(self):
        with tempfile.TemporaryDirectory() as tmp:
            translation = i18n.load_translation(
                languages=["fr"], localedir=tmp)
        self.assertIsInstance(translation, gettext.NullTranslations)
        self.assertEqual(translation.gettext("Hello"), "Hello")
        self.assertEqual(
            translation.ngettext("One item", "Many items", 2),
            "Many items")

    def test_catalog_supports_plural_forms(self):
        with tempfile.TemporaryDirectory() as tmp:
            _install_catalog(tmp, "fr", {
                "Hello": "Bonjour",
                "One item\x00Many items": "Un article\x00Plusieurs articles",
            })
            translation = i18n.load_translation(
                languages=["fr"], localedir=tmp)
        self.assertEqual(translation.gettext("Hello"), "Bonjour")
        self.assertEqual(
            translation.ngettext("One item", "Many items", 1), "Un article")
        self.assertEqual(
            translation.ngettext("One item", "Many items", 2),
            "Plusieurs articles")

    def test_environment_override_and_process_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            _install_catalog(tmp, "fr", {
                "Hello": "Bonjour",
                "One item\x00Many items": "Un article\x00Plusieurs articles",
            })
            environment = {
                i18n.LOCALE_DIR_ENV: tmp,
                "LANGUAGE": "fr",
                "LC_ALL": "",
                "LC_MESSAGES": "",
                "LANG": "C",
            }
            with mock.patch.dict(os.environ, environment, clear=False):
                i18n.install()
                self.assertEqual(i18n.locale_dir(), tmp)
                self.assertEqual(i18n._("Hello"), "Bonjour")
                self.assertEqual(i18n.ngettext("One", "Many", 2), "Many")
                self.assertEqual(
                    i18n.ngettext("One item", "Many items", 2),
                    "Plusieurs articles")

    def test_package_relative_locale_directory_is_used(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            locale_root = root / "share" / "locale"
            _install_catalog(locale_root, "fr", {"Hello": "Bonjour"})
            package_dir = root / "share" / "isoxya" / "isoxya"
            package_dir.mkdir(parents=True)
            environment = {i18n.LOCALE_DIR_ENV: ""}
            with mock.patch.dict(os.environ, environment, clear=False), \
                    mock.patch.object(i18n, "_PACKAGE_DIR", package_dir):
                self.assertEqual(i18n.locale_dir(), str(locale_root))
                translation = i18n.load_translation(languages=["fr"])
                self.assertEqual(translation.gettext("Hello"), "Bonjour")

    def test_missing_package_locale_directory_uses_gettext_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            package_dir = Path(tmp) / "app" / "isoxya"
            package_dir.mkdir(parents=True)
            environment = {i18n.LOCALE_DIR_ENV: ""}
            with mock.patch.dict(os.environ, environment, clear=False), \
                    mock.patch.object(i18n, "_PACKAGE_DIR", package_dir):
                self.assertIsNone(i18n.locale_dir())

    def test_rtl_detection_follows_loaded_arabic_catalog(self):
        with tempfile.TemporaryDirectory() as tmp:
            _install_catalog(tmp, "ar", {"Hello": "مرحبًا"})
            _install_catalog(tmp, "fr", {"Hello": "Bonjour"})
            environment = {
                i18n.LOCALE_DIR_ENV: tmp,
                "LANGUAGE": "ar",
                "LC_ALL": "",
                "LC_MESSAGES": "",
                "LANG": "C",
            }
            with mock.patch.dict(os.environ, environment, clear=False):
                i18n.install()
                self.assertTrue(i18n.is_rtl())
                os.environ["LANGUAGE"] = "fr"
                i18n.install()
                self.assertFalse(i18n.is_rtl())

    def test_rtl_detection_is_false_when_arabic_catalog_is_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            environment = {
                i18n.LOCALE_DIR_ENV: tmp,
                "LANGUAGE": "ar",
                "LC_ALL": "",
                "LC_MESSAGES": "",
                "LANG": "C",
            }
            with mock.patch.dict(os.environ, environment, clear=False):
                i18n.install()
                self.assertFalse(i18n.is_rtl())

    def test_corrupt_catalog_falls_back_instead_of_raising(self):
        with tempfile.TemporaryDirectory() as tmp:
            mo_path = (
                Path(tmp) / "fr" / "LC_MESSAGES" /
                f"{i18n.GETTEXT_DOMAIN}.mo")
            mo_path.parent.mkdir(parents=True)
            mo_path.write_bytes(b"\x00not a catalog")
            translation = i18n.load_translation(
                languages=["fr"], localedir=tmp)
        self.assertEqual(translation.gettext("Hello"), "Hello")


if __name__ == "__main__":
    unittest.main()
