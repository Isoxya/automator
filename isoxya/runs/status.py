# -*- coding: utf-8 -*-
"""What a run looks like in one line, without any widgets.

The project manager shows each run on its project's card; this decides the
words, the icon and which controls make sense, so the card only has to draw it.
"""

import math
import time
from dataclasses import dataclass

from isoxya.actions.localization import action_title
from isoxya.app.run_outcome import FAILED, STOPPED, SUCCESS
from isoxya.i18n import _
from isoxya.runs.session import (
    PHASE_NEEDS_ATTENTION, PHASE_PAUSED, PHASE_STARTING, PHASE_STOPPING,
)

from isoxya.icon_names import Icon

KIND_STARTING = "starting"
KIND_RUNNING = "running"
KIND_PAUSED = "paused"
KIND_STOPPING = "stopping"
KIND_ATTENTION = "attention"
KIND_PROMPT = "prompt"
KIND_SUCCESS = "success"
KIND_FAILED = "failed"
KIND_STOPPED = "stopped"

MAX_MESSAGE = 140


@dataclass(frozen=True)
class RunStatus:
    kind: str
    text: str
    icon: str = ""
    style: str = ""
    spinning: bool = False
    can_pause: bool = False
    paused: bool = False
    can_stop: bool = False
    can_recover: bool = False
    can_answer: bool = False
    finished: bool = False


def format_elapsed(seconds):
    """``0:07``, ``12:05`` or ``1:02:09``."""
    total = max(0, int(seconds))
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def last_run_time(session, fmt="%H:%M"):
    """The wall-clock time a finished run ended, or an empty string."""
    stamp = getattr(session, "finished_at_wall", None)
    if stamp is None:
        return ""
    return time.strftime(fmt, time.localtime(stamp))


def first_line(text):
    line = str(text or "").strip().splitlines()[0:1]
    line = line[0].strip() if line else ""
    if len(line) > MAX_MESSAGE:
        line = line[:MAX_MESSAGE - 1].rstrip() + "…"
    return line


def describe(session, now=None):
    """The :class:`RunStatus` of ``session`` at ``now``."""
    elapsed = format_elapsed(session.elapsed(now))
    outcome = session.outcome
    if outcome == SUCCESS:
        return RunStatus(
            KIND_SUCCESS, _("Finished · {elapsed}").format(elapsed=elapsed),
            icon=Icon.SUCCESS, style="success", finished=True)
    if outcome == STOPPED:
        return RunStatus(
            KIND_STOPPED, _("Stopped · {elapsed}").format(elapsed=elapsed),
            icon=Icon.STOP, finished=True)
    if outcome == FAILED:
        reason = first_line(session.status_text)
        text = _("Failed · {reason}").format(reason=reason) if reason \
            else _("Failed")
        return RunStatus(
            KIND_FAILED, text,
            icon=Icon.FAILURE, style="error", finished=True)

    if session.pending_prompt is not None:
        return RunStatus(
            KIND_PROMPT, _("Waiting for your answer"),
            icon=Icon.QUESTION, style="warning",
            can_stop=True, can_answer=True)

    phase = session.phase
    if phase == PHASE_NEEDS_ATTENTION:
        reason = first_line(session.status_text)
        left = session.decision_time_left(now)
        if left is not None:
            time_left = format_elapsed(math.ceil(left))
            text = _("Failed · {reason} · ends in {time_left}").format(
                reason=reason, time_left=time_left) if reason \
                else _("Failed · ends in {time_left}").format(
                    time_left=time_left)
        else:
            text = _("Failed · {reason}").format(reason=reason) if reason \
                else _("Failed")
        return RunStatus(
            KIND_ATTENTION, text, icon=Icon.WARNING,
            style="warning", can_stop=True, can_recover=True)
    if phase == PHASE_STOPPING:
        return RunStatus(KIND_STOPPING, _("Stopping…"), spinning=True)
    if phase == PHASE_PAUSED:
        return RunStatus(
            KIND_PAUSED, _("Paused · {elapsed}").format(elapsed=elapsed),
            icon=Icon.PAUSE, can_pause=True,
            paused=True, can_stop=True)
    if phase == PHASE_STARTING:
        return RunStatus(
            KIND_STARTING, _("Starting…"), spinning=True, can_stop=True)
    action = action_title(session.current_action) \
        if session.current_action else ""
    text = _("Running · {action} · {elapsed}").format(
        action=action, elapsed=elapsed) if action \
        else _("Running · {elapsed}").format(elapsed=elapsed)
    return RunStatus(
        KIND_RUNNING, text, spinning=True, can_pause=True, can_stop=True)
