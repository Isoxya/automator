# -*- coding: utf-8 -*-
"""Harness nudges and synthetic questions the loop adds to the conversation.

A guard note is a nudge, not a thought: it is delivered as a user-role
reminder so the model cannot mistake it for its own reasoning and repeat it.
Synthetic ``ask_user`` calls remain for selector and repeated-read help.
"""

from isoxya.ai.agent.cancel import AgentCancelled
from isoxya.ai.errors import coerce_tool_result
from isoxya.ai.harness import (
    PLAN_FIRST_NOTE, PLAN_SAVED_NOTE, classify_tool_result,
    tool_result_text,
)

HARNESS_NUDGE_PREFIX = "Harness nudge:\n"


def provider_tool_call(call):
    """The provider-neutral assistant tool call for one model call."""
    call = call if isinstance(call, dict) else {}
    name = str(call.get("name") or "").strip()
    arguments = call.get("arguments")
    if not isinstance(arguments, dict):
        arguments = {}
    tool_call = {
        "type": "function",
        "function": {"name": name, "arguments": arguments},
    }
    call_id = str(call.get("id") or "").strip()
    if call_id:
        tool_call["id"] = call_id
    extra_content = call.get("extra_content")
    if isinstance(extra_content, dict) and extra_content:
        tool_call["extra_content"] = extra_content
    return tool_call


def provider_tool_message(call, content):
    """The provider-neutral tool result for one model call."""
    call = call if isinstance(call, dict) else {}
    message = {
        "role": "tool",
        "tool_name": str(call.get("name") or "tool").strip() or "tool",
        "content": str(content or "No result was returned."),
    }
    call_id = str(call.get("id") or "").strip()
    if call_id:
        message["id"] = call_id
    return message


def selector_help_call(step, help_info):
    """A synthetic ask_user call used after three selector failures."""
    selector = str(help_info.get("selector") or "the element")
    return {
        "id": f"selector-help-{step}",
        "name": "ask_user",
        "arguments": {
            "question": str(help_info.get("question") or ""),
            "choices": [
                f"I will describe {selector}",
                "Use a different selector",
                "Skip this step",
            ],
        },
    }


def repeated_read_help_call(step, help_info):
    """A synthetic ask_user call used after repeated unchanged reads."""
    tool = str(help_info.get("tool") or "browser_read").strip()
    question = (
        f"I keep getting the same result with `{tool}` even after changing "
        "the probe. What should I target instead?"
    )
    return {
        "id": f"read-help-{step}",
        "name": "ask_user",
        "arguments": {
            "question": question,
            "choices": [
                "I will describe what to look for",
                "Use a screenshot",
                "Skip this step",
            ],
        },
    }


class NudgeInjector:
    """Append harness nudges and synthetic questions to the conversation."""

    def __init__(self, *, provider_messages, trace, run_tool, record, finish,
                 done, planned):
        self.provider_messages = provider_messages
        self.trace = trace
        self.run_tool = run_tool
        self.record = record
        self.finish = finish
        self.done = done
        self.planned = planned

    def _call_message(self, call, step):
        self.provider_messages.append({
            "role": "assistant",
            "content": "",
            "tool_calls": [provider_tool_call(call)],
        })
        self.record(
            self.trace, "tool_call", step=step, call=call, synthetic=True)

    def _run_tool(self, call, assistant_message):
        """Run one synthetic call; return ``(cancelled, result)``."""
        try:
            return None, coerce_tool_result(self.run_tool(call))
        except AgentCancelled:
            self.finish(
                reason="cancelled",
                content=assistant_message["content"])
            return self.done({
                "content": assistant_message["content"],
                "cancelled": True,
            }), None
        except Exception as exc:
            self.finish(
                reason="error",
                content=assistant_message["content"], error=str(exc))
            raise

    def _result_message(self, call, result, step):
        text = tool_result_text(result)
        if not text.strip():
            text = "No result was returned."
        self.provider_messages.append(provider_tool_message(call, text))
        self.record(
            self.trace, "tool_result", step=step, call=call,
            synthetic=True,
            category=classify_tool_result(result),
            code=result.code.value,
            retryable=result.retryable,
            hint=result.hint,
            content=text)

    def inject(self, nudges):
        """Deliver guard notes as harness nudges, never as model thoughts."""
        texts = []
        seen = set()
        for note in nudges or []:
            for part in str(note or "").split("\n\n"):
                part = part.strip()
                if part and part not in seen:
                    seen.add(part)
                    texts.append(part)
        if not texts:
            return None
        if self.planned():
            texts = [
                PLAN_SAVED_NOTE if text == PLAN_FIRST_NOTE else text
                for text in texts
            ]
        self.provider_messages.append({
            "role": "user",
            "content": HARNESS_NUDGE_PREFIX + "\n\n".join(texts),
        })
        return None

    def ask(self, ask_call, step, assistant_message):
        """Run one synthetic ask_user and return a cancellation payload."""
        self._call_message(ask_call, step)
        cancelled, result = self._run_tool(
            ask_call, assistant_message)
        if cancelled is not None:
            return cancelled
        self._result_message(ask_call, result, step)
        return None
