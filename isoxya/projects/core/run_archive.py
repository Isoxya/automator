# -*- coding: utf-8 -*-
"""The last run's journal snapshot and report stored in a project archive.

A project file keeps the last execution journal timeline and run report as a
small ``run.json`` member beside ``project.json``.  They are observability
state, not project content: exporting can omit them and an archive without the
member works exactly as before.

The format is deliberately independent of the headless runtime modules so
opening or rewriting a project never needs the browser/interpreter stack.
"""

import copy
import hashlib
import json
import os
import shutil
import tempfile
import zipfile

RUN_MEMBER = "run.json"
RUN_VERSION = 1


def normalize_run_history(history):
    """Keep only a usable journal snapshot and report object.

    Unknown or damaged data is dropped rather than refusing the whole project:
    the last run is helpful observability, not part of the workflow.
    """
    if not isinstance(history, dict):
        return {}
    result = {}
    journal = history.get("journal")
    if isinstance(journal, dict) and str(journal.get("status") or "").strip():
        result["journal"] = copy.deepcopy(journal)
    report = history.get("report")
    if (isinstance(report, dict)
            and report.get("version") == 1
            and isinstance(report.get("actions"), list)):
        result["report"] = copy.deepcopy(report)
    return result


def has_run_history(history):
    """Whether ``history`` carries a journal snapshot or run report."""
    return bool(normalize_run_history(history))


def compose_run_history(journal=None, report=None, baseline=None,
                        scoped=False):
    """Combine the live journal/report with a previously archived baseline.

    A scoped probe must never replace the document's last run, and a missing
    live value falls back to the baseline so ordinary saves preserve it.
    """
    baseline = normalize_run_history(baseline)
    if scoped:
        return copy.deepcopy(baseline)
    if (not isinstance(journal, dict)
            or not str(journal.get("status") or "").strip()):
        journal = baseline.get("journal") or {}
    if not (isinstance(report, dict)
            and report.get("version") == 1
            and isinstance(report.get("actions"), list)):
        report = baseline.get("report") or {}
    result = {}
    if journal:
        result["journal"] = copy.deepcopy(journal)
    if report:
        result["report"] = copy.deepcopy(report)
    return normalize_run_history(result)


def _run_bytes(history):
    data = {"version": RUN_VERSION}
    data.update(normalize_run_history(history))
    if "journal" not in data and "report" not in data:
        return b""
    return json.dumps(
        data, indent=2, sort_keys=True, ensure_ascii=False,
        default=str).encode("utf-8")


def write_run_member(archive, history):
    """Write the last-run member to an open archive and return its digest."""
    data = _run_bytes(history)
    if not data:
        return ""
    archive.writestr(
        RUN_MEMBER, data, compress_type=zipfile.ZIP_DEFLATED)
    return hashlib.sha256(data).hexdigest()


def update_run_member(archive, history, known_digest=None):
    """Append the last-run member only when its content changed."""
    data = _run_bytes(history)
    if not data:
        return False, ""
    digest = hashlib.sha256(data).hexdigest()
    if known_digest is not None and known_digest == digest:
        return False, digest
    existing = None
    if RUN_MEMBER in archive.namelist():
        try:
            existing = archive.read(RUN_MEMBER)
        except (KeyError, OSError, zipfile.BadZipFile):
            existing = None
    if existing == data:
        return False, digest
    archive.writestr(
        RUN_MEMBER, data, compress_type=zipfile.ZIP_DEFLATED)
    return True, digest


def read_run_member(archive, manifest=None):
    """Read the last-run member, returning an empty dictionary when absent."""
    if isinstance(manifest, dict) and manifest.get("has_run_history") is False:
        return {}
    if RUN_MEMBER not in archive.namelist():
        return {}
    try:
        data = json.loads(archive.read(RUN_MEMBER).decode("utf-8"))
    except (KeyError, OSError, ValueError, UnicodeDecodeError,
            zipfile.BadZipFile):
        return {}
    if not isinstance(data, dict) or data.get("version") != RUN_VERSION:
        return {}
    return normalize_run_history(data)


