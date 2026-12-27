# -*- coding: utf-8 -*-
"""Portable exports: projects and browser profiles."""

import io
import json
import os
import shutil
import tempfile
import time
import zipfile

from isoxya.projects.core.archive import (
    ARCHIVE_FORMAT, ARCHIVE_VERSION, FILE_MEMBER_ROOT, MANIFEST_MEMBER,
    PROJECT_MEMBER, is_archive, read_project_json,
)
from isoxya.projects.core.chat_archive import (
    read_project_chat, write_chat_member,
)
from isoxya.projects.core.run_archive import (
    normalize_run_history, read_project_run_history, write_run_member,
)
from isoxya.variables.file_value import (
    FILE_DESCRIPTOR_KEY, is_file_descriptor,
)

BUNDLE_PROFILE = "profile/"
BUNDLE_VERSION = 1


def _read_json_manifest(archive):
    try:
        return json.loads(
            archive.read(MANIFEST_MEMBER).decode("utf-8") or "{}")
    except (KeyError, ValueError):
        return {}


def _json_bytes(value):
    return json.dumps(value, indent=4).encode("utf-8")


def _profile_archive(name, token):
    """A temporary ``.wsp`` path for one profile, or ``None``."""
    from isoxya.browser import profiles
    from isoxya.browser.profiles.names import wsp_filename

    handle, placeholder = tempfile.mkstemp(prefix=".wsp-bundle-")
    os.close(handle)
    path = os.path.join(os.path.dirname(placeholder),
                        wsp_filename(name, token))
    try:
        os.remove(placeholder)
    except OSError:
        pass
    try:
        profiles.export_to_file(name, token, path)
    except Exception:
        try:
            os.remove(path)
        except OSError:
            pass
        raise
    return path


def _referenced_blob_ids(data):
    """The flat file blob ids still referenced by a project."""
    referenced = set()

    def visit(value):
        if is_file_descriptor(value):
            blob_id = str(
                value[FILE_DESCRIPTOR_KEY].get("blob") or "").strip()
            if blob_id:
                referenced.add(blob_id)
        elif isinstance(value, dict):
            for item in value.values():
                visit(item)
        elif isinstance(value, list):
            for item in value:
                visit(item)

    visit(data)
    return referenced


def _copy_file_members(original, target, blob_ids):
    """Copy only referenced file members once, without recompressing them."""
    wanted = {f"{FILE_MEMBER_ROOT}/{blob_id}" for blob_id in blob_ids}
    infos = {}
    for info in original.infolist():
        if info.filename in wanted:
            infos[info.filename] = info
    files = []
    for name in sorted(infos):
        info = infos[name]
        copied = zipfile.ZipInfo(info.filename, info.date_time)
        copied.compress_type = zipfile.ZIP_STORED
        copied.external_attr = info.external_attr
        copied.internal_attr = info.internal_attr
        copied.create_system = info.create_system
        with original.open(info) as source, target.open(
                copied, "w", force_zip64=info.file_size > 2**31 - 1) as sink:
            shutil.copyfileobj(source, sink)
        files.append({
            "blob": name[len(FILE_MEMBER_ROOT) + 1:],
            "size": info.file_size,
        })
    return files


def _append_file_member(target, name, source):
    """Stream one existing file into an open bundle without loading it."""
    info = zipfile.ZipInfo.from_file(
        source, name, strict_timestamps=False)
    info.compress_type = zipfile.ZIP_STORED
    with open(source, "rb") as handle, target.open(
            info, "w", force_zip64=info.file_size > 2**31 - 1) as sink:
        shutil.copyfileobj(handle, sink)


def _append_extras(target, profile_path, manifest):
    """Add the optional browser profile to an open bundle."""
    if profile_path is not None:
        filename = os.path.basename(profile_path)
        _append_file_member(
            target, BUNDLE_PROFILE + filename, profile_path)
        manifest["profile"] = filename


