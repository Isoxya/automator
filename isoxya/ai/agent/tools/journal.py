# -*- coding: utf-8 -*-
"""The read-only execution journal tool for the AI agent."""

import json
import time

from isoxya.ai.agent.tools.common import ToolError

_JOURNAL_ENTRY_LIMIT = 100
_JOURNAL_ENTRY_MAX = 1000
_JOURNAL_ENTRY_BYTES = 7000
_JOURNAL_VARIABLE_LIMIT = 25
_JOURNAL_VARIABLE_MAX = 100
_JOURNAL_SECTIONS = ("timeline", "variables", "browser")
_JOURNAL_TERMINAL_STATUSES = ("success", "failed", "stopped")


def _manager_journal(window):
    """A finished Project Manager run for the window's project, if any."""
    path = getattr(window, "state_file_path", None)
    if not path:
        return None
    try:
        from isoxya.runs.registry import RunRegistry
        registry = getattr(RunRegistry, "_shared", None)
        if registry is None:
            return None
        session = registry.last_result(path)
        journal = getattr(session, "run_journal", None)
        if journal is None:
            return None
        data = journal.view_snapshot()
    except Exception:
        return None
    return data if isinstance(data, dict) and data.get("status") else None


def _journal_snapshot(window):
    """The most recent compact journal, live, restored or from Manager."""
    candidates = []
    journal = getattr(window, "run_journal", None)
    if journal is not None:
        try:
            data = journal.view_snapshot()
        except Exception:
            data = None
        if isinstance(data, dict) and data.get("status"):
            candidates.append(data)
    snapshot = getattr(window, "_journal_view_snapshot", None)
    if isinstance(snapshot, dict) and snapshot.get("status"):
        candidates.append(snapshot)
    manager = _manager_journal(window)
    if manager is not None:
        candidates.append(manager)
    if not candidates:
        return {}

    def updated_at(data):
        try:
            return float(data.get("updated_at") or 0)
        except (TypeError, ValueError):
            return 0.0

    return max(candidates, key=updated_at)


def _journal_int(value, default=0, minimum=None):
    try:
        number = int(value)
    except (TypeError, ValueError):
        number = default
    return max(minimum, number) if minimum is not None else number


def _journal_entry_depth(entry, path):
    try:
        return max(0, int(entry.get("depth")))
    except (TypeError, ValueError):
        return path.count(".")


def _journal_path_order(entry):
    parts = []
    for part in str(entry.get("path") or "").split("."):
        try:
            parts.append(int(part))
        except ValueError:
            parts.append(-1)
    return tuple(parts)


def _journal_time_text(value):
    try:
        stamp = float(value)
    except (TypeError, ValueError):
        return str(value or "")
    if stamp <= 0:
        return ""
    try:
        return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(stamp))
    except (OSError, OverflowError, ValueError):
        return str(value)


def _journal_limit(value, default, maximum):
    try:
        number = int(value)
    except (TypeError, ValueError):
        number = default
    return max(1, min(maximum, number))


def _journal_final_state_summary(data):
    variables = data.get("final_variables")
    browser = data.get("browser_state")
    summary = {}
    if isinstance(variables, dict):
        items = variables.get("items")
        items = items if isinstance(items, dict) else {}
        summary["variables"] = {
            "recorded": True,
            "total": _journal_int(variables.get("total"), len(items), 0),
            "stored": len(items),
            "truncated": bool(variables.get("truncated", False)),
        }
    else:
        summary["variables"] = {"recorded": False}
    if isinstance(browser, dict):
        summary["browser"] = {
            "recorded": True,
            "available": bool(browser.get("available", False)),
            "window_count": _journal_int(browser.get("window_count"), 0, 0),
            "current_url": str(browser.get("current_url") or ""),
            "title": str(browser.get("title") or ""),
            "has_dom_excerpt": bool(browser.get("dom_excerpt")),
        }
    else:
        summary["browser"] = {"recorded": False}
    return summary


def _journal_variables_section(data, status, arguments):
    variables = data.get("final_variables")
    if not isinstance(variables, dict):
        raise ToolError(
            "This run did not record a final variable snapshot.")
    try:
        offset = max(0, int(arguments.get("offset") or 0))
    except (TypeError, ValueError):
        offset = 0
    limit = _journal_limit(
        arguments.get("limit"), _JOURNAL_VARIABLE_LIMIT,
        _JOURNAL_VARIABLE_MAX)
    items = variables.get("items")
    items = items if isinstance(items, dict) else {}
    ordered = list(items.items())
    page = ordered[offset:offset + limit]
    next_offset = offset + len(page)
    stored = len(ordered)
    result = {
        "run_id": str(data.get("run_id") or ""),
        "status": status,
        "section": "variables",
        "captured_at": _journal_time_text(variables.get("captured_at")),
        "total_variables": _journal_int(
            variables.get("total"), stored, 0),
        "stored_variables": stored,
        "offset": offset,
        "returned_variables": len(page),
        "variables": {str(name): value for name, value in page},
        "truncated": (
            next_offset < stored or bool(variables.get("truncated", False))),
        "snapshot_truncated": bool(variables.get("truncated", False)),
    }
    if next_offset < stored:
        result["next_offset"] = next_offset
    return result


def _journal_browser_section(data, status):
    browser = data.get("browser_state")
    if not isinstance(browser, dict):
        raise ToolError(
            "This run did not record a final browser snapshot.")
    return {
        "run_id": str(data.get("run_id") or ""),
        "status": status,
        "section": "browser",
        "captured_at": _journal_time_text(browser.get("captured_at")),
        "browser": browser,
    }


