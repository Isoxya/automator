# -*- coding: utf-8 -*-
"""Redacted, bounded snapshots for run-journal observability.

The durable recovery fields in the run journal stay exact so a crashed run
can resume.  These helpers build the separate copies shown in the Run Journal
and exposed to the AI: values are redacted, large containers and long strings
are cut to a fixed budget, and browser state is only a structural summary
(plus an optional bounded DOM excerpt on failure).
"""

import json
import math
import time
import urllib.parse

from isoxya.secrets import (
    REDACTED, is_secret_name, redact_text, redact_value,
)
from isoxya.secrets.values import is_secret
from isoxya.variables import FileValue

ACTION_OUTPUT_MAX_ITEMS = 20
ACTION_OUTPUT_MAX_CHARS = 400
ACTION_OUTPUT_MAX_BYTES = 4000
ACTION_OUTPUT_BUDGET_CHARS = 800

VARIABLE_VALUE_MAX_CHARS = 1000
VARIABLE_MAX_ITEMS = 100
VARIABLE_MAX_BYTES = 16000
VARIABLE_VALUE_BUDGET_CHARS = 2000

BROWSER_MAX_URL = 800
BROWSER_MAX_TITLE = 300
BROWSER_MAX_TABS = 20
BROWSER_MAX_FRAME = 20
BROWSER_MAX_EXCERPT = 4000

_NESTED_MAX_DEPTH = 4
_NESTED_MAX_ITEMS = 10
_TRUNCATED_MARKER = "… [truncated]"


def _cut_text(text, limit, budget):
    if not isinstance(text, str):
        text = str(text)
    if not text:
        return text
    allowed = min(max(0, int(limit)), max(0, budget[0]))
    budget[0] = max(0, budget[0] - min(len(text), max(1, allowed)))
    if len(text) <= allowed:
        return text
    if allowed <= 1:
        return _TRUNCATED_MARKER
    return text[:allowed] + f"… [truncated, {len(text)} chars]"


def _bounded_value(value, key=None, depth=0, max_chars=400, budget=None):
    """A redacted, JSON-safe copy of one value within a size budget."""
    if budget is None:
        budget = [max_chars * 2]
    if key is not None and is_secret_name(str(key)):
        return REDACTED
    if is_secret(value):
        return REDACTED
    if isinstance(value, FileValue):
        value = value.to_descriptor()
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else str(value)
    if isinstance(value, str):
        return _cut_text(redact_text(value), max_chars, budget)
    if isinstance(value, dict):
        if budget[0] <= 0:
            return _TRUNCATED_MARKER
        if depth >= _NESTED_MAX_DEPTH:
            return f"[{len(value)} keys]"
        result = {}
        shown = 0
        for raw_key, item in value.items():
            if shown >= _NESTED_MAX_ITEMS or budget[0] <= 0:
                result["…"] = f"{max(0, len(value) - shown)} more keys"
                break
            name = str(raw_key)
            if is_secret_name(name):
                result[name] = REDACTED
            else:
                result[name] = _bounded_value(
                    item, None, depth + 1, max_chars, budget)
            shown += 1
        return result
    if isinstance(value, (list, tuple)):
        if budget[0] <= 0:
            return _TRUNCATED_MARKER
        if depth >= _NESTED_MAX_DEPTH:
            return f"[{len(value)} items]"
        result = []
        for index, item in enumerate(value):
            if index >= _NESTED_MAX_ITEMS or budget[0] <= 0:
                result.append(f"… {max(0, len(value) - index)} more items")
                break
            result.append(_bounded_value(
                item, None, depth + 1, max_chars, budget))
        return result
    try:
        redacted = redact_value(value)
    except Exception:
        redacted = str(value)
    if redacted is value or type(redacted) not in (
            str, int, float, bool, dict, list, type(None)):
        redacted = str(redacted)
    if isinstance(redacted, (dict, list)):
        return _bounded_value(
            redacted, None, depth + 1, max_chars, budget)
    return _bounded_value(redacted, None, depth, max_chars, budget)