def export_bundle(source, destination, profile=None, include_chat=True,
                  include_browser_session=True, include_run_history=True):
    """Write a clean zip bundle with the project and the optional profile.

    ``profile`` is an optional ``(name, token)`` pair for the browser profile
    archive.  ``include_chat`` controls whether the project's AI conversation
    is copied into the bundle.  ``include_browser_session`` controls whether
    the project's open browser tab URLs are kept in the exported project.
    ``include_run_history`` controls whether the last execution journal and
    run report stored in the project travel with the export.

    Every export rewrites the archive cleanly: older shadowed metadata,
    excluded extras and unreferenced file members are omitted, while the
    current project and its referenced file members are copied once.
    """
    source = os.path.abspath(str(source or ""))
    destination = str(destination or "")
    if not destination.lower().endswith(".isy"):
        destination += ".isy"
    if not os.path.isfile(source):
        raise ValueError("The project file does not exist.")
    if not is_archive(source):
        raise ValueError("The project file is not a Isoxya archive.")
    if os.path.abspath(destination) == source:
        raise ValueError(
            "Export to a different file; a project cannot be exported over "
            "itself.")

    with zipfile.ZipFile(source) as original:
        old = _read_json_manifest(original)
    project_data = read_project_json(source)
    embedded_chat = project_data.pop("chat", [])
    embedded_run = project_data.pop("run_history", None)
    has_browser_session = "browser_session" in project_data
    if not include_browser_session:
        project_data.pop("browser_session", None)
    has_browser_session = bool(
        include_browser_session and has_browser_session)
    chat = []
    if include_chat:
        chat = read_project_chat(source)
        if not chat and isinstance(embedded_chat, list):
            chat = embedded_chat
    run_history = {}
    if include_run_history:
        run_history = read_project_run_history(source)
        if not run_history and embedded_run is not None:
            run_history = normalize_run_history(embedded_run)

    managed = {
        "format", "version", "schema_version", "created", "files",
        "project", "profile", "bundle", "has_chat", "chat_sha256",
        "has_browser_session", "has_run_history", "run_sha256",
    }
    manifest = {
        key: value for key, value in old.items()
        if key not in managed
    }
    manifest.update({
        "format": ARCHIVE_FORMAT,
        "version": ARCHIVE_VERSION,
        "schema_version": project_data.get("schema_version"),
        "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "project": os.path.basename(source),
        "profile": None,
        "bundle": {"version": BUNDLE_VERSION},
        "has_chat": bool(chat) if include_chat else False,
        "has_browser_session": has_browser_session,
    })

    profile_path = _profile_archive(*profile) if profile else None
    temporary = destination + ".tmp-export"
    try:
        with zipfile.ZipFile(
                temporary, "w", zipfile.ZIP_DEFLATED) as target:
            target.writestr(
                PROJECT_MEMBER, _json_bytes(project_data),
                compress_type=zipfile.ZIP_DEFLATED)
            chat_digest = ""
            if include_chat:
                chat_digest = write_chat_member(target, chat)
            run_digest = write_run_member(target, run_history)
            with zipfile.ZipFile(source) as original:
                manifest["files"] = _copy_file_members(
                    original, target, _referenced_blob_ids(project_data))
            if chat_digest:
                manifest["chat_sha256"] = chat_digest
            manifest["has_run_history"] = bool(run_digest)
            if run_digest:
                manifest["run_sha256"] = run_digest
            _append_extras(target, profile_path, manifest)
            target.writestr(
                MANIFEST_MEMBER,
                json.dumps(manifest, indent=2).encode("utf-8"),
                compress_type=zipfile.ZIP_DEFLATED)
        with open(temporary, "rb+") as handle:
            os.fsync(handle.fileno())
        os.replace(temporary, destination)
    except Exception:
        try:
            os.remove(temporary)
        except OSError:
            pass
        raise
    finally:
        if profile_path is not None:
            try:
                os.remove(profile_path)
            except OSError:
                pass
    return destination

def export_profile_bundle(name, token, destination):
    """Write one browser profile as a profile-only ``.isy`` bundle.

    The profile is snapshotted into its normal ``.wsp`` archive and stored as
    the bundle's only payload member.  Internal storage stays unchanged; this
    function only changes the exchange container.
    """
    destination = str(destination or "")
    if not destination.lower().endswith(".isy"):
        destination += ".isy"
    destination = os.path.abspath(destination)
    parent = os.path.dirname(destination)
    if not os.path.isdir(parent):
        raise ValueError(f"The folder {parent} does not exist.")

    profile_path = _profile_archive(name, token)
    filename = os.path.basename(profile_path)
    manifest = {
        "format": ARCHIVE_FORMAT,
        "version": ARCHIVE_VERSION,
        "kind": "profile",
        "project": None,
        "profile": filename,
        "bundle": {"version": BUNDLE_VERSION},
    }
    temporary = destination + ".tmp-export"
    try:
        with zipfile.ZipFile(
                temporary, "w", zipfile.ZIP_DEFLATED) as target:
            _append_file_member(
                target, BUNDLE_PROFILE + filename, profile_path)
            target.writestr(
                MANIFEST_MEMBER,
                json.dumps(manifest, indent=2).encode("utf-8"),
                compress_type=zipfile.ZIP_DEFLATED)
        os.replace(temporary, destination)
    except Exception:
        try:
            os.remove(temporary)
        except OSError:
            pass
        raise
    finally:
        try:
            os.remove(profile_path)
        except OSError:
            pass
    return destination


