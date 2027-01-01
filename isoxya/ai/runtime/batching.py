# -*- coding: utf-8 -*-
"""Guards and normalization for batched agent tool replies.

A model reply can carry several tool calls, which the loop runs as one
batch.  These helpers keep one thought in a reply and nudge the model when
it falls back to standalone thoughts or one read-only call per round.
"""

from isoxya.ai.harness import READ_ONLY_TOOL_NAMES
from isoxya.ai.runtime.guards import GuardState


THOUGHT_ALONE_NOTE = (
    "I keep sending `thought` without the tool calls it explains. A "
    "`thought` belongs in the same assistant reply as the next tool call(s), "
    "with only one `thought` per reply. I should put one `thought` and the "
    "read or action calls together in this reply."
)

SINGLE_READ_BATCH_NOTE = (
    "I have been calling one read-only tool per round. Independent read-only "
    "checks that answer the same question belong in one assistant reply: put "
    "one `thought` and all of those read calls together in the same batch "
    "instead of sending one call per round."
)

THOUGHT_ONLY_NUDGE_AFTER = 2


def _positive_int(value, default):
    try:
        return max(1, int(value))
    except (TypeError, ValueError):
        return default


def coalesce_thought_calls(calls):
    """Keep one thought per model reply, merging its text when needed.

    A model sometimes emits several ``thought`` calls in one assistant reply.
    They are one reasoning step, not separate tool results, so the loop keeps
    the first call's identity and merges their text.  Other calls are left
    exactly where they were.
    """
    calls = calls if isinstance(calls, list) else []
    items = [call for call in calls if isinstance(call, dict)]
    thought_indexes = [
        index for index, call in enumerate(items)
        if str(call.get("name") or "").strip() == "thought"
    ]
    if len(thought_indexes) <= 1:
        return items
    texts = []
    for index in thought_indexes:
        arguments = items[index].get("arguments")
        text = (
            str(arguments.get("text") or "").strip()
            if isinstance(arguments, dict) else "")
        if text and text not in texts:
            texts.append(text)
    first = thought_indexes[0]
    merged = dict(items[first])
    arguments = (
        dict(merged.get("arguments") or {})
        if isinstance(merged.get("arguments"), dict) else {})
    if texts:
        text = "\n\n".join(texts)
        if len(text) > 2000:
            text = text[:1999].rstrip() + "…"
        arguments["text"] = text
    merged["arguments"] = arguments
    dropped = set(thought_indexes[1:])
    return [
        merged if index == first else item
        for index, item in enumerate(items)
        if index not in dropped
    ]


def observe_tool_batch(guard, calls, trace, record, publish):
    """Observe one reply, trace a batch nudge and publish guard state."""
    note = guard.observe_batch(calls)
    if note and record is not None:
        record(trace, "guard", guard="tool_batch", effect="nudge", notice=note)
    if publish is not None:
        publish()
    return note


class ToolBatchGuard:
    """Discourage thought-only replies and one-read-per-round loops.

    Tools in one assistant reply run as one batch.  The guard nudges the
    model after repeated standalone ``thought`` replies and after repeated
    replies that each contain only one read-only call, so it puts one
    thought and all independent reads in the same reply.
    """

    def __init__(self, read_nudge_after=2, repeat_every=3,
                 thought_nudge_after=THOUGHT_ONLY_NUDGE_AFTER):
        self.read_nudge_after = _positive_int(read_nudge_after, 2)
        self.repeat_every = _positive_int(repeat_every, 3)
        self.thought_nudge_after = _positive_int(
            thought_nudge_after, THOUGHT_ONLY_NUDGE_AFTER)
        self.read_streak = 0
        self.read_note_at = -1
        self.thought_streak = 0

    def save_state(self, state):
        state.batch_read_streak = self.read_streak
        state.batch_read_note_at = self.read_note_at
        state.batch_thought_streak = self.thought_streak
        return state

    def restore_state(self, state):
        if not isinstance(state, GuardState):
            return
        self.read_streak = max(0, int(state.batch_read_streak or 0))
        self.read_note_at = int(state.batch_read_note_at)
        self.thought_streak = max(0, int(state.batch_thought_streak or 0))

    def observe_batch(self, calls):
        """Return a batch-shape nudge for one model reply, if any."""
        calls = [call for call in (calls or []) if isinstance(call, dict)]
        if not calls:
            return None
        names = [str(call.get("name") or "").strip() for call in calls]
        non_thought = [name for name in names if name != "thought"]
        if not non_thought:
            self.thought_streak += 1
            if self.thought_streak >= self.thought_nudge_after:
                self.thought_streak = 0
                return THOUGHT_ALONE_NOTE
            return None
        self.thought_streak = 0
        reads = [
            name for name in non_thought if name in READ_ONLY_TOOL_NAMES
        ]
        if len(non_thought) == 1 and len(reads) == 1:
            self.read_streak += 1
            if (self.read_streak >= self.read_nudge_after
                    and (self.read_note_at < 0
                         or self.read_streak - self.read_note_at
                         >= self.repeat_every)):
                self.read_note_at = self.read_streak
                return SINGLE_READ_BATCH_NOTE
            return None
        self.read_streak = 0
        self.read_note_at = -1
        return None