def _execution_journal(window, arguments):
    """The timeline of the most recent finished run, plus final snapshots."""
    data = _journal_snapshot(window)
    status = str(data.get("status") or "").strip().lower()
    if not data or not status:
        raise ToolError(
            "No execution journal is available yet. Run the project first.")
    if status not in _JOURNAL_TERMINAL_STATUSES:
        if status == "running":
            raise ToolError(
                "The project is still running. Read the execution journal "
                "after the run finishes.")
        raise ToolError(
            f"The last execution journal has an unknown status: {status}.")
    section = str(arguments.get("section") or "timeline").strip().lower()
    if section not in _JOURNAL_SECTIONS:
        raise ToolError(
            "Unknown run_log section. Use timeline, variables, or browser.")
    if section == "variables":
        return _journal_variables_section(data, status, arguments)
    if section == "browser":
        return _journal_browser_section(data, status)

    try:
        offset = max(0, int(arguments.get("offset") or 0))
    except (TypeError, ValueError):
        offset = 0
    limit = _journal_limit(
        arguments.get("limit"), _JOURNAL_ENTRY_LIMIT, _JOURNAL_ENTRY_MAX)

    completed = data.get("completed")
    completed = completed if isinstance(completed, list) else []
    entries = []
    seen = set()
    for entry in completed:
        if not isinstance(entry, dict):
            continue
        path = str(entry.get("path") or entry.get("index") or "").strip()
        if not path or path in seen:
            continue
        seen.add(path)
        try:
            index = int(entry.get("index"))
        except (TypeError, ValueError):
            index = None
        item = {
            "index": index,
            "path": path,
            "depth": _journal_entry_depth(entry, path),
            "parent": str(entry.get("parent") or ""),
            "name": str(entry.get("name") or ""),
            "state": "skipped" if entry.get("skipped") else "completed",
            "attempt": _journal_int(entry.get("attempt"), 1, 1),
        }
        outputs = entry.get("outputs")
        if isinstance(outputs, dict) and outputs:
            item["outputs"] = outputs
            if entry.get("outputs_truncated"):
                item["outputs_truncated"] = True
                item["outputs_total"] = _journal_int(
                    entry.get("outputs_total"), len(outputs), len(outputs))
        entries.append(item)

    failed_index = data.get("failed_index")
    try:
        failed_index = (int(failed_index)
                        if failed_index is not None else None)
    except (TypeError, ValueError):
        failed_index = None
    failed_action = data.get("failed_action")
    failed_action = failed_action if isinstance(failed_action, dict) else {}
    error = data.get("error")
    error = error if isinstance(error, dict) else {}
    failed_path = str(
        data.get("failed_path") or failed_action.get("path") or "").strip()
    if not failed_path and failed_index is not None:
        failed_path = str(failed_index)

    failure = None
    if failed_path or failed_index is not None:
        failure = {
            "index": failed_index,
            "path": failed_path,
            "name": str(failed_action.get("name") or ""),
            "error": {
                "code": str(error.get("code") or ""),
                "message": str(error.get("message") or ""),
                "path": str(error.get("path") or ""),
                "retryable": bool(error.get("retryable", False)),
                "details": (error.get("details")
                            if isinstance(error.get("details"), dict)
                            else {}),
            },
        }
        if failed_path:
            existing = next(
                (item for item in entries if item["path"] == failed_path),
                None)
            if existing is None:
                entries.append({
                    "index": failed_index,
                    "path": failed_path,
                    "depth": _journal_entry_depth(failed_action, failed_path),
                    "parent": str(failed_action.get("parent") or ""),
                    "name": str(failed_action.get("name") or ""),
                    "state": "failed",
                    "attempt": _journal_int(
                        failed_action.get("attempt"), 1, 1),
                    "error": str(error.get("message") or ""),
                })
            else:
                existing["state"] = "failed"
                existing["error"] = str(error.get("message") or "")
                if failed_index is not None:
                    existing["index"] = failed_index

    entries.sort(key=_journal_path_order)
    total_entries = len(entries)
    page = entries[offset:offset + limit]
    packed = []
    used = 0
    for entry in page:
        try:
            size = len(json.dumps(
                entry, ensure_ascii=False, default=str)) + 2
        except (TypeError, ValueError):
            size = 200
        if packed and used + size > _JOURNAL_ENTRY_BYTES:
            break
        packed.append(entry)
        used += size

    next_offset = offset + len(packed)
    result = {
        "run_id": str(data.get("run_id") or ""),
        "status": status,
        "started_at": _journal_time_text(data.get("started_at")),
        "updated_at": _journal_time_text(data.get("updated_at")),
        "duration_seconds": None,
        "action_count": _journal_int(data.get("action_count"), 0, 0),
        "next_index": _journal_int(data.get("next_index"), 0, 0),
        "completed_entries": sum(
            1 for entry in entries if entry["state"] == "completed"),
        "skipped_count": _journal_int(data.get("skipped_count"), 0, 0),
        "entries": packed,
        "offset": offset,
        "returned_entries": len(packed),
        "total_entries": total_entries,
        "truncated": next_offset < total_entries,
        "final_state": _journal_final_state_summary(data),
        "hint": (
            "Dotted paths such as 0.1 are nested actions. Read failure "
            "first for a failed run, then use project and inspect to read "
            "the current project. Use section='variables' (paged with "
            "offset/limit) or section='browser' for the final snapshots."
        ),
    }
    try:
        started = float(data.get("started_at"))
        updated = float(data.get("updated_at"))
        if started > 0 and updated >= started:
            result["duration_seconds"] = round(updated - started, 3)
    except (TypeError, ValueError):
        pass
    if next_offset < total_entries:
        result["next_offset"] = next_offset
    if failure is not None:
        result["failure"] = failure
    return result