def _json_size(value):
    try:
        text = json.dumps(value, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        return 200
    return len(text.encode("utf-8"))


def _bounded_mapping(mapping, *, max_items, max_chars, max_bytes,
                     value_budget):
    items = {}
    total = len(mapping)
    used = 0
    for raw_name, value in mapping.items():
        if len(items) >= max_items:
            break
        name = str(raw_name)
        if is_secret_name(name):
            safe = REDACTED
        else:
            safe = _bounded_value(
                value, None, 0, max_chars, [value_budget])
        size = _json_size({name: safe}) + 2
        if items and used + size > max_bytes:
            break
        items[name] = safe
        used += size
    return items, total, len(items) < total


def _values_equal(left, right):
    if left is right:
        return True
    try:
        result = left == right
        return result if isinstance(result, bool) else bool(result)
    except Exception:
        return False


def action_outputs(before, after):
    """Return ``(outputs, total)`` for variables an action created/changed."""
    if not isinstance(before, dict) or not isinstance(after, dict):
        return {}, 0
    changed = {}
    for name, value in after.items():
        if name in before and _values_equal(before[name], value):
            continue
        changed[name] = value
    items, total, _truncated = _bounded_mapping(
        changed,
        max_items=ACTION_OUTPUT_MAX_ITEMS,
        max_chars=ACTION_OUTPUT_MAX_CHARS,
        max_bytes=ACTION_OUTPUT_MAX_BYTES,
        value_budget=ACTION_OUTPUT_BUDGET_CHARS,
    )
    return items, total


def bounded_variables(variables):
    """A redacted, bounded copy of a variable mapping for the final snapshot."""
    mapping = variables if isinstance(variables, dict) else {}
    items, total, truncated = _bounded_mapping(
        mapping,
        max_items=VARIABLE_MAX_ITEMS,
        max_chars=VARIABLE_VALUE_MAX_CHARS,
        max_bytes=VARIABLE_MAX_BYTES,
        value_budget=VARIABLE_VALUE_BUDGET_CHARS,
    )
    return {
        "total": total,
        "returned": len(items),
        "truncated": truncated,
        "items": items,
    }


def _safe_url(url):
    text = redact_text(str(url or ""))
    if not text:
        return ""
    try:
        parts = urllib.parse.urlsplit(text)
        netloc = parts.netloc
        if "@" in netloc:
            host = netloc.rsplit("@", 1)[1]
            netloc = f"{REDACTED}@{host}"
        query = parts.query
        if query:
            pairs = []
            for name, value in urllib.parse.parse_qsl(
                    query, keep_blank_values=True):
                pairs.append((
                    name,
                    REDACTED if is_secret_name(name) else redact_text(value),
                ))
            query = urllib.parse.urlencode(pairs, doseq=True)
        text = urllib.parse.urlunsplit(
            (parts.scheme, netloc, parts.path, query, parts.fragment))
    except Exception:
        text = redact_text(text)
    if len(text) > BROWSER_MAX_URL:
        return text[:BROWSER_MAX_URL] + (
            f"… [truncated, {len(text)} chars]")
    return text


def _safe_short(value, limit=200):
    return _cut_text(
        redact_text(str(value or "")), limit, [limit])


def _legacy_driver_state(driver):
    state = {"available": True}
    handles = None
    try:
        handles = list(driver.window_handles)
    except Exception as exc:
        state["error"] = f"window list failed: {exc}"
    if handles is not None:
        state["window_count"] = len(handles)
        state["tabs"] = [
            {"handle": str(handle)} for handle in handles[:BROWSER_MAX_TABS]
        ]
    for attribute, key in (
            ("current_window_handle", "current_window"),
            ("current_url", "current_url"),
            ("title", "title")):
        try:
            state[key] = getattr(driver, attribute)
        except Exception:
            pass
    frame_path = getattr(driver, "_frame_path", None)
    if isinstance(frame_path, (list, tuple)):
        state["frame_path"] = list(frame_path[:BROWSER_MAX_FRAME])
    backend = "cdp" if getattr(driver, "IS_CDP", False) else (
        "builtin" if getattr(driver, "IS_BUILTIN", False) else "")
    if backend:
        state["backend"] = backend
    return state


def _sanitize_browser_state(raw):
    if not isinstance(raw, dict):
        raw = {}
    state = {"available": bool(raw.get("available", False))}
    backend = raw.get("backend")
    if backend:
        state["backend"] = _safe_short(backend, 80)
    if raw.get("error"):
        state["error"] = _safe_short(raw.get("error"), 300)
    try:
        if raw.get("window_count") is not None:
            state["window_count"] = max(0, int(raw.get("window_count")))
    except (TypeError, ValueError):
        pass
    if raw.get("current_window") not in (None, ""):
        state["current_window"] = _safe_short(raw.get("current_window"), 120)
    if raw.get("current_url"):
        state["current_url"] = _safe_url(raw.get("current_url"))
    if raw.get("title"):
        state["title"] = _cut_text(
            redact_text(str(raw.get("title"))),
            BROWSER_MAX_TITLE, [BROWSER_MAX_TITLE])
    tabs = raw.get("tabs")
    if isinstance(tabs, list):
        safe_tabs = []
        for tab in tabs[:BROWSER_MAX_TABS]:
            if not isinstance(tab, dict):
                continue
            item = {}
            if tab.get("handle") not in (None, ""):
                item["handle"] = _safe_short(tab.get("handle"), 120)
            if tab.get("url"):
                item["url"] = _safe_url(tab.get("url"))
            if tab.get("title"):
                item["title"] = _cut_text(
                    redact_text(str(tab.get("title"))),
                    BROWSER_MAX_TITLE, [BROWSER_MAX_TITLE])
            safe_tabs.append(item)
        state["tabs"] = safe_tabs
        if not raw.get("window_count") and not raw.get("tabs_truncated"):
            state.setdefault("window_count", len(tabs))
        if len(tabs) > BROWSER_MAX_TABS:
            state["tabs_truncated"] = True
    frame_path = raw.get("frame_path")
    if isinstance(frame_path, (list, tuple)):
        state["frame_path"] = [
            _bounded_value(item, None, 0, 120, [240])
            for item in list(frame_path)[:BROWSER_MAX_FRAME]
        ]
        if len(frame_path) > BROWSER_MAX_FRAME:
            state["frame_truncated"] = True
    return state


def browser_state_snapshot(driver, include_excerpt=False):
    """Capture a small, redacted browser summary, with no raw page dump."""
    captured_at = time.time()
    if driver is None:
        return {
            "captured_at": captured_at,
            "available": False,
        }
    raw = None
    snapshot_method = getattr(driver, "snapshot_state", None)
    if callable(snapshot_method):
        try:
            raw = snapshot_method()
        except Exception as exc:
            raw = {"available": False, "error": f"snapshot failed: {exc}"}
    if not isinstance(raw, dict):
        try:
            raw = _legacy_driver_state(driver)
        except Exception as exc:
            raw = {"available": False, "error": f"snapshot failed: {exc}"}
    state = _sanitize_browser_state(raw)
    state["captured_at"] = captured_at
    if include_excerpt and state.get("available"):
        try:
            source = str(getattr(driver, "page_source", "") or "")
            state["dom_truncated"] = len(source) > BROWSER_MAX_EXCERPT
            state["dom_excerpt"] = _cut_text(
                redact_text(source), BROWSER_MAX_EXCERPT,
                [BROWSER_MAX_EXCERPT])
        except Exception as exc:
            state["dom_capture_error"] = _safe_short(exc, 200)
    return state


def record_final_snapshot(journal, variables, driver=None, status=None):
    """Record the terminal variable/browser snapshots without stopping a run."""
    if journal is None:
        return False
    status = str(status or "")
    try:
        browser = browser_state_snapshot(
            driver, include_excerpt=(status == "failed"))
        journal.record_final_state(variables, browser, status=status)
        return True
    except Exception as exc:
        print(f"Could not record the final run snapshot: {exc}")
        return False
