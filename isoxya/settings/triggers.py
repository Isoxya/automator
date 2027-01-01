# -*- coding: utf-8 -*-
"""Automatic-run triggers stored with a project.

A trigger is a plain dictionary inside ``webdriver_config["triggers"]``.  The
module is headless: the Configure form, the command palette, the run service
and project loading all use the same normalization here so their rules cannot
drift.
"""

import json
import os
import re
from isoxya.i18n import _

TRIGGER_INTERVAL = "interval"
TRIGGER_DAILY = "daily"
TRIGGER_FILE_CHANGE = "file_change"
TRIGGER_APP_START = "app_start"
TRIGGER_WEBHOOK = "webhook"

TRIGGER_KINDS = (
    TRIGGER_INTERVAL, TRIGGER_DAILY, TRIGGER_FILE_CHANGE,
    TRIGGER_APP_START, TRIGGER_WEBHOOK,
)

TRIGGER_LABELS = {
    TRIGGER_INTERVAL: _("Interval"),
    TRIGGER_DAILY: _("Daily"),
    TRIGGER_FILE_CHANGE: _("File change"),
    TRIGGER_APP_START: _("Application start"),
    TRIGGER_WEBHOOK: _("Webhook"),
}

MAX_INTERVAL_MINUTES = 10080
MAX_DEBOUNCE_SECONDS = 3600
DEFAULT_FILE_DEBOUNCE_SECONDS = 2
DEFAULT_WEBHOOK_DEBOUNCE_SECONDS = 2
WEBHOOK_HOST = "127.0.0.1"
WEBHOOK_PATH_PREFIX = "/hooks/"
DEFAULT_WEBHOOK_PORT = 8765
MIN_WEBHOOK_PORT = 1024
MAX_WEBHOOK_PORT = 65535

_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
_WEBHOOK_SECRET_PATTERN = re.compile(r"^[A-Za-z0-9_-]{16,128}$")
_TIME_PATTERN = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")


class TriggerError(ValueError):
    """A trigger definition cannot be used."""


def _text(value, field, *, required=False):
    text = str(value or "").strip()
    if required and not text:
        raise TriggerError(_('{field} is required.').format(field=(field)))
    return text


def _boolean(value, field, default=False):
    if value is None:
        return bool(default)
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in ("true", "1", "yes", "on", "enable", "enabled"):
        return True
    if text in ("false", "0", "no", "off", "disable", "disabled"):
        return False
    raise TriggerError(_('{field} must be true or false.').format(field=(field)))


def _whole_number(value, field, minimum, maximum, default):
    if value is None or value == "":
        return int(default)
    if isinstance(value, bool):
        raise TriggerError(_('{field} must be a whole number.').format(field=(field)))
    if isinstance(value, float) and not value.is_integer():
        raise TriggerError(_('{field} must be a whole number.').format(field=(field)))
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise TriggerError(_('{field} must be a whole number.').format(field=(field))) from exc
    if not minimum <= number <= maximum:
        raise TriggerError(
            _('{field} must be between {minimum} and {maximum}.').format(field=(field), minimum=(minimum), maximum=(maximum)))
    return number


def _trigger_id(value):
    text = _text(value, _("Trigger id"), required=True)
    if not _ID_PATTERN.match(text):
        raise TriggerError(
            _("Trigger id must use letters, numbers, dashes or underscores."))
    return text


def _trigger_kind(value):
    kind = _text(value, _("Trigger type"), required=True)
    if kind not in TRIGGER_KINDS:
        raise TriggerError(
            _("Trigger type must be one of: {kinds}.").format(
                kinds=", ".join(TRIGGER_KINDS)))
    return kind


def _time_of_day(value):
    text = _text(value, _("Daily time"), required=True)
    match = _TIME_PATTERN.match(text)
    if not match:
        raise TriggerError(_("Daily time must use HH:MM in 24-hour time."))
    return f"{int(match.group(1)):02d}:{match.group(2)}"


def _weekdays(value):
    if value in (None, ""):
        return []
    if not isinstance(value, (list, tuple)):
        raise TriggerError(_("Weekdays must be a list of numbers from 0 to 6."))
    days = set()
    for item in value:
        if isinstance(item, bool):
            raise TriggerError(_("Weekdays must be numbers from 0 to 6."))
        if isinstance(item, float) and not item.is_integer():
            raise TriggerError(_("Weekdays must be numbers from 0 to 6."))
        try:
            day = int(item)
        except (TypeError, ValueError) as exc:
            raise TriggerError(
                _("Weekdays must be numbers from 0 to 6.")) from exc
        if not 0 <= day <= 6:
            raise TriggerError(_("Weekdays must be numbers from 0 to 6."))
        days.add(day)
    return sorted(days)


def _webhook_secret(value):
    text = _text(value, _("Webhook secret"), required=True)
    if not _WEBHOOK_SECRET_PATTERN.match(text):
        raise TriggerError(
            _("Webhook secret must use 16 to 128 letters, numbers, dashes or "
            "underscores."))
    return text