def read_project_run_history(path):
    """Read only the last-run history from a project archive."""
    from isoxya.projects.core.archive import MANIFEST_MEMBER, is_archive

    if not path or not is_archive(path):
        return {}
    try:
        with zipfile.ZipFile(path) as archive:
            manifest = {}
            if MANIFEST_MEMBER in archive.namelist():
                manifest = json.loads(
                    archive.read(MANIFEST_MEMBER).decode("utf-8") or "{}")
            return read_run_member(
                archive, manifest if isinstance(manifest, dict) else None)
    except (KeyError, OSError, ValueError, UnicodeDecodeError,
            zipfile.BadZipFile):
        return {}


def project_has_run_history(path):
    """Whether a project archive has a saved last execution journal/report."""
    from isoxya.projects.core.archive import MANIFEST_MEMBER, is_archive

    if not path or not is_archive(path):
        return False
    try:
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
            if MANIFEST_MEMBER in names:
                manifest = json.loads(
                    archive.read(MANIFEST_MEMBER).decode("utf-8") or "{}")
                if isinstance(manifest, dict):
                    if manifest.get("has_run_history") is False:
                        return False
                    if manifest.get("has_run_history") is True:
                        return bool(read_run_member(archive, manifest))
            return bool(read_run_member(archive))
    except (KeyError, OSError, ValueError, UnicodeDecodeError,
            zipfile.BadZipFile):
        return False


def _copy_members(original, target, skip):
    """Copy members once, preserving their compression and metadata."""
    from isoxya.projects.core.chat_archive import _copy_members as copy_members

    return copy_members(original, target, skip)


def rewrite_project_run(path, include_run_history=True):
    """Remove an archive's last-run history when ``include_run_history`` is false.

    Returns ``True`` when the file changed.  Other members, including the AI
    conversation, are kept intact.
    """
    from isoxya.projects.core.archive import (
        ARCHIVE_FORMAT, ARCHIVE_VERSION, MANIFEST_MEMBER, PROJECT_MEMBER,
        is_archive,
    )

    if include_run_history:
        return False
    path = os.path.abspath(os.path.expanduser(str(path or "")))
    if not os.path.isfile(path) or not is_archive(path):
        return False

    try:
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
            data = json.loads(
                archive.read(PROJECT_MEMBER).decode("utf-8"))
            if not isinstance(data, dict):
                return False
            manifest = {}
            if MANIFEST_MEMBER in names:
                try:
                    manifest = json.loads(
                        archive.read(MANIFEST_MEMBER).decode("utf-8") or "{}")
                except (ValueError, UnicodeDecodeError):
                    manifest = {}
            if not isinstance(manifest, dict):
                manifest = {}
            if (RUN_MEMBER not in names
                    and not manifest.get("has_run_history")
                    and "run_history" not in data):
                return False
    except (KeyError, OSError, ValueError, UnicodeDecodeError,
            zipfile.BadZipFile):
        return False

    data.pop("run_history", None)
    manifest["has_run_history"] = False
    manifest.pop("run_sha256", None)
    manifest.setdefault("format", ARCHIVE_FORMAT)
    manifest.setdefault("version", ARCHIVE_VERSION)
    directory = os.path.dirname(path) or "."
    fd, temporary = tempfile.mkstemp(
        prefix=".isy-", suffix=".tmp", dir=directory)
    os.close(fd)
    try:
        with zipfile.ZipFile(path) as original, zipfile.ZipFile(
                temporary, "w", zipfile.ZIP_DEFLATED) as target:
            _copy_members(
                original, target,
                {PROJECT_MEMBER, RUN_MEMBER, MANIFEST_MEMBER})
            target.writestr(
                PROJECT_MEMBER, json.dumps(data, indent=4).encode("utf-8"),
                compress_type=zipfile.ZIP_DEFLATED)
            target.writestr(
                MANIFEST_MEMBER,
                json.dumps(manifest, indent=2).encode("utf-8"),
                compress_type=zipfile.ZIP_DEFLATED)
        with open(temporary, "rb+") as handle:
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        temporary = None
    finally:
        if temporary is not None:
            try:
                os.remove(temporary)
            except OSError:
                pass
    return True


__all__ = [
    "RUN_MEMBER", "RUN_VERSION", "compose_run_history", "has_run_history",
    "normalize_run_history", "project_has_run_history",
    "read_project_run_history", "read_run_member", "rewrite_project_run",
    "update_run_member", "write_run_member",
]
