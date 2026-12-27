# -*- coding: utf-8 -*-
"""A small, persistent plan for the build agent.

The plan is a tool result, not hidden UI state.  That keeps it visible to the
model and lets conversation compaction summarise the latest progress instead
of guessing it from a long tool history.
"""

import json

from isoxya.ai.agent.tools.common import ToolError

GOAL_LIMIT = 1000
LOGIC_LIMIT = 4000
STEP_LIMIT = 300
STEP_LOGIC_LIMIT = 800
STEP_COUNT = 60
STEP_DEPTH = 5
NEXT_STEP_LIMIT = 600
DECISION_LIMIT = 500
DECISION_COUNT = 20
CONTEXT_LIMIT = 800
CONTEXT_COUNT = 40
VALID_STATES = ("pending", "in_progress", "done", "blocked")

PLAN_SHAPE = (
    '{"goal": "...", "logic": "1. Open ...; 2. Loop while ...: press X, '
    'type Y, refresh, increment attempts, if attempts == target break; '
    'inside the loop an action group collects data into a JSON variable; '
    'after the loop save JSON to disk.", "steps": [{"text": "...", '
    '"logic": "Exact action, setting, selector, variable, or condition", '
    '"status": "in_progress", "children": [{"text": "...", "logic": "...", '
    '"status": "pending"}]}], "next_step": "...", "decisions": ["..."], '
    '"context": ["..."]}'
)


def _shape_hint():
    return (
        "update_plan takes one flat object with goal at the top level: "
        + PLAN_SHAPE
        + '. Do not send a JSON string and do not wrap the fields under a '
        '"plan" key. Put the automation logic in "logic" and the granular '
        'build flow in nested "steps" with each step\'s "logic" and '
        '"children".')


def _plan_arguments(arguments):
    """Accept the documented flat shape, plus a forgiving nested plan object."""
    arguments = arguments if isinstance(arguments, dict) else {}
    if "plan" not in arguments or str(arguments.get("goal") or "").strip():
        return arguments
    nested = arguments.get("plan")
    if isinstance(nested, str):
        try:
            nested = json.loads(nested)
        except (json.JSONDecodeError, ValueError) as exc:
            raise ToolError(
                'The "plan" value was a string, not a JSON object. '
                + _shape_hint()) from exc
    if not isinstance(nested, dict):
        raise ToolError(
            'The "plan" value must be an object. ' + _shape_hint())
    return nested


def _text(value, label, limit, required=False):
    text = str(value or "").strip()
    if required and not text:
        raise ToolError(f"{label} is required.")
    if len(text) > limit:
        raise ToolError(
            f"{label} is longer than {limit} characters. Keep it short.")
    return text


def _first_value(mapping, keys):
    for key in keys:
        value = mapping.get(key)
        if value not in (None, ""):
            return value
    return None


def _logic_line(item, index, label):
    if isinstance(item, (dict, list)):
        if not isinstance(item, dict):
            raise ToolError(
                f"{label}[{index}] must be a string or an object.")
        text = _first_value(item, ("text", "step", "title"))
        detail = _first_value(item, ("logic", "detail", "how", "instruction"))
        if text and detail and str(text).strip() != str(detail).strip():
            return f"{str(text).strip()}: {str(detail).strip()}"
        return str(text or detail or "").strip()
    if item is None:
        return ""
    return str(item).strip()


def _logic(value, label, limit):
    """Accept a string, object, or list of lines for flow/logic fields."""
    if value in (None, ""):
        return ""
    if isinstance(value, str):
        text = value.strip()
    elif isinstance(value, list):
        lines = [
            _logic_line(item, index, label)
            for index, item in enumerate(value)
        ]
        text = "\n".join(line for line in lines if line)
    elif isinstance(value, dict):
        text = _logic_line(value, 0, label)
    else:
        raise ToolError(f"{label} must be a string or an array of lines.")
    if len(text) > limit:
        raise ToolError(
            f"{label} is longer than {limit} characters. Keep the flow "
            "complete but concise.")
    return text


def _strings(value, label, limit, count):
    if value in (None, ""):
        return []
    if not isinstance(value, list):
        raise ToolError(f"{label} must be an array of strings.")
    if len(value) > count:
        raise ToolError(f"{label} can hold at most {count} entries.")
    result = []
    for index, item in enumerate(value):
        if isinstance(item, (dict, list)):
            raise ToolError(f"{label}[{index}] must be a single string.")
        text = _text(item, f"{label}[{index}]", limit)
        if text:
            result.append(text)
    return result


def _step_logic(item, label):
    value = _first_value(
        item, ("logic", "detail", "how", "instruction", "description"))
    return _logic(value, label, STEP_LOGIC_LIMIT)


def _step_children(item):
    return _first_value(item, ("children", "substeps", "steps"))