def new_webhook_secret():
    """A fresh URL-safe secret for one webhook trigger.

    ``os.urandom`` is used instead of the standard-library ``secrets`` module:
    packaged builds put the application package on ``sys.path``, where
    ``isoxya/secrets`` would shadow it.
    """
    return os.urandom(24).hex()


def new_trigger_id():
    """A stable, project-unique id generated when a trigger is added."""
    return "trigger-" + os.urandom(6).hex()


def new_trigger(kind):
    """A fresh, valid trigger of ``kind`` for the Configure editor."""
    kind = _trigger_kind(kind)
    trigger = {
        "id": new_trigger_id(),
        "kind": kind,
        "enabled": True,
    }
    if kind == TRIGGER_INTERVAL:
        trigger["every_minutes"] = 60
    elif kind == TRIGGER_DAILY:
        trigger["time"] = "08:00"
        trigger["weekdays"] = []
    elif kind == TRIGGER_FILE_CHANGE:
        trigger.update({
            "path": "", "pattern": "",
            "debounce_seconds": DEFAULT_FILE_DEBOUNCE_SECONDS,
            "enabled": False,
        })
    elif kind == TRIGGER_WEBHOOK:
        trigger.update({
            "secret": new_webhook_secret(),
            "debounce_seconds": DEFAULT_WEBHOOK_DEBOUNCE_SECONDS,
        })
    return normalize_trigger(trigger, strict=True)


def trigger_summary(trigger):
    """A one-line description for the Configure editor's trigger row."""
    trigger = trigger if isinstance(trigger, dict) else {}
    kind = trigger.get("kind")
    if kind == TRIGGER_INTERVAL:
        try:
            minutes = int(trigger.get("every_minutes") or 60)
        except (TypeError, ValueError):
            minutes = 60
        if minutes == 60:
            text = _("Every hour")
        elif minutes == 1440:
            text = _("Every day")
        elif minutes == 10080:
            text = _("Every week")
        else:
            text = _('Every {minutes} minutes').format(minutes=(minutes))
    elif kind == TRIGGER_DAILY:
        time = trigger.get("time") or "00:00"
        days = set()
        for item in trigger.get("weekdays") or []:
            try:
                day = int(item)
            except (TypeError, ValueError):
                continue
            if 0 <= day <= 6:
                days.add(day)
        days = sorted(days)
        if not days:
            text = _('Every day at {time}').format(time=(time))
        elif days == [0, 1, 2, 3, 4]:
            text = _('Weekdays at {time}').format(time=(time))
        else:
            names = (_("Mon"), _("Tue"), _("Wed"), _("Thu"), _("Fri"), _("Sat"), _("Sun"))
            text = _("{days} at {time}").format(
                days=", ".join(names[day] for day in days), time=time)
    elif kind == TRIGGER_FILE_CHANGE:
        path = trigger.get("path") or ""
        if path:
            if trigger.get("pattern"):
                text = _("When {path} changes ({pattern})").format(
                    path=path, pattern=trigger["pattern"])
            else:
                text = _("When {path} changes").format(path=path)
        else:
            text = _("Choose a file or folder")
    elif kind == TRIGGER_APP_START:
        text = _("When Isoxya starts")
    elif kind == TRIGGER_WEBHOOK:
        text = _("When the local webhook is called")
    else:
        text = _("Automatic run")
    if trigger.get("enabled"):
        return text
    return _("Off · {summary}").format(summary=text)


def normalize_trigger(value, *, strict=True):
    """Return one clean trigger dictionary, or ``None`` in load mode.

    ``strict`` is used by the Configure form and command engine so invalid
    values are rejected.  Project loading uses ``strict=False`` and skips a
    bad entry rather than making the whole project unreadable.
    """
    try:
        if not isinstance(value, dict):
            raise TriggerError(_("Each trigger must be an object."))
        kind = _trigger_kind(value.get("kind"))
        trigger = {
            "id": _trigger_id(value.get("id")),
            "kind": kind,
            "enabled": _boolean(value.get("enabled"), "enabled", True),
        }
        if kind == TRIGGER_INTERVAL:
            trigger["every_minutes"] = _whole_number(
                value.get("every_minutes"), "every_minutes",
                1, MAX_INTERVAL_MINUTES, 60)
        elif kind == TRIGGER_DAILY:
            trigger["time"] = _time_of_day(value.get("time"))
            trigger["weekdays"] = _weekdays(value.get("weekdays"))
        elif kind == TRIGGER_FILE_CHANGE:
            path = _text(value.get("path"), "path")
            trigger["path"] = path
            trigger["pattern"] = _text(value.get("pattern"), "pattern")
            trigger["debounce_seconds"] = _whole_number(
                value.get("debounce_seconds"), "debounce_seconds",
                0, MAX_DEBOUNCE_SECONDS, DEFAULT_FILE_DEBOUNCE_SECONDS)
            # A path is required to watch anything.  Keep the row so the user
            # can finish it later, but never let it fire while empty.
            if not path:
                trigger["enabled"] = False
        elif kind == TRIGGER_APP_START:
            pass
        elif kind == TRIGGER_WEBHOOK:
            trigger["secret"] = _webhook_secret(value.get("secret"))
            trigger["debounce_seconds"] = _whole_number(
                value.get("debounce_seconds"), "debounce_seconds",
                0, MAX_DEBOUNCE_SECONDS, DEFAULT_WEBHOOK_DEBOUNCE_SECONDS)
        return trigger
    except TriggerError:
        if strict:
            raise
        return None