def bundle_profile_members(path):
    """The profile member names in a bundle."""
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
    except (OSError, zipfile.BadZipFile):
        return []
    return [name for name in names
            if name.startswith(BUNDLE_PROFILE)
            and name.lower().endswith(".wsp")]


def _profile_member_token(path, member):
    """Read the browser token stored inside an embedded profile archive."""
    try:
        with zipfile.ZipFile(path) as archive:
            data = archive.read(member)
        with zipfile.ZipFile(io.BytesIO(data)) as profile_archive:
            manifest = json.loads(
                profile_archive.read("manifest.json").decode("utf-8"))
        token = str((manifest or {}).get("browser") or "").strip().lower()
        return token or None
    except (KeyError, OSError, ValueError, zipfile.BadZipFile):
        return None


def bundle_profile(path):
    """Metadata for the first browser profile embedded in a bundle, or None."""
    members = bundle_profile_members(path)
    if not members:
        return None
    from isoxya.browser.profiles.names import parse_wsp_filename

    member = members[0]
    name, token = parse_wsp_filename(os.path.basename(member))
    return {
        "member": member,
        "name": name or "Default",
        "token": token or _profile_member_token(path, member),
    }


def _rewrite_project(path, profile_renames=None):
    """Rewrite profile references in an imported project."""
    if not profile_renames:
        return
    from isoxya.projects.core import load_app_state, save_app_state
    from isoxya.settings.defaults import (
        DEFAULT_VARIABLES, DEFAULT_PROJECT_CONFIG,
    )

    (actions, variables, config, locked, chat, ai_run, ai_mode,
     inputs, outputs, subflow_inputs, subflow_description,
     subflow_input_descriptions, subflow_tab_mode,
     subflow_tab_profile, subflow_resolution, local_subflows, extension,
     browser_session, run_history) = load_app_state(
        path, DEFAULT_VARIABLES, DEFAULT_PROJECT_CONFIG,
        include_run=True, include_mode=True, include_project=True,
        include_subflow_inputs=True,
        include_subflow_description=True,
        include_subflow_input_descriptions=True,
        include_subflow_tab=True, include_subflow_resolution=True,
        include_local_subflows=True,
        include_extension=True, include_browser_session=True,
        include_run_history=True)
    changed = False
    folded_profiles = {str(key).lower(): value
                       for key, value in (profile_renames or {}).items()}
    for key in ("profile", "builtin_profile"):
        current_profile = str(config.get(key) or "")
        replacement = folded_profiles.get(current_profile.lower())
        if replacement:
            config[key] = replacement
            changed = True
    if subflow_tab_profile:
        replacement = folded_profiles.get(str(subflow_tab_profile).lower())
        if replacement:
            subflow_tab_profile = replacement
            changed = True
    for record in local_subflows or []:
        old_profile = str(record.get("subflow_tab_profile") or "")
        replacement = folded_profiles.get(old_profile.lower())
        if replacement:
            record["subflow_tab_profile"] = replacement
            changed = True
    if not changed:
        return
    save_app_state(
        path, actions, variables, config, locked=locked, chat=chat,
        ai_run=ai_run, ai_mode=ai_mode,
        project_inputs=inputs, project_outputs=outputs,
        subflow_inputs=subflow_inputs,
        subflow_description=subflow_description,
        subflow_input_descriptions=subflow_input_descriptions,
        subflow_tab_mode=subflow_tab_mode,
        subflow_tab_profile=subflow_tab_profile,
        subflow_resolution=subflow_resolution,
        local_subflows=local_subflows, extension=extension,
        browser_session=browser_session, run_history=run_history)