def _steps(value, label="steps", depth=0, total=None):
    if value in (None, ""):
        return []
    if not isinstance(value, list):
        raise ToolError(f"{label} must be an array.")
    total = total if total is not None else [0]
    result = []
    for index, item in enumerate(value):
        if total[0] >= STEP_COUNT:
            raise ToolError(f"steps can hold at most {STEP_COUNT} entries.")
        total[0] += 1
        if isinstance(item, str):
            text = _text(item, f"{label}[{index}]", STEP_LIMIT, required=True)
            state = "pending"
            logic = ""
            children = []
        elif isinstance(item, dict):
            text = _text(
                _first_value(item, ("text", "step", "title")),
                f"{label}[{index}].text", STEP_LIMIT, required=True)
            state = str(item.get("status") or "pending").strip().lower()
            state = state.replace(" ", "_")
            if state not in VALID_STATES:
                raise ToolError(
                    f"{label}[{index}].status must be one of: "
                    + ", ".join(VALID_STATES))
            logic = _step_logic(item, f"{label}[{index}].logic")
            raw_children = _step_children(item)
            if raw_children in (None, ""):
                children = []
            elif not isinstance(raw_children, list):
                raise ToolError(
                    f"{label}[{index}].children must be an array.")
            elif depth >= STEP_DEPTH:
                raise ToolError(
                    f"steps can be nested at most {STEP_DEPTH} levels deep.")
            else:
                children = _steps(
                    raw_children, f"{label}[{index}].children",
                    depth + 1, total)
        else:
            raise ToolError(
                f"{label}[{index}] must be a string or an object with text "
                "and status.")
        entry = {"text": text, "status": state}
        if logic:
            entry["logic"] = logic
        if children:
            entry["children"] = children
        result.append(entry)
    return result


def _prepare_update_plan(arguments):
    arguments = _plan_arguments(arguments)
    if not str(arguments.get("goal") or "").strip():
        raise ToolError("goal is required. " + _shape_hint())
    goal = _text(arguments.get("goal"), "goal", GOAL_LIMIT, required=True)
    raw_steps = arguments.get("steps")
    raw_logic = arguments.get("logic")
    flow = arguments.get("flow")
    if raw_logic in (None, "") and flow is not None:
        if (raw_steps in (None, "") and isinstance(flow, list) and flow
                and all(isinstance(item, dict) for item in flow)):
            raw_steps = flow
        else:
            raw_logic = flow
    plan = {
        "goal": goal,
        "logic": _logic(raw_logic, "logic", LOGIC_LIMIT),
        "steps": _steps(raw_steps),
        "next_step": _text(
            arguments.get("next_step"), "next_step", NEXT_STEP_LIMIT),
        "decisions": _strings(
            arguments.get("decisions"), "decisions", DECISION_LIMIT,
            DECISION_COUNT),
        "context": _strings(
            arguments.get("context"), "context", CONTEXT_LIMIT,
            CONTEXT_COUNT),
    }
    return {
        "tool": "update_plan",
        "kind": "plan",
        "summary": "Update build plan",
        "arguments": plan,
    }


def _step_lines(step, depth, lines):
    markers = {
        "done": "[x]",
        "in_progress": "[>]",
        "blocked": "[!]",
        "pending": "[ ]",
    }
    indent = "  " * depth
    lines.append(
        f"{indent}- {markers.get(step.get('status'), '[ ]')} "
        f"{step.get('text')}")
    logic = str(step.get("logic") or "").strip()
    if logic:
        logic_indent = indent + "  "
        parts = logic.splitlines()
        if len(parts) == 1:
            lines.append(f"{logic_indent}Logic: {parts[0]}")
        else:
            lines.append(f"{logic_indent}Logic:")
            lines.extend(f"{logic_indent}  {part}" for part in parts)
    for child in step.get("children") or []:
        if isinstance(child, dict):
            _step_lines(child, depth + 1, lines)


def _plan_text(plan):
    """A compact human and model readable copy of the plan."""
    plan = plan if isinstance(plan, dict) else {}
    lines = [f"Goal: {plan.get('goal') or ''}"]
    logic = str(plan.get("logic") or "").strip()
    if logic:
        lines.append("Logic:")
        lines.extend(f"  {line}" for line in logic.splitlines())
    steps = plan.get("steps") or []
    if steps:
        lines.append("Steps:")
        for step in steps:
            if isinstance(step, dict):
                _step_lines(step, 0, lines)
    next_step = str(plan.get("next_step") or "").strip()
    if next_step:
        lines.append(f"Next step: {next_step}")
    decisions = plan.get("decisions") or []
    if decisions:
        lines.append("Decisions:")
        lines.extend(f"- {item}" for item in decisions)
    context = plan.get("context") or []
    if context:
        lines.append("Probed context:")
        lines.extend(f"- {item}" for item in context)
    return "\n".join(lines)


def _execute_update_plan(prepared):
    plan = prepared.get("arguments")
    if not isinstance(plan, dict):
        return {"ok": False, "content": "The plan was not prepared correctly."}
    return {
        "ok": True,
        "content": _plan_text(plan),
        "plan": plan,
    }