def normalize_triggers(value, *, strict=True):
    """Return a clean trigger list.

    Missing or malformed project data becomes an empty list in load mode.  In
    strict mode every entry is validated and duplicate ids are rejected.
    """
    if value in (None, ""):
        return []
    if not isinstance(value, (list, tuple)):
        if strict:
            raise TriggerError(_("Triggers must be a list."))
        return []
    result = []
    seen = set()
    for item in value:
        try:
            trigger = normalize_trigger(item, strict=strict)
        except TriggerError:
            if strict:
                raise
            trigger = None
        if trigger is None:
            continue
        if trigger["id"] in seen:
            if strict:
                raise TriggerError(
                    _('Trigger id "{value}" is used more than once.').format(value=(trigger["id"])))
            continue
        seen.add(trigger["id"])
        result.append(trigger)
    return result


def parse_triggers_json(value):
    """Read the JSON value accepted by ``settings\\set\\triggers=...``."""
    if isinstance(value, (list, tuple)):
        return normalize_triggers(value, strict=True)
    text = str(value or "").strip()
    if not text:
        raise TriggerError(_("Triggers must be a JSON list."))
    try:
        parsed = json.loads(text)
    except (TypeError, ValueError) as exc:
        raise TriggerError(_("Triggers must be valid JSON.")) from exc
    return normalize_triggers(parsed, strict=True)


def encode_triggers(value):
    """Encode triggers for the command-backed Configure save path."""
    return json.dumps(normalize_triggers(value, strict=True),
                      ensure_ascii=False, separators=(",", ":"))


def enabled_triggers(value):
    """The enabled triggers from a stored or already-normalized list."""
    return [trigger for trigger in normalize_triggers(value, strict=False)
            if trigger["enabled"]]


def trigger_label(trigger):
    """A readable phrase for run provenance and notifications."""
    kind = trigger.get("kind")
    if kind == TRIGGER_INTERVAL:
        minutes = int(trigger.get("every_minutes", 60))
        if minutes == 60:
            return _("the hourly schedule")
        if minutes == 1440:
            return _("the daily schedule")
        if minutes == 10080:
            return _("the weekly schedule")
        return _('the every-{minutes}-minute schedule').format(minutes=(minutes))
    if kind == TRIGGER_DAILY:
        time = trigger.get("time", "00:00")
        days = trigger.get("weekdays") or []
        if not days:
            return _('the daily {time} schedule').format(time=(time))
        names = (_("Mon"), _("Tue"), _("Wed"), _("Thu"), _("Fri"), _("Sat"), _("Sun"))
        if len(days) == 5 and days == [0, 1, 2, 3, 4]:
            return _("the weekday {time} schedule").format(time=time)
        if len(days) == 7:
            return _("the daily {time} schedule").format(time=time)
        return _("the {days} {time} schedule").format(
            days=", ".join(names[day] for day in days), time=time)
    if kind == TRIGGER_FILE_CHANGE:
        path = trigger.get("path") or _("a watched path")
        return _('a change in {path}').format(path=(path))
    if kind == TRIGGER_APP_START:
        return _("application start")
    if kind == TRIGGER_WEBHOOK:
        return _("a webhook request")
    return _("an automatic run")


def webhook_endpoint(trigger, port=DEFAULT_WEBHOOK_PORT):
    """The local URL a caller posts to for one webhook trigger."""
    secret = str((trigger or {}).get("secret") or "")
    return f"http://{WEBHOOK_HOST}:{int(port)}{WEBHOOK_PATH_PREFIX}{secret}"


__all__ = [
    "DEFAULT_FILE_DEBOUNCE_SECONDS", "DEFAULT_WEBHOOK_DEBOUNCE_SECONDS",
    "DEFAULT_WEBHOOK_PORT", "MAX_DEBOUNCE_SECONDS", "MAX_INTERVAL_MINUTES",
    "MAX_WEBHOOK_PORT", "MIN_WEBHOOK_PORT", "TRIGGER_APP_START",
    "TRIGGER_DAILY", "TRIGGER_FILE_CHANGE", "TRIGGER_INTERVAL",
    "TRIGGER_KINDS", "TRIGGER_LABELS", "TRIGGER_WEBHOOK", "TriggerError",
    "WEBHOOK_HOST", "WEBHOOK_PATH_PREFIX", "encode_triggers",
    "enabled_triggers", "new_trigger", "new_trigger_id", "new_webhook_secret",
    "normalize_trigger", "normalize_triggers", "parse_triggers_json",
    "trigger_label", "trigger_summary", "webhook_endpoint",
]