def install_bundle_extras(path, project_path=None, install_profile=True):
    """Import a bundle's browser profile.

    ``install_profile`` may be false when the caller asked the user to choose
    an existing profile instead of importing the embedded one.
    """
    profile_names = bundle_profile_members(path)
    installed = {"profile": None}
    if not (install_profile and profile_names):
        return installed
    profile_renamed = {}
    with tempfile.TemporaryDirectory(prefix="isoxya-bundle-") as work:
        with zipfile.ZipFile(path) as archive:
            for name in profile_names:
                destination = os.path.join(work, os.path.basename(name))
                with archive.open(name) as source, open(destination, "wb") as target:
                    shutil.copyfileobj(source, target)
                from isoxya.browser import profiles
                from isoxya.browser.profiles.names import parse_wsp_filename
                record = profiles.import_from_file(destination)
                installed["profile"] = record
                original = parse_wsp_filename(
                    os.path.basename(name))[0]
                if original and record.get("name") != original:
                    profile_renamed[original] = record.get("name")
    if profile_renamed and project_path:
        _rewrite_project(project_path, profile_renamed)
    return installed


def import_profile_bundle(path):
    """Import the browser profile embedded in a ``.isy`` bundle.

    The bundle may be a profile-only exchange file or a project bundle that
    carries a profile.
    """
    path = os.path.abspath(str(path or ""))
    if not os.path.isfile(path):
        raise ValueError("File not found.")
    profile_names = bundle_profile_members(path)
    if not profile_names:
        raise ValueError("This Isoxya file contains no browser profile.")
    installed = install_bundle_extras(path, install_profile=True)
    record = installed.get("profile")
    if not record:
        raise ValueError("The browser profile could not be imported.")
    return record


def set_project_profile(path, profile_name, replace_profile=None):
    """Rewrite a project's saved browser-profile selection.

    The built-in browser is the only backend, so the profile is always stored
    under ``builtin_profile``.  ``replace_profile`` names the bundle's
    embedded profile being replaced: a subflow call tab that referenced it
    is pointed at the chosen installed profile too, so the subflow does not
    fall back to Default when it is called.
    """
    name = str(profile_name or "").strip()
    if not name:
        raise ValueError("Choose a browser profile.")
    from isoxya.projects.core import load_app_state, save_app_state
    from isoxya.settings.defaults import (
        DEFAULT_VARIABLES, DEFAULT_PROJECT_CONFIG,
    )

    (actions, variables, config, locked, chat, ai_run, ai_mode,
     inputs, outputs, subflow_inputs, subflow_description,
     subflow_input_descriptions, subflow_tab_mode,
     subflow_tab_profile, subflow_resolution, local_subflows, extension,
     browser_session, run_history) = load_app_state(
        path, DEFAULT_VARIABLES, DEFAULT_PROJECT_CONFIG,
        include_run=True, include_mode=True, include_project=True,
        include_subflow_inputs=True,
        include_subflow_description=True,
        include_subflow_input_descriptions=True,
        include_subflow_tab=True, include_subflow_resolution=True,
        include_local_subflows=True,
        include_extension=True, include_browser_session=True,
        include_run_history=True)
    old_profile = str(config.get("builtin_profile") or "").strip()
    replaced = str(replace_profile or old_profile or "").strip()
    changed = False
    if old_profile != name:
        config["builtin_profile"] = name
        changed = True
    if (replaced and subflow_tab_profile
            and str(subflow_tab_profile).strip().casefold()
            == replaced.casefold()):
        subflow_tab_profile = name
        changed = True
    for record in local_subflows or []:
        old = str(record.get("subflow_tab_profile") or "").strip()
        if replaced and old.casefold() == replaced.casefold():
            record["subflow_tab_profile"] = name
            changed = True
    if not changed:
        return False
    if not save_app_state(
            path, actions, variables, config, locked=locked, chat=chat,
            ai_run=ai_run, ai_mode=ai_mode,
            project_inputs=inputs, project_outputs=outputs,
            subflow_inputs=subflow_inputs,
            subflow_description=subflow_description,
            subflow_input_descriptions=subflow_input_descriptions,
            subflow_tab_mode=subflow_tab_mode,
            subflow_tab_profile=subflow_tab_profile,
            subflow_resolution=subflow_resolution,
            local_subflows=local_subflows, extension=extension,
            browser_session=browser_session, run_history=run_history):
        raise ValueError("The project's profile selection could not be saved.")
    return True


__all__ = [
    "BUNDLE_PROFILE", "BUNDLE_VERSION",
    "bundle_profile", "bundle_profile_members", "export_bundle",
    "export_profile_bundle", "import_profile_bundle",
    "install_bundle_extras", "set_project_profile",
]
